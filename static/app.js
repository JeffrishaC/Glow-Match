const quizForm = document.getElementById("quizForm");
const steps = Array.from(document.querySelectorAll(".quiz-step"));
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

let currentStep = 0;

function showStep(index) {
  currentStep = index;
  steps.forEach((stepEl, idx) => {
    stepEl.classList.toggle("active", idx === currentStep);
  });

  const total = steps.length;
  const pct = ((currentStep + 1) / total) * 100;
  progressFill.style.width = `${pct}%`;
  stepLabel.textContent = `Step ${currentStep + 1} of ${total}`;
  stepCategoryLabel.textContent = steps[currentStep].dataset.title || "";

  prevBtn.disabled = currentStep === 0;
  const isLast = currentStep === total - 1;
  nextBtn.hidden = isLast;
  submitBtn.hidden = !isLast;
  quizError.hidden = true;
}

function validateCurrentStep() {
  const activeStepEl = steps[currentStep];
  const radios = Array.from(activeStepEl.querySelectorAll('input[type="radio"]'));
  if (radios.length === 0) return true;

  const groupNames = [...new Set(radios.map((r) => r.name))];
  for (const name of groupNames) {
    const checked = activeStepEl.querySelector(`input[name="${name}"]:checked`);
    if (!checked) {
      quizError.textContent = "Please choose an option to continue.";
      quizError.hidden = false;
      return false;
    }
  }
  return true;
}

prevBtn.addEventListener("click", () => {
  if (currentStep > 0) showStep(currentStep - 1);
});

nextBtn.addEventListener("click", () => {
  if (validateCurrentStep() && currentStep < steps.length - 1) {
    showStep(currentStep + 1);
  }
});

// ---- Undertone swatches follow the skin depth chosen in Q1 ----
const UNDERTONE_SWATCHES = {
  fair:   { warm: "#F3D9B8", cool: "#F2CFC9", neutral: "#EDD3C0", olive: "#E3D4B2" },
  light:  { warm: "#EBC796", cool: "#E8B7B0", neutral: "#E2BFA5", olive: "#D6C396" },
  medium: { warm: "#DDAA72", cool: "#D6958B", neutral: "#D0A27F", olive: "#BDA46F" },
  tan:    { warm: "#C98B4E", cool: "#BC7468", neutral: "#BB8359", olive: "#A58A52" },
  brown:  { warm: "#A9692F", cool: "#9A5648", neutral: "#9A6444", olive: "#82683A" },
  deep:   { warm: "#824B20", cool: "#6E3A33", neutral: "#6F4430", olive: "#5A4627" },
};

function updateUndertoneSwatches() {
  const picked = quizForm.querySelector('input[name="skin_depth"]:checked');
  const depth = picked && UNDERTONE_SWATCHES[picked.value] ? picked.value : "medium";
  document.querySelectorAll("[data-tint]").forEach((dot) => {
    dot.style.background = UNDERTONE_SWATCHES[depth][dot.dataset.tint];
  });
}

quizForm.querySelectorAll('input[name="skin_depth"]').forEach((input) => {
  input.addEventListener("change", updateUndertoneSwatches);
});
updateUndertoneSwatches();

// Auto-advance slightly on the single-choice quiz steps 1..7 (step 8 has preferences, so it stays manual)
steps.slice(0, 7).forEach((stepEl, idx) => {
  stepEl.querySelectorAll('input[type="radio"]').forEach((input) => {
    input.addEventListener("change", () => {
      quizError.hidden = true;
      setTimeout(() => {
        if (currentStep === idx && currentStep < steps.length - 1) {
          showStep(currentStep + 1);
        }
      }, 180);
    });
  });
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
    `${profile.skin_depth_label} Skin \u00b7 ${profile.undertone_nuance} Undertone`;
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

quizForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!validateCurrentStep()) return;

  const formData = new FormData(quizForm);
  const payload = {
    skin_depth: formData.get("skin_depth") || "unsure",
    foundation_range: formData.get("foundation_range") || "none",
    sun_reaction: formData.get("sun_reaction") || "unsure",
    face_vs_arm: formData.get("face_vs_arm") || "unsure",
    undertone_cast: formData.get("undertone_cast") || "unsure",
    white_vs_cream: formData.get("white_vs_cream") || "unsure",
    lighting: formData.get("lighting") || "daylight",
    coverage_finish: formData.get("coverage_finish") || "natural_satin",
    lipstick_vibe: formData.get("lipstick_vibe") || "everyday_nude",
    user_notes: (formData.get("user_notes") || "").toString().trim(),
  };

  quizSection.hidden = true;
  resultsSection.hidden = true;
  loadingSection.hidden = false;

  try {
    const res = await fetch("/api/match", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      throw new Error("Could not compute shade matches.");
    }

    const data = await res.json();
    renderResults(data);
    loadingSection.hidden = true;
    resultsSection.hidden = false;
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (err) {
    loadingSection.hidden = true;
    quizSection.hidden = false;
    quizError.textContent = err.message || "Something went wrong. Please try again.";
    quizError.hidden = false;
  }
});

retakeBtn.addEventListener("click", () => {
  resultsSection.hidden = true;
  quizSection.hidden = false;
  showStep(0);
  window.scrollTo({ top: 0, behavior: "smooth" });
});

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

  // friendlier copy
  const hint = document.querySelector('.quiz-step[data-step="8"] .step-hint');
  if (hint) hint.textContent = "These preferences help us tailor your matches.";
}


polishPage();
showStep(0);