"""Optional NVIDIA GPU VRAM peak monitor using nvidia-smi."""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
from typing import Optional


def query_nvidia_vram_mib() -> Optional[float]:
    """Return total used GPU memory across NVIDIA GPUs in MiB, or None if unavailable."""
    if shutil.which("nvidia-smi") is None:
        return None
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return None
        values = []
        for line in proc.stdout.strip().splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                values.append(float(line))
            except ValueError:
                continue
        if not values:
            return None
        return max(values)
    except Exception:
        return None


class VramMonitor:
    """Context manager polling nvidia-smi in the background to track peak VRAM in GB."""

    def __init__(self, enabled: bool = True, interval_s: float = 0.25) -> None:
        self.enabled = enabled and (shutil.which("nvidia-smi") is not None)
        self.interval_s = interval_s
        self._peak_mib: Optional[float] = None
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    @property
    def peak_mib(self) -> Optional[float]:
        return self._peak_mib

    @property
    def peak_gb(self) -> Optional[float]:
        if self._peak_mib is None:
            return None
        return round(self._peak_mib / 1024.0, 2)

    def _sample_once(self) -> None:
        val = query_nvidia_vram_mib()
        if val is not None:
            if self._peak_mib is None or val > self._peak_mib:
                self._peak_mib = val

    def _loop(self) -> None:
        while not self._stop.is_set():
            self._sample_once()
            self._stop.wait(self.interval_s)

    def __enter__(self) -> "VramMonitor":
        if self.enabled:
            self._sample_once()
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.enabled:
            self._stop.set()
            if self._thread is not None:
                self._thread.join(timeout=2.0)
            self._sample_once()
