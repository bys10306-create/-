/* المصحح الذكي - واجهة ويب تعمل كتطبيق (PWA) */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

const state = {
  apiKey: localStorage.getItem("grader_api_key") || "",
};

const STATUS_LABELS = {
  queued: "في الانتظار",
  processing: "قيد التصحيح",
  done: "مكتمل",
  failed: "فشل",
};

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  for (const child of children) {
    if (child) node.append(child);
  }
  return node;
}

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (state.apiKey) headers["X-API-Key"] = state.apiKey;
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const data = await response.json();
      detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail || data);
    } catch { /* keep statusText */ }
    throw new Error(`${response.status} — ${detail}`);
  }
  return response.json();
}

function statusBadge(status, extra = "") {
  const cls = "badge" + (status === "done" ? " ok" : status === "failed" ? " err" : "") + extra;
  return el("span", { class: cls, text: STATUS_LABELS[status] || status });
}

/* ---------------- مفتاح الخدمة ---------------- */

function initKeyPanel() {
  const panel = $("#key-panel");
  const input = $("#key-input");
  const status = $("#key-status");
  $("#key-btn").addEventListener("click", () => panel.classList.toggle("hidden"));
  $("#key-save").addEventListener("click", () => {
    state.apiKey = input.value.trim();
    localStorage.setItem("grader_api_key", state.apiKey);
    input.value = "";
    status.textContent = state.apiKey ? "حُفظ المفتاح في هذا الجهاز." : "أُزيل المفتاح.";
    panel.classList.add("hidden");
  });
  if (!state.apiKey) {
    panel.classList.remove("hidden");
    status.textContent = "لا يوجد مفتاح محفوظ بعد.";
  }
}

/* ---------------- التبويبات ---------------- */

function initTabs() {
  $$(".tab").forEach((tab) => tab.addEventListener("click", () => {
    $$(".tab").forEach((t) => t.classList.toggle("active", t === tab));
    $("#tab-new").classList.toggle("hidden", tab.dataset.tab !== "new");
    $("#tab-history").classList.toggle("hidden", tab.dataset.tab !== "history");
    if (tab.dataset.tab === "history") loadHistory();
  }));
}

/* ---------------- الأوراق: كل ورقة قد تحمل عدة صفحات ---------------- */

let submissions = [];
let submissionSeq = 0;

function addSubmission() {
  submissions.push({ id: ++submissionSeq, name: "", files: [] });
  renderSubmissions();
}

function submissionsUrls(submission) {
  if (!submission.urls || submission.urls.length !== submission.files.length) {
    submission.urls = submission.files.map((file) => URL.createObjectURL(file));
  }
  return submission.urls;
}

function renderSubmissions() {
  const box = $("#submissions");
  box.innerHTML = "";
  if (!submissions.length) {
    box.append(el("p", { class: "muted small", text: "أضف ورقة واحدة على الأقل." }));
    return;
  }
  for (const submission of submissions) {
    const fileInput = el("input", { type: "file", accept: "image/*", multiple: true });
    fileInput.addEventListener("change", () => {
      submission.files = [...fileInput.files];
      submission.urls = null;
      renderSubmissions();
    });
    const chips = el("div", { class: "previews" });
    for (const file of submission.files) {
      chips.append(el("span", { class: "chip", text: file.name }));
    }
    const nameInput = el("input", {
      type: "text",
      class: "sub-name",
      placeholder: `اسم الطالب (ورقة ${submission.id})`,
      value: submission.name,
    });
    nameInput.addEventListener("input", (event) => { submission.name = event.target.value; });
    box.append(el("div", { class: "submission" }, [
      el("div", { class: "submission-head" }, [
        nameInput,
        el("button", {
          type: "button",
          class: "row-remove",
          text: "✕",
          title: "حذف الورقة",
          onclick: () => {
            submissions = submissions.filter((item) => item.id !== submission.id);
            renderSubmissions();
          },
        }),
      ]),
      fileInput,
      chips,
      el("p", { class: "muted small", text: submission.files.length > 1
        ? `${submission.files.length} صفحات ستُقرأ كإجابة واحدة` : "" }),
    ]));
  }
}

/* ---------------- النموذج والإرسال ---------------- */

