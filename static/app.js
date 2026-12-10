const quizForm = document.getElementById("quizForm");
const questionHost = document.getElementById("questionHost");
const prevBtn = document.getElementById("prevBtn");
const nextBtn = document.getElementById("nextBtn");
const submitBtn = document.getElementById("submitBtn");
const progressFill = document.getElementById("progressFill");
const stepLabel = document.getElementById("stepLabel");
const stepCategoryLabel = document.getElementById("stepCategoryLabel");
const quizError = document.getElementById("quizError");

const quizSection = document.getElementById("quizSection");
const loadingSection = document.getElementById("loadingSection");
const resultsSection = document.getElementById("resultsSection");
const retakeBtn = document.getElementById("retakeBtn");

// ---------------------------------------------------------------------------
// Layouts: how each "layout" name in quiz.json is drawn.
// All class names already exist in styles.css, so the look does not change.
//   grid     = classes of the grid that holds the options
//   card     = classes of each option card
//   img      = class of the <img> (omit when the layout has no picture)
//   size     = width/height attributes for the <img> (optional)
//   wrap     = put label + description inside <span class="pic-text">
//   imgAfter = picture after the text instead of before it
// ---------------------------------------------------------------------------
const LAYOUTS = {
  face_grid:   { grid: "options-grid depth-grid face-grid", card: "option-card", img: "face-img", size: 120 },
  photo_card:  { grid: "options-grid two-col", card: "option-card found-card", img: "found-img" },
  sun_card:    { grid: "options-grid two-col", card: "option-card sun-card", img: "sun-img", size: 72 },
  photo_top:   { grid: "options-grid three-col", card: "option-card pic-card pic-top", img: "opt-img", size: 84 },
  photo_left:  { grid: "options-grid two-col", card: "option-card pic-card pic-left", img: "opt-img", size: 72, wrap: true },
  photo_right: { grid: "options-grid two-col compact", card: "option-card pic-card pic-right", img: "opt-img", size: 64, wrap: true, imgAfter: true },
  arm_photo:   { grid: "options-grid two-col", card: "option-card arm-card", img: "arm-img" },
  text_only:   { grid: "options-grid two-col", card: "option-card" },
};

// ---- Quiz state (the server is stateless: we send all answers every time) ----
let answers = {};   // { question_id: value }, only for questions already answered
let history = [];   // responses from /api/quiz/next, one per question shown (used by Back)
let busy = false;

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

function showError(msg) {
  quizError.textContent = msg;
  quizError.hidden = false;
}

function buildOption(q, opt, layout, checked) {
  const title = `<span class="option-title">${escapeHtml(opt.label)}</span>`;
  const desc = opt.desc ? `<span class="option-desc">${escapeHtml(opt.desc)}</span>` : "";
  const dims = layout.size ? ` width="${layout.size}" height="${layout.size}"` : "";
  const img =
    layout.img && opt.image
      ? `<img class="${layout.img}" src="${escapeHtml(opt.image)}" alt="${escapeHtml(opt.alt)}"${dims} />`
      : "";
  const text = layout.wrap ? `<span class="pic-text">${title}${desc}</span>` : title + desc;
  const inner = layout.imgAfter ? text + img : img + text;
  return `
    <label class="${layout.card}">
      <input type="radio" name="${escapeHtml(q.id)}" value="${escapeHtml(opt.value)}"${checked ? " checked" : ""} />
      ${inner}
    </label>`;
}

function renderQuestion(q) {
  let body;
  if (q.layout === "textarea") {
    body = `
      <div class="sub-question">
        <textarea id="userNotes" name="${escapeHtml(q.id)}" rows="2" maxlength="${Number(q.max_length) || 400}"
          placeholder="${escapeHtml(q.placeholder)}">${escapeHtml(answers[q.id] || "")}</textarea>
      </div>`;
  } else {
    const layout = LAYOUTS[q.layout] || LAYOUTS.text_only;
    const saved = answers[q.id]; // set when the user comes back with the Back button
    const cards = q.options
      .map((opt) => buildOption(q, opt, layout, saved !== undefined ? saved === opt.value : opt.default))
      .join("");
    body = `<div class="${layout.grid}">${cards}</div>`;
  }

  questionHost.innerHTML = `
    <div class="quiz-step active" data-title="${escapeHtml(q.section)}">
      <h2>${escapeHtml(q.text)}</h2>
      <p class="step-hint">${escapeHtml(q.hint)}</p>
      ${body}
      <p class="option-note" role="status" hidden></p>
    </div>`;
  showNote(q);
}

