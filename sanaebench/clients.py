"""HTTP inference clients for OpenAI-compatible servers and native Ollama API."""

from __future__ import annotations

import base64
import json
import mimetypes
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

THINK_BLOCK_RE = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)


@dataclass
class ModelResponse:
    content: str
    raw_content: str
    thinking: Optional[str] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    elapsed_s: float = 0.0
    tokens_per_s: Optional[float] = None
    raw_metadata: dict[str, Any] = field(default_factory=dict)


def extract_thinking(
    text: str,
    explicit_thinking: Optional[str] = None,
) -> tuple[str, Optional[str]]:
    """Split <think>...</think> blocks from content and merge with explicit reasoning field."""
    raw = text or ""
    blocks = [m.group(1).strip() for m in THINK_BLOCK_RE.finditer(raw) if m.group(1).strip()]
    cleaned = THINK_BLOCK_RE.sub("", raw).strip()

    # Handle unclosed leading <think> block gracefully
    if "<think>" in cleaned.lower() and "</think>" not in cleaned.lower():
        idx = cleaned.lower().find("<think>")
        extra = cleaned[idx + len("<think>") :].strip()
        if extra:
            blocks.append(extra)
        cleaned = cleaned[:idx].strip()

    parts: list[str] = []
    if explicit_thinking and explicit_thinking.strip():
        parts.append(explicit_thinking.strip())
    parts.extend(blocks)
    thinking = "\n\n".join(parts) if parts else None
    return cleaned, thinking


def _encode_image(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    mime, _ = mimetypes.guess_type(path.name)
    if path.suffix.lower() == ".webp":
        mime = "image/webp"
    if not mime:
        mime = "image/png"
    return b64, mime


def _post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout_s: float,
) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            text = resp.read().decode("utf-8")
            return json.loads(text)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {url}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Connection error calling {url}: {exc.reason}") from exc


class BaseClient:
    provider: str = "base"

    def __init__(self, base_url: str, model: str, timeout_s: float = 300.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_s = timeout_s

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
        num_ctx: int = 8192,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> ModelResponse:
        raise NotImplementedError


class OpenAICompatibleClient(BaseClient):
    """Client for /v1/chat/completions (Ollama /v1, llama-server, LM Studio, vLLM, etc.)."""

    provider = "openai"

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str = "sk-local",
        timeout_s: float = 300.0,
        extra_body: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(base_url=base_url, model=model, timeout_s=timeout_s)
        self.api_key = api_key
        self.extra_body = extra_body or {}
        if self.base_url.endswith("/v1"):
            self.endpoint = f"{self.base_url}/chat/completions"
        elif self.base_url.endswith("/chat/completions"):
            self.endpoint = self.base_url
        else:
            self.endpoint = f"{self.base_url}/v1/chat/completions"

    def _format_messages(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        formatted: list[dict[str, Any]] = []
        for msg in messages:
            role = msg["role"]
            text = msg.get("content", "")
            image_paths = msg.get("images") or []
            if image_paths:
                content_parts: list[dict[str, Any]] = [{"type": "text", "text": text}]
                for img in image_paths:
                    b64, mime = _encode_image(Path(img))
                    content_parts.append(
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime};base64,{b64}",
                                "detail": "high",
                            },
                        }
                    )
                formatted.append({"role": role, "content": content_parts})
            else:
                formatted.append({"role": role, "content": text})
        return formatted

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
        num_ctx: int = 8192,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> ModelResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": self._format_messages(messages),
            "temperature": temperature,
            "stream": False,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        payload.update(self.extra_body)

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        t0 = time.perf_counter()
        data = _post_json(self.endpoint, payload, headers, self.timeout_s)
        elapsed = time.perf_counter() - t0

        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError(f"Empty choices in OpenAI response: {data}")
        message = choices[0].get("message") or {}
        raw_content = message.get("content") or ""
        if isinstance(raw_content, list):
            raw_content = "".join(
                part.get("text", "") for part in raw_content if isinstance(part, dict)
            )
        explicit_thinking = (
            message.get("reasoning_content")
            or message.get("reasoning")
            or message.get("thinking")
        )
        cleaned, thinking = extract_thinking(str(raw_content), explicit_thinking)

        usage = data.get("usage") or {}
        prompt_tokens = usage.get("prompt_tokens")
        completion_tokens = usage.get("completion_tokens")

        timings = data.get("timings") or {}
        tps: Optional[float] = None
        if isinstance(timings.get("predicted_per_second"), (int, float)):
            tps = round(float(timings["predicted_per_second"]), 2)
        elif isinstance(completion_tokens, (int, float)) and elapsed > 0:
            tps = round(float(completion_tokens) / elapsed, 2)

        return ModelResponse(
            content=cleaned,
            raw_content=str(raw_content),
            thinking=thinking,
            prompt_tokens=int(prompt_tokens) if isinstance(prompt_tokens, (int, float)) else None,
            completion_tokens=(
                int(completion_tokens) if isinstance(completion_tokens, (int, float)) else None
            ),
            elapsed_s=round(elapsed, 3),
            tokens_per_s=tps,
            raw_metadata={
                "model": data.get("model"),
                "finish_reason": choices[0].get("finish_reason"),
                "timings": timings or None,
            },
        )