let questions = [];
let questionSeq = 0;

function addQuestion(withDefaults = false) {
  questions.push({
    id: ++questionSeq,
    text: "",
    modelAnswer: "",
    rubric: withDefaults
      ? [
          { desc: "يذكر الملفات الثلاثة والربط النجمي", max: 3 },
          { desc: "يذكر الزوايا المتساوية 120 درجة", max: 2 },
          { desc: "يذكر السلك المتعادل (الخط الصفري)", max: 2 },
          { desc: "يذكر نقل التيار بثلاثة خطوط", max: 2 },
          { desc: "وضوح الإجابة ودقتها", max: 1 },
        ]
      : [{ desc: "", max: 1 }],
  });
  renderQuestions();
}

function labelledField(label, control) {
  return el("label", { class: "field" }, [el("span", { text: label }), control]);
}

function renderQuestions() {
  const box = $("#questions");
  box.innerHTML = "";
  questions.forEach((question, index) => {
    const card = el("div", { class: "submission" });
    card.append(el("div", { class: "submission-head" }, [
      el("span", { class: "batch-name", text: `سؤال ${index + 1}` }),
      el("button", {
        type: "button", class: "row-remove", text: "✕", title: "حذف السؤال",
        disabled: questions.length === 1 ? "" : null,
        onclick: () => {
          questions = questions.filter((item) => item.id !== question.id);
          renderQuestions();
        },
      }),
    ]));

    const textArea = el("textarea", { rows: "2", placeholder: "نص السؤال..." });
    textArea.value = question.text;
    textArea.addEventListener("input", (event) => { question.text = event.target.value; });
    card.append(labelledField("نص السؤال", textArea));

    const modelArea = el("textarea", { rows: "2", placeholder: "الإجابة النموذجية (اختياري)..." });
    modelArea.value = question.modelAnswer;
    modelArea.addEventListener("input", (event) => { question.modelAnswer = event.target.value; });
    card.append(labelledField("الإجابة النموذجية", modelArea));

    card.append(el("div", { class: "rubric-head" }, [
      el("span", { text: "معايير التصحيح" }),
      el("button", {
        type: "button", class: "btn ghost small", text: "+ معيار",
        onclick: () => { question.rubric.push({ desc: "", max: 1 }); renderQuestions(); },
      }),
    ]));
    question.rubric.forEach((criterion) => {
      const description = el("input", { type: "text", placeholder: "وصف المعيار..." });
      description.value = criterion.desc;
      description.addEventListener("input", (event) => { criterion.desc = event.target.value; });
      const maxPoints = el("input", { type: "number", min: "0", step: "0.5", title: "الدرجة القصوى" });
      maxPoints.value = String(criterion.max);
      maxPoints.addEventListener("input", (event) => { criterion.max = parseFloat(event.target.value) || 0; });
      card.append(el("div", { class: "rubric-row" }, [
        description,
        maxPoints,
        el("button", {
          type: "button", class: "row-remove", text: "✕", title: "حذف المعيار",
          onclick: () => {
            question.rubric = question.rubric.filter((item) => item !== criterion);
            renderQuestions();
          },
        }),
      ]));
    });
    box.append(card);
  });
}

function collectPayload(externalId) {
  const subject = $("#subject").value || null;
  return {
    external_id: externalId,
    subject,
    language: "ar",
    questions: questions.map((question, index) => ({
      id: `q${index + 1}`,
      text: question.text.trim(),
      subject,
      model_answer: question.modelAnswer.trim() || null,
      rubric: question.rubric.map((criterion, criterionIndex) => ({
        id: `c${criterionIndex + 1}`,
        description: criterion.desc.trim() || `معيار ${criterionIndex + 1}`,
        max_points: criterion.max || 1,
      })),
    })),
  };
}

function waitForJob(jobId) {
  return new Promise((resolve) => {
    const tick = async () => {
      try {
        const job = await api(`/grade/${jobId}`);
        if (job.status === "done" || job.status === "failed") return resolve(job);
        setTimeout(tick, 3000);
      } catch (error) {
        resolve({ status: "failed", error: error.message });
      }
    };
    tick();
  });
}

const batchResults = new Map();