// Shows the "note" that quiz.json gives to the picked option, if any.
function showNote(q) {
  const checked = questionHost.querySelector('input[type="radio"]:checked');
  const note = (q.options || []).find((o) => checked && o.value === checked.value)?.note || "";
  const box = questionHost.querySelector(".option-note");
  box.textContent = note;
  box.hidden = !note;
  return note;
}

function showResponse(resp) {
  const q = resp.question;
  renderQuestion(q);

  progressFill.style.width = `${(resp.step / resp.total) * 100}%`;
  stepLabel.textContent = `Step ${resp.step} of ${resp.total}`;
  stepCategoryLabel.textContent = q.section || "";

  const isLast = resp.step >= resp.total;
  prevBtn.disabled = history.length <= 1;
  nextBtn.hidden = isLast;
  submitBtn.hidden = !isLast;
  quizError.hidden = true;

  // Auto-advance shortly after a pick (not on the last question, so the user can review it)
  questionHost.querySelectorAll('input[type="radio"]').forEach((input) => {
    input.addEventListener("change", () => {
      quizError.hidden = true;
      // If there is a note, wait so the user can read it and press Continue
      if (showNote(q) || isLast) return;
      setTimeout(() => {
        if (history[history.length - 1] === resp) advance();
      }, 180);
    });
  });
}

// Returns the value for the question on screen, or null if a required one is unanswered.
function readCurrentAnswer() {
  const q = history[history.length - 1].question;
  if (q.layout === "textarea") {
    return questionHost.querySelector("textarea").value.trim(); // optional: "" is fine
  }
  const checked = questionHost.querySelector('input[type="radio"]:checked');
  return checked ? checked.value : null;
}

async function loadNext() {
  if (busy) return;
  busy = true;
  try {
    const res = await fetch("/api/quiz/next", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answers }),
    });
    if (!res.ok) throw new Error("Could not load the next question.");
    const resp = await res.json();
    if (resp.done) {
      busy = false;
      return submitQuiz();
    }
    history.push(resp);
    showResponse(resp);
  } catch (err) {
    showError(err.message || "Something went wrong. Please try again.");
  } finally {
    busy = false;
  }
}

function advance() {
  if (busy || history.length === 0) return;
  const value = readCurrentAnswer();
  if (value === null) {
    showError("Please choose an option to continue.");
    return;
  }
  answers[history[history.length - 1].question.id] = value;
  loadNext();
}

prevBtn.addEventListener("click", () => {
  if (busy || history.length <= 1) return;
  const left = history.pop();
  delete answers[left.question.id]; // the question we leave is no longer answered
  showResponse(history[history.length - 1]);
});

nextBtn.addEventListener("click", advance);

quizForm.addEventListener("submit", (e) => {
  e.preventDefault();
  advance(); // if the server says there is nothing left, loadNext() calls submitQuiz()
});

async function submitQuiz() {
  quizSection.hidden = true;
  resultsSection.hidden = true;
  loadingSection.hidden = false;

  try {
    // Questions that were skipped are simply missing; models.py supplies their defaults.
    const res = await fetch("/api/match", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(answers),
    });
    if (!res.ok) throw new Error("Could not compute shade matches.");

    renderResults(await res.json());
    loadingSection.hidden = true;
    resultsSection.hidden = false;
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (err) {
    loadingSection.hidden = true;
    quizSection.hidden = false;
    showError(err.message || "Something went wrong. Please try again.");
  }
}

retakeBtn.addEventListener("click", () => {
  answers = {};
  history = [];
  resultsSection.hidden = true;
  quizSection.hidden = false;
  window.scrollTo({ top: 0, behavior: "smooth" });
  loadNext();
});

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