class OllamaClient(BaseClient):
    """Native Ollama /api/chat client with exact num_ctx and eval_duration metrics."""

    provider = "ollama"

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "",
        timeout_s: float = 300.0,
        think: Optional[bool] = None,
    ) -> None:
        super().__init__(base_url=base_url, model=model, timeout_s=timeout_s)
        self.think = think
        if self.base_url.endswith("/api/chat"):
            self.endpoint = self.base_url
        elif self.base_url.endswith("/v1"):
            self.endpoint = f"{self.base_url[:-3]}/api/chat"
        else:
            self.endpoint = f"{self.base_url}/api/chat"

    def _format_messages(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        formatted: list[dict[str, Any]] = []
        for msg in messages:
            item: dict[str, Any] = {
                "role": msg["role"],
                "content": msg.get("content", ""),
            }
            image_paths = msg.get("images") or []
            if image_paths:
                item["images"] = [_encode_image(Path(img))[0] for img in image_paths]
            formatted.append(item)
        return formatted

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.2,
        num_ctx: int = 8192,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> ModelResponse:
        options: dict[str, Any] = {
            "temperature": temperature,
            "num_ctx": num_ctx,
        }
        if max_tokens is not None:
            options["num_predict"] = max_tokens

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": self._format_messages(messages),
            "stream": False,
            "options": options,
        }
        if json_mode:
            payload["format"] = "json"
        if self.think is not None:
            payload["think"] = self.think

        t0 = time.perf_counter()
        data = _post_json(
            self.endpoint, payload, {"Content-Type": "application/json"}, self.timeout_s
        )
        elapsed = time.perf_counter() - t0

        message = data.get("message") or {}
        raw_content = str(message.get("content") or "")
        explicit_thinking = message.get("thinking")
        cleaned, thinking = extract_thinking(raw_content, explicit_thinking)

        prompt_tokens = data.get("prompt_eval_count")
        completion_tokens = data.get("eval_count")
        eval_duration_ns = data.get("eval_duration")

        tps: Optional[float] = None
        if (
            isinstance(completion_tokens, (int, float))
            and isinstance(eval_duration_ns, (int, float))
            and eval_duration_ns > 0
        ):
            tps = round(float(completion_tokens) / (float(eval_duration_ns) / 1e9), 2)
        elif isinstance(completion_tokens, (int, float)) and elapsed > 0:
            tps = round(float(completion_tokens) / elapsed, 2)

        return ModelResponse(
            content=cleaned,
            raw_content=raw_content,
            thinking=thinking,
            prompt_tokens=int(prompt_tokens) if isinstance(prompt_tokens, (int, float)) else None,
            completion_tokens=(
                int(completion_tokens) if isinstance(completion_tokens, (int, float)) else None
            ),
            elapsed_s=round(elapsed, 3),
            tokens_per_s=tps,
            raw_metadata={
                "model": data.get("model"),
                "done_reason": data.get("done_reason"),
                "eval_duration_ns": eval_duration_ns,
                "total_duration_ns": data.get("total_duration"),
            },
        )


def create_client(
    provider: str,
    base_url: str,
    model: str,
    *,
    api_key: str = "sk-local",
    timeout_s: float = 300.0,
    think: Optional[bool] = None,
) -> BaseClient:
    p = provider.lower().strip()
    if p == "ollama":
        return OllamaClient(base_url=base_url, model=model, timeout_s=timeout_s, think=think)
    if p in ("openai", "openai-compatible", "vllm", "llama-server", "lmstudio"):
        return OpenAICompatibleClient(
            base_url=base_url, model=model, api_key=api_key, timeout_s=timeout_s
        )
    raise ValueError(f"Unsupported provider: {provider!r} (expected 'openai' or 'ollama')")