function addBatchRow(submission) {
  const badge = statusBadge("queued");
  const score = el("span", { class: "batch-score", text: "—" });
  const viewButton = el("button", { type: "button", class: "btn ghost small", text: "عرض", disabled: "" });
  const row = el("div", { class: "batch-row" }, [
    el("span", { class: "batch-name", text: submission.name || `ورقة ${submission.id}` }),
    badge,
    score,
    viewButton,
  ]);
  const entry = { row, badge, score, viewButton, name: submission.name, jobId: null };
  viewButton.addEventListener("click", () => {
    const record = batchResults.get(row);
    if (record) renderResult(record.result, $("#result-panel"), record.jobId, record.reviews, record.urls || []);
  });
  $("#batch-table").append(row);
  return entry;
}

function updateBatchRow(entry, status, resultOrError) {
  entry.badge.textContent = STATUS_LABELS[status] || status;
  entry.badge.className = "badge" + (status === "done" ? " ok" : status === "failed" ? " err" : "");
  if (status === "done" && resultOrError) {
    batchResults.set(entry.row, { result: resultOrError, jobId: entry.jobId, reviews: [], urls: entry.urls || [] });
    entry.score.textContent = `${resultOrError.total_score ?? 0} / ${resultOrError.max_score ?? 0}`;
    entry.viewButton.removeAttribute("disabled");
  } else if (status === "failed") {
    entry.score.textContent = "خطأ";
    entry.score.title = String(resultOrError || "");
  }
}