function buildProductCard(product) {
  const best = product.best_shade;
  const altDots = (product.alternate_shades || [])
    .map(
      (s) => `<span class="alt-dot" style="background: ${escapeHtml(s.hex_value)};" title="${escapeHtml(s.colour_name)}"></span>`
    )
    .join("");
  const altNames = (product.alternate_shades || []).map((s) => escapeHtml(s.colour_name)).join(", ");

  const tags = (product.tags || [])
    .slice(0, 3)
    .map((t) => `<span class="tag-chip">${escapeHtml(t)}</span>`)
    .join("");

  return `
    <article class="product-card">
      <div class="shade-hero" style="background: ${escapeHtml(best.hex_value)};">
        <span class="match-pill">${product.match_score}% match</span>
      </div>

      <div class="card-body">
        <div class="brand-label">${escapeHtml(product.brand)}</div>
        <h4 class="product-name">${escapeHtml(product.name)}</h4>

        <div class="shade-line">
          <span class="shade-name">${escapeHtml(best.colour_name)}</span>
          <span class="shade-hex">${escapeHtml(best.hex_value)}</span>
        </div>

        ${
          altDots
            ? `<div class="alt-shades"><span class="alt-label">Also close</span>${altDots}<span class="alt-names">${altNames}</span></div>`
            : ""
        }

        <p class="why-text">${escapeHtml(product.why_it_fits)}</p>

        <details class="more-info">
          <summary>Product details</summary>
          <div class="more-inner">
            <div class="product-meta">
              <span>${escapeHtml(product.price_display)}</span>
              <span>&middot;</span>
              <span>${escapeHtml(product.product_undertone)} formula</span>
            </div>
            <p class="product-desc">${escapeHtml(product.description)}</p>
            ${tags ? `<div class="tags-row">${tags}</div>` : ""}
          </div>
        </details>
      </div>
    </article>
  `;
}

function renderResults(data) {
  const { profile, foundations, concealers, lipsticks, routine_tips, llm_powered } = data;

  document.getElementById("profileOrb").style.background = profile.reference_hex;
  document.getElementById("profileHex").textContent = profile.reference_hex;
  const cleanDepth = profile.skin_depth_label.split("/")[0].trim();
  const cleanUndertone = profile.undertone_nuance.replace("-", " ");
  document.getElementById("profileHeading").textContent =
  `${cleanDepth} Skin with a ${cleanUndertone} Glow`;
  document.getElementById("profileSummary").textContent = profile.summary;
  document.getElementById("confidenceNum").textContent = `${profile.confidence}%`;

  const llmBadge = document.getElementById("llmBadge");
  llmBadge.textContent = llm_powered ? "AI-personalised" : "Expert matched";

  const badgesEl = document.getElementById("profileBadges");
  badgesEl.innerHTML = (profile.trait_badges || [])
    .map((b) => `<span class="trait-badge">${escapeHtml(b)}</span>`)
    .join("");

  document.getElementById("foundationsGrid").innerHTML = foundations.map(buildProductCard).join("");
  document.getElementById("concealersGrid").innerHTML = concealers.map(buildProductCard).join("");
  document.getElementById("lipsticksGrid").innerHTML = lipsticks.map(buildProductCard).join("");

  document.getElementById("routineTipsList").innerHTML = (routine_tips || [])
    .map((tip) => `<li>${escapeHtml(tip)}</li>`)
    .join("");

  // Reset tabs to Foundation
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
  document.querySelector('.tab-btn[data-target="foundations"]').classList.add("active");
  document.querySelectorAll(".category-block").forEach((blk) => {
    blk.hidden = blk.dataset.group !== "foundations";
  });
}

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const target = btn.dataset.target;
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");

    document.querySelectorAll(".category-block").forEach((blk) => {
      blk.hidden = blk.dataset.group !== target;
    });
  });
});

// ---- Page polish (done in JS so index.html stays untouched) ----
function polishPage() {
  // remove the top status pill
  const pill = document.getElementById("apiStatusPill");
  if (pill) pill.remove();

  // neutral footer wording (no vendor names)
  const footerText = document.querySelector(".site-footer p");
  if (footerText) footerText.textContent = "Glow Match \u00b7 Camera-free shade & undertone finder";

  // simpler tabs: Foundation / Concealer / Lipstick (one category at a time)
  const labels = { foundations: "Foundation", concealers: "Concealer", lipsticks: "Lipstick" };
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    const target = btn.dataset.target;
    if (target === "all") {
      btn.remove();
    } else if (labels[target]) {
      btn.textContent = labels[target];
    }
  });
  const first = document.querySelector('.tab-btn[data-target="foundations"]');
  if (first) first.classList.add("active");
  document.querySelectorAll(".category-block").forEach((blk) => {
    blk.hidden = blk.dataset.group !== "foundations";
  });

}


polishPage();
loadNext();