(function () {
  "use strict";

  const STORAGE_KEY_DRAFT = "sanaebench_v1_draft";
  const STORAGE_KEY_BOARD = "sanaebench_v1_leaderboard";

  let benchmark = window.SANAEBENCH_DATA || null;
  let serverOnline = false;
  let serverRuns = [];
  let serverLeaderboard = [];
  let currentServerRunId = null;
  let loadedRunOutputs = {}; // task_id -> raw run entry from CLI result.json
  let sortKey = "total_score";
  let sortAsc = false;

  const state = createEmptyState();

  function createEmptyState() {
    return {
      model: {
        name: "",
        quantization: "",
        peak_vram_gb: "",
        avg_tokens_per_s: "",
        thinking_mode: "",
        vision_encoder: "",
        context_length: 8192,
        runs_per_task: 3,
      },
      tasks: {}, // task_id -> { status: 'untested'|'scored'|'skipped', criteria: {cid: num}, note: '' }
    };
  }

  function round2(n) {
    return Math.round((Number(n) || 0) * 100) / 100;
  }

  function fmtNum(n) {
    if (n === null || n === undefined || n === "" || Number.isNaN(Number(n))) return "—";
    return String(round2(n));
  }

  function showToast(msg) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => el.classList.remove("show"), 2400);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getTaskEntry(taskId) {
    if (!state.tasks[taskId]) {
      state.tasks[taskId] = { status: "untested", criteria: {}, note: "" };
    }
    return state.tasks[taskId];
  }

  function computeTaskScore(task) {
    const entry = state.tasks[task.id];
    if (!entry) return { status: "untested", score: null };
    if (entry.status === "skipped") return { status: "skipped", score: null };
    const criteriaValues = Object.values(entry.criteria || {}).filter(
      (v) => v !== null && v !== undefined && v !== ""
    );
    if (entry.status !== "scored" && criteriaValues.length === 0) {
      return { status: "untested", score: null };
    }
    let sum = 0;
    for (const c of task.rubric) {
      const val = Number(entry.criteria?.[c.id] ?? 0);
      sum += Math.max(0, Math.min(Number(c.max_score), Number.isFinite(val) ? val : 0));
    }
    return { status: "scored", score: round2(sum) };
  }

  function computeGrade(score, maxPossible, complete) {
    if (!complete || maxPossible <= 0) {
      return { code: "—", label: "测试尚未完成", description: "完成全部 10 项评分后显示最终评级" };
    }
    const norm = (score / maxPossible) * 100;
    const grades = [...benchmark.grades].sort((a, b) => b.min_score - a.min_score);
    for (const g of grades) {
      if (norm >= g.min_score - 1e-9) return g;
    }
    return grades[grades.length - 1];
  }

  function computeSummary() {
    let totalScore = 0;
    let totalMax = 0;
    let completed = 0;
    let skipped = 0;
    let textScore = 0;
    let textMax = 0;
    let textCompleted = 0;
    let visionScore = 0;

    const rows = benchmark.tasks.map((task) => {
      const res = computeTaskScore(task);
      const maxS = Number(task.max_score);
      totalMax += maxS;
      if (task.modality === "text") textMax += maxS;
      if (res.status === "scored") {
        totalScore += res.score;
        completed += 1;
        if (task.modality === "text") {
          textScore += res.score;
          textCompleted += 1;
        } else {
          visionScore += res.score;
        }
      } else if (res.status === "skipped") {
        skipped += 1;
      }
      return { task, ...res };
    });

    totalScore = round2(totalScore);
    textScore = round2(textScore);
    visionScore = round2(visionScore);
    const allComplete = completed === benchmark.tasks.length;
    const grade = computeGrade(totalScore, totalMax, allComplete);
    const textGrade = computeGrade(textScore, textMax, textCompleted === 7);

    return {
      totalScore,
      totalMax,
      completed,
      skipped,
      textScore,
      textMax,
      textCompleted,
      visionScore,
      grade,
      textGrade,
      rows,
    };
  }

  function saveDraft() {
    try {
      localStorage.setItem(STORAGE_KEY_DRAFT, JSON.stringify(state));
    } catch (_) {
      // Ignore quota errors
    }
  }

  function loadDraft() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY_DRAFT);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === "object") {
        Object.assign(state.model, parsed.model || {});
        state.tasks = parsed.tasks || {};
      }
    } catch (_) {
      // Ignore invalid localStorage
    }
  }

  function loadLocalBoard() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY_BOARD);
      return raw ? JSON.parse(raw) : [];
    } catch (_) {
      return [];
    }
  }

  function saveLocalBoard(entries) {
    localStorage.setItem(STORAGE_KEY_BOARD, JSON.stringify(entries));
  }

  function syncMetaInputsFromState() {
    document.getElementById("metaModel").value = state.model.name || "";
    document.getElementById("metaQuant").value = state.model.quantization || "";
    document.getElementById("metaVram").value = state.model.peak_vram_gb ?? "";
    document.getElementById("metaSpeed").value = state.model.avg_tokens_per_s ?? "";
    document.getElementById("metaThinking").value = state.model.thinking_mode || "";
    document.getElementById("metaVision").value = state.model.vision_encoder || "";
    document.getElementById("metaCtx").value = state.model.context_length ?? 8192;
    document.getElementById("metaRuns").value = state.model.runs_per_task ?? 3;
  }

  function readMetaInputsIntoState() {
    state.model.name = document.getElementById("metaModel").value.trim();
    state.model.quantization = document.getElementById("metaQuant").value.trim();
    state.model.peak_vram_gb = document.getElementById("metaVram").value;
    state.model.avg_tokens_per_s = document.getElementById("metaSpeed").value;
    state.model.thinking_mode = document.getElementById("metaThinking").value.trim();
    state.model.vision_encoder = document.getElementById("metaVision").value.trim();
    state.model.context_length = Number(document.getElementById("metaCtx").value) || 8192;
    state.model.runs_per_task = Number(document.getElementById("metaRuns").value) || 3;
    saveDraft();
  }

  async function copyText(text, successMsg) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(successMsg || "已复制到剪贴板");
    } catch (_) {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      showToast(successMsg || "已复制到剪贴板");
    }
  }

  function renderGradeScale() {
    const ul = document.getElementById("gradeScaleList");
    ul.innerHTML = benchmark.grades
      .map(
        (g) =>
          `<li><strong>${escapeHtml(g.code)} · ${escapeHtml(g.label)}</strong>（≥ ${g.min_score} 分）：${escapeHtml(g.description)}</li>`
      )
      .join("");
  }

  function renderSummaryAndOverview() {
    const summary = computeSummary();
    document.getElementById("totalScore").textContent = fmtNum(summary.totalScore);
    document.getElementById("visionScore").textContent = fmtNum(summary.visionScore);
    document.getElementById("textScore").textContent = fmtNum(summary.textScore);
    document.getElementById("textCompleted").textContent = String(summary.textCompleted);
    document.getElementById("completedCount").textContent = String(summary.completed);
    document.getElementById("skippedHint").textContent = summary.skipped
      ? `另有 ${summary.skipped} 项已跳过`
      : "未测试项可在下方展开评分";

    const gradeText =
      summary.grade.code !== "—"
        ? `${summary.grade.code} · ${summary.grade.label}`
        : summary.grade.label;
    document.getElementById("gradeLabel").textContent = gradeText;
    document.getElementById("gradeDesc").textContent = summary.grade.description;

    const pct = Math.round(((summary.completed + summary.skipped) / benchmark.tasks.length) * 100);
    document.getElementById("progressFill").style.width = `${pct}%`;

    const grid = document.getElementById("overviewGrid");
    grid.innerHTML = "";
    for (const row of summary.rows) {
      const div = document.createElement("div");
      div.className = `overview-item ${row.status}`;
      let statusText = "未测试";
      if (row.status === "scored") statusText = `${row.score} / ${row.task.max_score}`;
      else if (row.status === "skipped") statusText = "已跳过";
      div.innerHTML = `
        <span class="overview-name">${escapeHtml(row.task.code)}. ${escapeHtml(row.task.title_zh)}</span>
        <span class="overview-status">${escapeHtml(statusText)}</span>
      `;
      div.addEventListener("click", () => {
        const card = document.getElementById(`task-card-${row.task.id}`);
        if (card) {
          card.classList.add("open");
          card.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
      grid.appendChild(div);
    }

    // Update pills on each task card
    for (const row of summary.rows) {
      const pill = document.getElementById(`task-pill-${row.task.id}`);
      if (!pill) continue;
      pill.className = `task-score-pill ${row.status}`;
      if (row.status === "scored") pill.textContent = `${row.score} / ${row.task.max_score}`;
      else if (row.status === "skipped") pill.textContent = "已跳过";
      else pill.textContent = "未测试";
    }
  }

  function renderModelOutputHtml(task) {
    const rec = loadedRunOutputs[task.id];
    if (!rec) return "";
    if (rec.status === "skipped_text_only" || rec.status === "skipped_missing_asset") {
      return `
        <div class="section-label"><span>CLI 运行记录</span></div>
        <div class="model-output-box"><div class="model-output-meta">状态：已跳过 · ${escapeHtml(rec.skip_reason || "")}</div></div>
      `;
    }
    const runs = rec.runs || [];
    if (!runs.length) return "";
    const blocks = runs
      .map((r, i) => {
        const imgTag = r.image ? ` · 图片: ${escapeHtml(r.image.filename)}` : "";
        const speedTag = r.avg_tokens_per_s != null ? ` · ${r.avg_tokens_per_s} tok/s` : "";
        const errHtml = r.error
          ? `<div class="badge fail">错误：${escapeHtml(r.error)}</div>`
          : "";
        const turnsHtml = (r.turns || [])
          .map((t) => {
            const thinkHtml = t.thinking
              ? `<details class="think-details"><summary>查看思考过程（&lt;think&gt;）</summary><pre>${escapeHtml(t.thinking)}</pre></details>`
              : "";
            const turnLabel = task.multi_turn ? `<div><strong>第 ${t.turn} 轮回答：</strong></div>` : "";
            return `${turnLabel}<div class="model-output-text">${escapeHtml(t.content)}</div>${thinkHtml}`;
          })
          .join("<hr style='border:none;border-top:1px solid #d7ece0;margin:8px 0;' />");
        const checksHtml = (r.checks || [])
          .map((c) => `<span class="badge ${escapeHtml(c.status)}">${escapeHtml(c.message)}</span>`)
          .join("");
        return `
          <div class="model-output-box">
            <div class="model-output-meta"><strong>运行 #${r.run_index || i + 1}</strong>${imgTag}${speedTag} · 耗时 ${r.elapsed_s ?? "—"}s</div>
            ${errHtml}
            ${turnsHtml}
            ${checksHtml ? `<div class="checks-row">${checksHtml}</div>` : ""}
          </div>
        `;
      })
      .join("");
    return `<div class="section-label"><span>CLI 模型输出</span></div>${blocks}`;
  }

  function renderTaskCards() {
    const container = document.getElementById("taskCardsContainer");
    const openIds = new Set(
      Array.from(container.querySelectorAll(".task-card.open")).map((el) => el.dataset.taskId)
    );
    container.innerHTML = "";

    for (const task of benchmark.tasks) {
      const entry = getTaskEntry(task.id);
      const card = document.createElement("article");
      card.className = `task-card${openIds.has(task.id) ? " open" : ""}`;
      card.id = `task-card-${task.id}`;
      card.dataset.taskId = task.id;

      const modBadge =
        task.modality === "vision"
          ? `<span class="badge vision">视觉多模态</span>`
          : `<span class="badge text">纯文本</span>`;
      const tempBadge = `<span class="badge temp">T=${task.temperature}</span>`;
      const turnBadge = task.multi_turn ? `<span class="badge turn">${task.turns.length} 轮对话</span>` : "";

      let promptsHtml = "";
      if (task.multi_turn) {
        promptsHtml = task.turns
          .map(
            (pt, idx) => `
            <div class="turn-block">
              <div class="turn-header">
                <span>第 ${idx + 1} 轮</span>
                <button class="btn sm btn-copy-turn" data-turn-idx="${idx}">复制本轮</button>
              </div>
              <div class="prompt-box">${escapeHtml(pt)}</div>
            </div>
          `
          )
          .join("");
      } else {
        promptsHtml = `<div class="prompt-box">${escapeHtml(task.turns[0])}</div>`;
      }

      const notesHtml = (task.notes || []).length
        ? `<ul class="notes-list">${task.notes.map((n) => `<li>${escapeHtml(n)}</li>`).join("")}</ul>`
        : "";

      let answerKeyHtml = "";
      if (Array.isArray(task.answer_key) && task.answer_key.length) {
        const rows = task.answer_key
          .map(
            (k) => `
            <tr>
              <td>${k.index}</td>
              <td>${escapeHtml(k.statement)}</td>
              <td><strong>${k.correct ? "正确" : "错误"}</strong></td>
              <td>${escapeHtml(k.correction || "—")}</td>
            </tr>`
          )
          .join("");
        answerKeyHtml = `
          <table class="answer-key-table">
            <thead><tr><th>题号</th><th>陈述</th><th>答案</th><th>修正</th></tr></thead>
            <tbody>${rows}</tbody>
          </table>`;
      }

      const rubricHtml = task.rubric
        .map((c) => {
          const val = entry.criteria?.[c.id];
          const displayVal = val !== undefined && val !== null ? val : "";
          const half = round2(c.max_score / 2);
          return `
            <div class="rubric-row" data-crit-id="${escapeHtml(c.id)}">
              <div>
                <div class="rubric-label">${escapeHtml(c.label)}</div>
                <div class="rubric-desc">${escapeHtml(c.description)}</div>
              </div>
              <div class="rubric-controls">
                <button class="btn sm btn-quick-score" data-val="0">0</button>
                <button class="btn sm btn-quick-score" data-val="${half}">${half}</button>
                <button class="btn sm btn-quick-score" data-val="${c.max_score}">${c.max_score}</button>
                <input class="rubric-input" type="number" min="0" max="${c.max_score}" step="0.5" value="${escapeHtml(displayVal)}" placeholder="—" />
                <span class="rubric-max">/ ${c.max_score}</span>
              </div>
            </div>
          `;
        })
        .join("");

      const skipToggleHtml =
        task.modality === "vision"
          ? `<label class="skip-toggle"><input type="checkbox" class="skip-checkbox" ${entry.status === "skipped" ? "checked" : ""} /> 标记为纯文本跳过</label>`
          : "";

      card.innerHTML = `
        <div class="task-header">
          <div class="task-title-wrap">
            <span class="task-code">${escapeHtml(task.code)}</span>
            <span class="task-name">${escapeHtml(task.title_zh)}</span>
            <span class="task-en">${escapeHtml(task.title_en)}</span>
            ${modBadge} ${tempBadge} ${turnBadge}
          </div>
          <span id="task-pill-${escapeHtml(task.id)}" class="task-score-pill">未测试</span>
        </div>
        <div class="task-body">
          <div class="section-label">
            <span>测试提示词</span>
            <button class="btn sm btn-copy-all">${task.multi_turn ? "复制全部 4 轮" : "复制题目"}</button>
          </div>
          ${promptsHtml}
          ${notesHtml}
          <details class="ref-details">
            <summary>查看参考回答${task.answer_key ? "与标准答案表" : ""}</summary>
            <div class="ref-content">${escapeHtml(task.reference_answer)}${answerKeyHtml}</div>
          </details>
          ${renderModelOutputHtml(task)}
          <div class="section-label">
            <span>分项评分（满分 ${task.max_score} 分）</span>
            <div>
              <button class="btn sm btn-task-zero">全 0</button>
              <button class="btn sm btn-task-full">全满分</button>
              <button class="btn sm btn-task-clear">清空本题</button>
            </div>
          </div>
          <div class="rubric-list">${rubricHtml}</div>
          <div class="task-footer">
            <input type="text" class="task-note-input" placeholder="本题备注（可选）" value="${escapeHtml(entry.note || "")}" />
            ${skipToggleHtml}
          </div>
        </div>
      `;

      // Header toggle
      card.querySelector(".task-header").addEventListener("click", () => {
        card.classList.toggle("open");
      });

      // Copy buttons
      card.querySelector(".btn-copy-all").addEventListener("click", (e) => {
        e.stopPropagation();
        const text = task.multi_turn
          ? task.turns.map((t, i) => `【第 ${i + 1} 轮】\n${t}`).join("\n\n")
          : task.turns[0];
        copyText(text, `已复制 ${task.code} ${task.title_zh} 题目`);
      });

      card.querySelectorAll(".btn-copy-turn").forEach((btn) => {
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          const idx = Number(btn.dataset.turnIdx);
          copyText(task.turns[idx], `已复制第 ${idx + 1} 轮提示词`);
        });
      });

      // Rubric item interactions
      card.querySelectorAll(".rubric-row").forEach((rowEl) => {
        const cid = rowEl.dataset.critId;
        const critDef = task.rubric.find((c) => c.id === cid);
        const input = rowEl.querySelector(".rubric-input");

        const setCritValue = (rawVal) => {
          const ent = getTaskEntry(task.id);
          if (rawVal === "" || rawVal === null || rawVal === undefined) {
            delete ent.criteria[cid];
            input.value = "";
            if (Object.keys(ent.criteria).length === 0 && ent.status !== "skipped") {
              ent.status = "untested";
            }
          } else {
            const clamped = Math.max(0, Math.min(critDef.max_score, round2(rawVal)));
            ent.criteria[cid] = clamped;
            ent.status = "scored";
            input.value = String(clamped);
            const skipCb = card.querySelector(".skip-checkbox");
            if (skipCb) skipCb.checked = false;
          }
          saveDraft();
          renderSummaryAndOverview();
        };

        input.addEventListener("input", () => setCritValue(input.value));
        rowEl.querySelectorAll(".btn-quick-score").forEach((btn) => {
          btn.addEventListener("click", () => setCritValue(Number(btn.dataset.val)));
        });
      });

      // Task bulk actions
      card.querySelector(".btn-task-full").addEventListener("click", () => {
        const ent = getTaskEntry(task.id);
        ent.status = "scored";
        for (const c of task.rubric) ent.criteria[c.id] = c.max_score;
        saveDraft();
        renderTaskCards();
        renderSummaryAndOverview();
      });

      card.querySelector(".btn-task-zero").addEventListener("click", () => {
        const ent = getTaskEntry(task.id);
        ent.status = "scored";
        for (const c of task.rubric) ent.criteria[c.id] = 0;
        saveDraft();
        renderTaskCards();
        renderSummaryAndOverview();
      });

      card.querySelector(".btn-task-clear").addEventListener("click", () => {
        state.tasks[task.id] = { status: "untested", criteria: {}, note: getTaskEntry(task.id).note };
        saveDraft();
        renderTaskCards();
        renderSummaryAndOverview();
      });

      card.querySelector(".task-note-input").addEventListener("input", (e) => {
        getTaskEntry(task.id).note = e.target.value;
        saveDraft();
      });

      const skipCb = card.querySelector(".skip-checkbox");
      if (skipCb) {
        skipCb.addEventListener("change", () => {
          const ent = getTaskEntry(task.id);
          if (skipCb.checked) {
            ent.status = "skipped";
            ent.criteria = {};
          } else {
            ent.status = Object.keys(ent.criteria || {}).length ? "scored" : "untested";
          }
          saveDraft();
          renderTaskCards();
          renderSummaryAndOverview();
        });
      }

      container.appendChild(card);
    }

    renderSummaryAndOverview();
  }

  function buildMarkdownReport() {
    readMetaInputsIntoState();
    const s = computeSummary();
    const m = state.model;
    const gradeText = s.grade.code !== "—" ? `${s.grade.code} · ${s.grade.label}` : s.grade.label;
    const lines = [
      `# ${benchmark.name} 测试报告`,
      "",
      `> ${benchmark.subtitle}`,
      "",
      "## 模型与环境信息",
      "",
      "| 项目 | 数值 |",
      "| --- | --- |",
      `| 模型名称 | ${m.name || "—"} |`,
      `| 量化精度 | ${m.quantization || "—"} |`,
      `| 峰值显存 | ${m.peak_vram_gb !== "" && m.peak_vram_gb != null ? `${m.peak_vram_gb} GB` : "—"} |`,
      `| 生成速度 | ${m.avg_tokens_per_s !== "" && m.avg_tokens_per_s != null ? `${m.avg_tokens_per_s} tokens/s` : "—"} |`,
      `| 上下文长度 | ${m.context_length || 8192} |`,
      `| 思考模式 | ${m.thinking_mode || "—"} |`,
      `| 视觉编码器 | ${m.vision_encoder || "—"} |`,
      `| 每题运行次数 | ${m.runs_per_task || 3} |`,
      "",
      "## 评分总览",
      "",
      `- **累计得分**：${s.totalScore} / ${s.totalMax}`,
      `- **纯文本得分**：${s.textScore} / ${s.textMax}（${s.textCompleted}/7）`,
      `- **已完成**：${s.completed}/10 项${s.skipped ? `（已跳过 ${s.skipped} 项）` : ""}`,
      `- **最终评级**：${gradeText}`,
      "",
      "| 编号 | 测试模块 | 类型 | 得分 | 备注 |",
      "| --- | --- | --- | --- | --- |",
    ];
    for (const row of s.rows) {
      const mod = row.task.modality === "vision" ? "视觉" : "文本";
      const scoreText =
        row.status === "scored"
          ? `${row.score} / ${row.task.max_score}`
          : row.status === "skipped"
          ? "已跳过"
          : "未测试";
      const note = String(getTaskEntry(row.task.id).note || "").replace(/\|/g, "\\|");
      lines.push(`| ${row.task.code} | ${row.task.title_zh}（${row.task.title_en}） | ${mod} | ${scoreText} | ${note || "—"} |`);
    }
    return lines.join("\n");
  }

  function heatColor(score) {
    if (score === null || score === undefined) return "#e5ebf3";
    if (score >= 9) return "#2e8b57";
    if (score >= 7.5) return "#6bbf8c";
    if (score >= 5.5) return "#f4c96b";
    return "#e88a8a";
  }

  function renderLeaderboard() {
    const tbody = document.getElementById("leaderboardBody");
    const emptyEl = document.getElementById("leaderboardEmpty");
    const localEntries = loadLocalBoard().map((e) => ({ ...e, _source: "local" }));
    const srvEntries = serverLeaderboard.map((e) => ({ ...e, _source: "server" }));
    const combined = [...srvEntries, ...localEntries];

    if (!combined.length) {
      tbody.innerHTML = "";
      emptyEl.classList.remove("hidden");
      return;
    }
    emptyEl.classList.add("hidden");

    combined.sort((a, b) => {
      const va = a[sortKey];
      const vb = b[sortKey];
      if (typeof va === "string" || typeof vb === "string") {
        return sortAsc
          ? String(va || "").localeCompare(String(vb || ""))
          : String(vb || "").localeCompare(String(va || ""));
      }
      const na = va === null || va === undefined || va === "" ? -1 : Number(va);
      const nb = vb === null || vb === undefined || vb === "" ? -1 : Number(vb);
      return sortAsc ? na - nb : nb - na;
    });

    tbody.innerHTML = combined
      .map((e, idx) => {
        const gradeCode =
          e.grade && e.grade.code && e.grade.code !== "—" ? e.grade.code : "未完成";
        const strip = benchmark.tasks
          .map((t) => {
            const sc = e.task_scores ? e.task_scores[t.code] : null;
            const title = `${t.code} ${t.title_zh}: ${sc == null ? "未测试" : sc}`;
            return `<span class="heat-cell" title="${escapeHtml(title)}" style="background:${heatColor(sc)}"></span>`;
          })
          .join("");
        const actionBtn =
          e._source === "local"
            ? `<button class="btn sm danger btn-del-local" data-id="${escapeHtml(e.local_id)}">删除</button>`
            : `<button class="btn sm btn-load-board-srv" data-run-id="${escapeHtml(e.run_id)}">加载</button>`;
        return `
          <tr>
            <td>${idx + 1}</td>
            <td><strong>${escapeHtml(e.model_name || "未命名")}</strong></td>
            <td><span class="badge ${e._source === "server" ? "pass" : "temp"}">${e._source === "server" ? "results/" : "浏览器"}</span></td>
            <td>${escapeHtml(e.quantization || "—")}</td>
            <td>${e.peak_vram_gb != null && e.peak_vram_gb !== "" ? `${e.peak_vram_gb} GB` : "—"}</td>
            <td>${e.avg_tokens_per_s != null && e.avg_tokens_per_s !== "" ? `${e.avg_tokens_per_s}` : "—"}</td>
            <td><strong>${fmtNum(e.total_score)}</strong></td>
            <td>${fmtNum(e.text_score)}</td>
            <td>${escapeHtml(gradeCode)}</td>
            <td><span class="heat-strip">${strip}</span></td>
            <td>${actionBtn}</td>
          </tr>
        `;
      })
      .join("");

    tbody.querySelectorAll(".btn-del-local").forEach((btn) => {
      btn.addEventListener("click", () => {
        const list = loadLocalBoard().filter((item) => item.local_id !== btn.dataset.id);
        saveLocalBoard(list);
        renderLeaderboard();
        showToast("已从本地榜单删除");
      });
    });

    tbody.querySelectorAll(".btn-load-board-srv").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await loadServerRun(btn.dataset.runId);
        switchTab("scorecard");
      });
    });
  }

  function applyImportedResult(data) {
    if (!data || typeof data !== "object") {
      showToast("无效的 JSON 数据");
      return;
    }
    if (data.model && typeof data.model === "object") {
      state.model = { ...state.model, ...data.model };
      syncMetaInputsFromState();
    }
    loadedRunOutputs = data.tasks && !data.scoring ? {} : data.tasks || {};

    const incomingScoring = (data.scoring && data.scoring.tasks) || data.scoring_tasks || data.scorecard_tasks;
    if (incomingScoring && typeof incomingScoring === "object") {
      state.tasks = {};
      for (const task of benchmark.tasks) {
        const entry = incomingScoring[task.id];
        if (!entry) continue;
        state.tasks[task.id] = {
          status: entry.status || "untested",
          criteria: entry.criteria || {},
          note: entry.note || "",
        };
      }
    } else if (data.tasks && typeof data.tasks === "object") {
      // Fresh CLI result.json with outputs: mark skipped tasks accordingly
      for (const task of benchmark.tasks) {
        const raw = data.tasks[task.id];
        if (raw && (raw.status === "skipped_text_only" || raw.status === "skipped_missing_asset")) {
          state.tasks[task.id] = { status: "skipped", criteria: {}, note: raw.skip_reason || "" };
        }
      }
    }

    saveDraft();
    renderTaskCards();
    showToast("已导入评分/运行数据");
  }

  async function detectServerAndRefresh() {
    if (location.protocol === "file:") return;
    try {
      const resp = await fetch("/api/results");
      if (!resp.ok) return;
      const payload = await resp.json();
      serverOnline = true;
      serverRuns = payload.results || [];
      const pill = document.getElementById("serverStatus");
      pill.textContent = `已连接本地服务（${serverRuns.length} 条运行记录）`;
      pill.classList.add("online");
      document.getElementById("serverRunControls").classList.remove("hidden");

      const sel = document.getElementById("serverRunSelect");
      sel.innerHTML = `<option value="">选择本地运行结果...</option>` +
        serverRuns
          .map(
            (r) =>
              `<option value="${escapeHtml(r.run_id)}">${escapeHtml(r.model?.name || r.run_id)} (${fmtNum(r.summary?.total_score)}分 · ${escapeHtml(r.run_id)})</option>`
          )
          .join("");

      const lbResp = await fetch("/api/leaderboard");
      if (lbResp.ok) {
        const lbData = await lbResp.json();
        serverLeaderboard = lbData.entries || [];
        renderLeaderboard();
      }
    } catch (_) {
      serverOnline = false;
    }
  }

  async function loadServerRun(runId) {
    if (!runId) return;
    try {
      const resp = await fetch(`/api/results/${encodeURIComponent(runId)}`);
      if (!resp.ok) {
        showToast("加载运行结果失败");
        return;
      }
      const data = await resp.json();
      currentServerRunId = runId;
      document.getElementById("btnSaveServerScores").disabled = false;
      applyImportedResult(data);
    } catch (_) {
      showToast("无法连接到本地服务");
    }
  }

  async function saveScoresToServer() {
    if (!currentServerRunId || !serverOnline) return;
    readMetaInputsIntoState();
    const s = computeSummary();
    const tasksPayload = {};
    for (const row of s.rows) {
      const ent = getTaskEntry(row.task.id);
      tasksPayload[row.task.id] = {
        status: row.status,
        score: row.score,
        criteria: ent.criteria || {},
        note: ent.note || "",
      };
    }
    try {
      const resp = await fetch(`/api/results/${encodeURIComponent(currentServerRunId)}/scores`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scorer: "human",
          model: {
            quantization: state.model.quantization,
            peak_vram_gb: state.model.peak_vram_gb === "" ? null : Number(state.model.peak_vram_gb),
            avg_tokens_per_s: state.model.avg_tokens_per_s === "" ? null : Number(state.model.avg_tokens_per_s),
            thinking_mode: state.model.thinking_mode,
            vision_encoder: state.model.vision_encoder,
          },
          tasks: tasksPayload,
        }),
      });
      if (!resp.ok) {
        showToast("保存到结果目录失败");
        return;
      }
      showToast("评分已保存至 results/ 并更新 report.md");
      await detectServerAndRefresh();
    } catch (_) {
      showToast("保存请求失败");
    }
  }

  function switchTab(tabName) {
    document.querySelectorAll(".tab-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tabName);
    });
    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("active", p.id === `tab-${tabName}`);
    });
    if (tabName === "leaderboard") renderLeaderboard();
  }

  function bindEvents() {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    ["metaModel", "metaQuant", "metaVram", "metaSpeed", "metaThinking", "metaVision", "metaCtx", "metaRuns"].forEach(
      (id) => {
        document.getElementById(id).addEventListener("input", readMetaInputsIntoState);
      }
    );

    document.getElementById("btnCopyReport").addEventListener("click", () => {
      copyText(buildMarkdownReport(), "已复制 Markdown 测试报告");
    });

    document.getElementById("btnSaveLocalBoard").addEventListener("click", () => {
      readMetaInputsIntoState();
      const s = computeSummary();
      const taskScores = {};
      for (const row of s.rows) taskScores[row.task.code] = row.score;
      const list = loadLocalBoard();
      list.unshift({
        local_id: `local_${Date.now()}`,
        model_name: state.model.name || "未命名模型",
        quantization: state.model.quantization,
        peak_vram_gb: state.model.peak_vram_gb === "" ? null : Number(state.model.peak_vram_gb),
        avg_tokens_per_s: state.model.avg_tokens_per_s === "" ? null : Number(state.model.avg_tokens_per_s),
        total_score: s.totalScore,
        text_score: s.textScore,
        grade: s.grade,
        task_scores: taskScores,
      });
      saveLocalBoard(list);
      renderLeaderboard();
      showToast("已保存到本地对比榜");
    });

    document.getElementById("btnExportJson").addEventListener("click", () => {
      readMetaInputsIntoState();
      const s = computeSummary();
      const scoringTasks = {};
      for (const row of s.rows) {
        const ent = getTaskEntry(row.task.id);
        scoringTasks[row.task.id] = {
          status: row.status,
          score: row.score,
          criteria: ent.criteria || {},
          note: ent.note || "",
        };
      }
      const payload = {
        schema_version: "1.0",
        benchmark_id: benchmark.id,
        benchmark_name: benchmark.name,
        model: state.model,
        tasks: loadedRunOutputs,
        scoring: {
          scorer: "human",
          updated_at: new Date().toISOString(),
          tasks: scoringTasks,
        },
      };
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const safeName = (state.model.name || "sanaebench").replace(/[^A-Za-z0-9._-]+/g, "_");
      a.download = `sanaebench_${safeName}.json`;
      a.click();
      URL.revokeObjectURL(url);
      showToast("已导出评分 JSON");
    });

    document.getElementById("btnImportJson").addEventListener("click", () => {
      document.getElementById("importFileInput").click();
    });

    document.getElementById("importFileInput").addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        try {
          applyImportedResult(JSON.parse(String(reader.result || "{}")));
        } catch (_) {
          showToast("JSON 文件解析失败");
        }
      };
      reader.readAsText(file, "utf-8");
      e.target.value = "";
    });

    document.getElementById("btnExpandAll").addEventListener("click", () => {
      document.querySelectorAll(".task-card").forEach((c) => c.classList.add("open"));
    });

    document.getElementById("btnCollapseAll").addEventListener("click", () => {
      document.querySelectorAll(".task-card").forEach((c) => c.classList.remove("open"));
    });

    document.getElementById("btnReset").addEventListener("click", () => {
      if (!confirm("确定要重置当前全部评分和模型信息吗？")) return;
      Object.assign(state, createEmptyState());
      loadedRunOutputs = {};
      currentServerRunId = null;
      document.getElementById("btnSaveServerScores").disabled = true;
      localStorage.removeItem(STORAGE_KEY_DRAFT);
      syncMetaInputsFromState();
      renderTaskCards();
      showToast("已重置评分表");
    });

    document.getElementById("btnLoadServerRun").addEventListener("click", () => {
      const sel = document.getElementById("serverRunSelect");
      loadServerRun(sel.value);
    });

    document.getElementById("btnSaveServerScores").addEventListener("click", saveScoresToServer);

    document.getElementById("btnRefreshLeaderboard").addEventListener("click", () => {
      detectServerAndRefresh();
      renderLeaderboard();
      showToast("已刷新榜单");
    });

    document.querySelectorAll(".leaderboard-table th[data-sort]").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (sortKey === key) sortAsc = !sortAsc;
        else {
          sortKey = key;
          sortAsc = key === "model_name";
        }
        renderLeaderboard();
      });
    });
  }

  async function init() {
    if (!benchmark && location.protocol !== "file:") {
      const resp = await fetch("/api/tasks");
      if (resp.ok) benchmark = await resp.json();
    }
    if (!benchmark) {
      document.body.innerHTML = "<p style='padding:24px'>无法加载题库数据，请先运行 python -m sanaebench sync-web。</p>";
      return;
    }

    loadDraft();
    syncMetaInputsFromState();
    renderGradeScale();
    renderTaskCards();
    bindEvents();
    renderLeaderboard();
    await detectServerAndRefresh();
  }

  init();
})();