function exportCsv() {
  if (!batchResults.size) {
    alert("لا توجد نتائج بعد.");
    return;
  }
  const rows = [["اسم الطالب", "الدرجة", "الحد الأعلى", "يحتاج مراجعة", "معرّف المهمة", "التغذية الراجعة"]];
  for (const record of batchResults.values()) {
    const { result, jobId, name } = record;
    rows.push([
      name || "", result.total_score ?? "", result.max_score ?? "",
      result.requires_review ? "نعم" : "لا", jobId || "",
      (result.feedback || "").replace(/\s+/g, " "),
    ]);
  }
  // BOM حتى يفتح Excel العربية بشكل صحيح.
  const csv = "\uFEFF" + rows
    .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(","))
    .join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  link.download = `grades-${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
}

async function submitGrade(event) {
  event.preventDefault();
  if (!state.apiKey) {
    $("#key-panel").classList.remove("hidden");
    return;
  }
  const valid = submissions.filter((submission) => submission.files.length);
  if (!valid.length) {
    alert("أضف صورة واحدة على الأقل لورقة.");
    return;
  }
  if (!questions.every((question) => question.text.trim())) {
    alert("اكتب نص كل سؤال.");
    return;
  }

  const button = $("#submit-btn");
  button.disabled = true;
  $("#result-panel").classList.add("hidden");
  $("#batch-panel").classList.remove("hidden");
  $("#batch-table").innerHTML = "";
  batchResults.clear();

  for (const submission of valid) {
    const entry = addBatchRow(submission);
    entry.urls = submissionsUrls(submission);
    try {
      const form = new FormData();
      form.append("payload", JSON.stringify(collectPayload(`ui-${Date.now()}-${submission.id}`)));
      for (const file of submission.files) form.append("files", file);
      const data = await api("/grade", { method: "POST", body: form });
      entry.jobId = data.job_id;
      updateBatchRow(entry, "queued");
      const job = await waitForJob(data.job_id);
      updateBatchRow(entry, job.status, job.status === "done" ? job.result : job.error);
      if (job.status === "done") {
        renderResult(job.result, $("#result-panel"), data.job_id, [], submissionsUrls(submission));
      }
    } catch (error) {
      updateBatchRow(entry, "failed", error.message);
    }
  }
  button.disabled = false;
}

/* ---------------- عرض النتيجة ---------------- */

function renderOverlays(result, imageUrls) {
  const card = el("div", { class: "card" }, [el("h2", { text: "مواضع الكلمات غير المؤكدة على الصورة" })]);
  const words = (result.transcript || []).flatMap((line) =>
    (line.words || []).map((word) => ({ ...word, page: line.page, line_no: line.line_no })));
  for (let index = 0; index < imageUrls.length; index++) {
    const page = index + 1;
    const wrap = el("div", { class: "overlay-wrap" }, [el("img", { src: imageUrls[index], alt: `صفحة ${page}` })]);
    const flagged = words.filter((word) => word.page === page && word.box
      && (word.source !== "read" || word.confidence < 0.7));
    for (const word of flagged) {
      const [ymin, xmin, ymax, xmax] = word.box;
      wrap.append(el("span", {
        class: "word-box",
        title: `${word.text} (${word.source}) سطر ${word.line_no}`,
        style: `top:${ymin / 10}%;left:${xmin / 10}%;width:${(xmax - xmin) / 10}%;height:${(ymax - ymin) / 10}%;`,
      }));
    }
    card.append(wrap);
    if (!flagged.length) {
      card.append(el("p", { class: "muted small", text: `صفحة ${page}: لا كلمات غير مؤكدة.` }));
    }
  }
  return card;
}

function renderResult(result, container, jobId = null, reviews = [], imageUrls = []) {
  container.innerHTML = "";
  container.classList.remove("hidden");
  if (!result) return;
  const reviewMap = new Map((reviews || []).map((review) => [review.criterion_id, review]));

  const stats = result.stats || {};
  const hero = el("div", { class: "score-hero" }, [
    el("div", {}, [
      el("div", { class: "label", text: "الدرجة الكلية" }),
      el("div", { class: "big", text: `${result.total_score ?? 0} / ${result.max_score ?? 0}` }),
    ]),
    el("div", {}, [
      el("div", { class: "label", text: `الكلمات المقروءة: ${stats.total_words ?? 0}` }),
      el("div", { class: "label", text: `الثقة: ${Math.round((stats.avg_confidence || 0) * 100)}%` }),
    ]),
  ]);
  container.append(hero);

  if (result.usage) {
    container.append(el("p", { class: "muted small", text:
      `الاستدعاءات: ${result.usage.calls} • التوكنات: ${result.usage.input_tokens} إدخال / ${result.usage.output_tokens} إخراج • الكلفة: ${result.usage.cost_usd}$` }));
  }

  const uncertain = stats.uncertain_words || [];
  if (uncertain.length) {
    const card = el("div", { class: "card" }, [el("h2", { text: `كلمات لم تُقرأ بثقة (${uncertain.length})` })]);
    for (const item of uncertain) {
      card.append(el("span", { class: "uncertain-word", text: `${item.word} (سطر ${item.line_no})` }));
    }
    container.append(card);
  }

  if (result.transcript_text) {
    container.append(el("div", { class: "card" }, [
      el("h2", { text: "النص المقروء" }),
      el("div", { class: "transcript", text: result.transcript_text }),
    ]));
  }

  if (imageUrls.length) {
    container.append(renderOverlays(result, imageUrls));
  }

  for (const question of result.questions || []) {
    const card = el("div", { class: "card" });
    card.append(el("div", { class: "row space" }, [
      el("h2", { text: `السؤال ${question.question_id}` }),
      el("span", {
        class: "badge" + (question.total_score === question.max_score ? " ok" : ""),
        text: `${question.total_score} / ${question.max_score}`,
      }),
    ]));
    for (const criterion of question.criteria || []) {
      const review = reviewMap.get(criterion.id);
      const shownScore = review ? review.score : criterion.score;
      const percent = criterion.max_points ? Math.round((shownScore / criterion.max_points) * 100) : 0;
      const scoreLabel = el("span", { text: `${shownScore} / ${criterion.max_points}` });
      const bar = el("div", { class: "bar" }, [el("i", { style: `width:${percent}%` })]);
      const block = el("div", { class: "criterion" }, [
        el("div", { class: "head" }, [el("span", { text: criterion.id }), scoreLabel]),
        bar,
        el("div", { class: "just", text: criterion.justification || "" }),
      ]);
      if (review && review.note) {
        block.append(el("div", { class: "evidence", text: "ملاحظة المعلم: " + review.note }));
      }
      if (criterion.evidence) {
        block.append(el("div", { class: "evidence", text: "الدليل: " + criterion.evidence }));
      }
      if (jobId) {
        // المعلم يعتمد أو يعدّل درجة النظام.
        const scoreInput = el("input", {
          type: "number", min: "0", max: String(criterion.max_points), step: "0.25", value: String(shownScore),
        });
        const noteInput = el("input", {
          type: "text", class: "review-note", placeholder: "ملاحظة المراجعة (اختياري)", value: review?.note || "",
        });
        const status = el("span", { class: "muted small" });
        const saveButton = el("button", {
          type: "button", class: "btn ghost small", text: "اعتماد",
          onclick: async () => {
            try {
              const data = await api(`/grade/${jobId}/review`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  criterion_id: criterion.id,
                  score: parseFloat(scoreInput.value),
                  note: noteInput.value.trim() || null,
                }),
              });
              const saved = (data.reviews || []).find((item) => item.criterion_id === criterion.id);
              const newScore = saved ? saved.score : parseFloat(scoreInput.value);
              scoreLabel.textContent = `${newScore} / ${criterion.max_points}`;
              const newPercent = criterion.max_points ? Math.round((newScore / criterion.max_points) * 100) : 0;
              bar.firstChild.style.width = `${newPercent}%`;
              status.textContent = "تم الحفظ ✓";
            } catch (error) {
              status.textContent = error.message;
            }
          },
        });
        block.append(el("div", { class: "review-row" }, [scoreInput, noteInput, saveButton, status]));
      }
      card.append(block);
    }
    if (question.feedback) {
      card.append(el("div", { class: "feedback", text: question.feedback }));
    }
    const reasons = question.review_reasons || [];
    if (reasons.length) {
      const list = el("ul", { class: "reasons" });
      for (const reason of reasons) list.append(el("li", { text: reason }));
      card.append(el("p", { class: "muted small", text: "يحتاج مراجعة المعلم:" }), list);
    }
    container.append(card);
  }

  container.scrollIntoView({ behavior: "smooth", block: "start" });
}

/* ---------------- السجل ---------------- */

async function loadHistory() {
  const list = $("#history-list");
  if (!state.apiKey) {
    list.innerHTML = "";
    list.append(el("p", { class: "muted", text: "أدخل مفتاح الخدمة أولاً." }));
    return;
  }
  list.innerHTML = "";
  list.append(el("p", { class: "muted", text: "جارٍ التحميل..." }));
  try {
    const jobs = await api("/jobs?limit=20");
    list.innerHTML = "";
    if (!jobs.length) {
      list.append(el("p", { class: "muted", text: "لا توجد مهام بعد." }));
      return;
    }
    for (const job of jobs) {
      list.append(el("div", { class: "history-item", onclick: () => openHistoryJob(job.id) }, [
        el("div", {}, [
          el("div", { text: job.external_id || job.id }),
          el("div", { class: "meta", text: new Date(job.created_at * 1000).toLocaleString("ar") }),
        ]),
        statusBadge(job.status),
      ]));
    }
  } catch (error) {
    list.innerHTML = "";
    list.append(el("div", { class: "error", text: error.message }));
  }
}

async function openHistoryJob(id) {
  const panel = $("#history-result");
  panel.innerHTML = "";
  panel.classList.remove("hidden");
  try {
    const job = await api(`/grade/${id}`);
    if (job.status === "done") {
      renderResult(job.result, panel, job.id, job.reviews || []);
    } else if (job.status === "failed") {
      panel.append(el("div", { class: "error", text: job.error || "فشلت المهمة" }));
    } else {
      panel.append(el("p", { class: "muted", text: STATUS_LABELS[job.status] || job.status }));
    }
  } catch (error) {
    panel.append(el("div", { class: "error", text: error.message }));
  }
}

/* ---------------- بدء التشغيل ---------------- */

document.addEventListener("DOMContentLoaded", () => {
  initKeyPanel();
  initTabs();
  addSubmission();
  addQuestion(true);
  $("#add-submission").addEventListener("click", addSubmission);
  $("#add-question").addEventListener("click", () => addQuestion());
  $("#grade-form").addEventListener("submit", submitGrade);
  $("#refresh-history").addEventListener("click", loadHistory);
  $("#export-csv").addEventListener("click", exportCsv);
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }
});
