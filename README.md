# Glow Match
**Camera-Free Online Shade & Undertone Finder**

Glow Match is a beauty recommendation web application that diagnoses a user's skin depth and undertone through an adaptive **10 to 14 question** interactive quiz—no camera, selfies, or lighting calibration required. It uses **CIELAB perceptual color math** to match products from a local dataset (`products.csv`) and leverages **Groq LLM** to refine subtle nuances and generate personalized styling advice and routine tips.

---

## Key Features

- **100% Camera-Free Adaptive Diagnosis:** Asks 10 to 14 questions (skipping redundant steps and hiding mismatched options automatically) covering answering conditions, bare-skin depth, past foundation range, sun reaction, face-vs-arm comparison, inner-arm cast, white-vs-cream test, wrist veins, neck match, past foundation issues, skin type, finish, lipstick mood, and optional skin notes.
- **Visual Skin Tone Picker:** Uses real face photos from Fair to Deep, so users can pick the face closest to their own skin instead of guessing from a colour name.
- **Depth-Aware Undertone Swatches:** The inner-arm photos in the undertone question (Warm, Cool, Neutral, Olive) change automatically to match the chosen skin depth.
- **Profile Clarity Score (40%–97%):** Shows how reliable the diagnosis is. It drops when undertone answers disagree, when depth answers conflict, when the user answers under indoor lights or while wearing makeup/from memory, and for each `"I'm not sure"` answer.
- **CIELAB Perceptual Color Matching (ΔE):** Converts hex color codes into human-perceptual CIELAB coordinates ($L^*, a^*, b^*$)—with dedicated reference coordinates for Fair–Deep across Cool, Warm, Neutral, and Olive—to find exact shade matches for foundations, brightening concealers (`+3.5` $L^*$), and mood-matched lipsticks.
- **Strict Local Catalog Grounding:** Recommends only verified products and shades stored in `data/products.csv`—zero hallucinated products, with color correctors and novelty lip shades filtered out.
- **AI-Personalised Insights (Groq LLM):** Enriches top matches with customized *"Why it fits"* explanations and application tips tailored to the user's quiz preferences and optional skin notes (with an automatic rule-based fallback if offline).
- **Responsive Editorial UI:** Built with lightweight vanilla HTML, CSS, and JavaScript featuring smooth step transitions, photo option cards, and expandable product details.

---

## Project Structure

```text
Glow-Match-main/
├── app/
│   ├── main.py                  # FastAPI server, routes (/api/quiz/next, /api/match), static hosting
│   ├── models.py                # Pydantic request/response validation schemas
│   └── services/
│       ├── dataset_loader.py    # Loads and indexes products.csv into memory
│       ├── quiz_engine.py       # Reads quiz.json and picks the next adaptive question
│       ├── matcher.py           # Depth resolution, undertone voting, CIELAB conversion, and ΔE scoring
│       └── groq_advisor.py      # Groq LLM integration for nuance & personalized copy
├── data/
│   ├── quiz.json                # All quiz questions, options, images, and ask_if / show_if rules
│   └── products.csv             # Local makeup product catalog with shade hex values
├── static/
│   ├── index.html               # Quiz shell & results interface
│   ├── styles.css               # Custom editorial styling and responsive grid layout
│   ├── app.js                   # Adaptive quiz state management, API calls, and card rendering
│   └── img/                     # Face, foundation, sun, inner-arm, and option reference images
├── tests/
│   ├── test_quiz_engine.py      # Unit tests for quiz.json rules & adaptive branching
│   └── test_matcher.py          # Unit tests for CIELAB matching, olive hexes, and category ranking
├── pytest.ini
├── requirements.txt             # Python dependencies
└── README.md
```

---

## How It Works

### 1. Adaptive Quiz, Depth, Undertone Voting & Profile Clarity
The backend (`quiz_engine.py` + `quiz.json`) serves one question at a time via `POST /api/quiz/next`. Depending on earlier answers, users complete between **10 and 14 questions**:

- **Skin depth** comes mainly from the face photos (`skin_depth`). The foundation range (`foundation_range`) and sun reaction (`sun_reaction`) act as a backup and cross-check. If the face is noticeably darker than the inner arm (`face_vs_arm`), sun reaction is ignored in that cross-check.
- **Undertone** is decided by weighted votes from the inner-arm photo (`undertone_cast`), white-vs-cream test (`white_vs_cream`), wrist vein color (`vein_color`), and past foundation problems (`shade_problem`), with dedicated `"olive"` target coordinates when an olive nuance is detected.
- **Lightness & Finish** are refined using neck comparison (`neck_match`), past shade issues (`shade_problem`), skin type (`skin_type`), and preferred coverage/finish (`coverage_finish`).
- **Profile Clarity %** is calculated from undertone vote margin, then reduced for indoor lighting or makeup/memory (`lighting`), conflicting answers, and `"I'm not sure"` picks.

### 2. Target Hex Generation & CIELAB Scoring (`matcher.py`)
- **Target Calibration:** Maps the diagnosed depth and undertone (Cool, Warm, Neutral, or Olive) to a calibrated reference hex, adjusts lightness from neck/skin-type/shade-problem clues, shifts $L^*$ by `+3.5` for concealers, and scores lipsticks by depth, undertone, and selected lip mood (`lipstick_vibe`).
- **Perceptual Distance ($\Delta E$):** Computes Euclidean distance in CIELAB space between the target color and every shade in `products.csv`:
  $$\Delta E = \sqrt{(L_1 - L_2)^2 + (a_1 - a_2)^2 + (b_1 - b_2)^2}$$
- **Ranking:** Combines $\Delta E$ proximity with undertone and formula/finish tag bonuses to select the top 3 brand-varied products per category along with 2 close alternate shades.

### 3. AI Personalization (`groq_advisor.py`)
First, Groq refines subtle undertone nuances and priority formula keywords from quiz answers and optional `user_notes`. After `matcher.py` shortlists the catalog matches, Groq generates natural *"Why it fits"* summaries and routine tips. If `GROQ_API_KEY` is not set, the app seamlessly falls back to built-in templates.

---

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, Pydantic
- **Color Engine:** Pure Python (`math`, `csv`) CIELAB color space transformations
- **AI Layer:** Groq LLM SDK (with deterministic fallback)
- **Frontend:** HTML5, CSS3, Vanilla ES6 JavaScript

---

## Getting Started

### 1. Navigate to the Project Folder
```bash
cd Glow-Match-main
```

### 2. Create a Virtual Environment & Install Dependencies
```bash
python -m venv .venv
source .venv/bin/activate        # On Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configure Environment Variables (Optional for AI Copy)
Create a `.env` file or export your Groq API key in your terminal:
```bash
export GROQ_API_KEY="your_groq_api_key_here"   # Windows PowerShell: $env:GROQ_API_KEY="your_key"
```
*(Note: The app works completely offline without an API key using its built-in rule-based advisor.)*

### 4. Run the Application
```bash
uvicorn app.main:app --reload
```
Open your browser and visit **`http://127.0.0.1:8000`**.

### 5. Run the Automated Tests
```bash
pip install pytest
pytest
```

---

## API Reference

### `POST /api/quiz/next`
Accepts `{ "answers": { ... } }` collected so far and returns the next applicable question, resolved options/hints/images, and `step` / `total` progress (or `{ "done": true }`).

### `POST /api/match`
Evaluates user quiz responses and returns the diagnosed complexion profile, top 3 matches per category (`foundations`, `concealers`, `lipsticks`), and routine tips.

**Sample Request Body:**
```json
{
  "lighting": "daylight",
  "skin_depth": "medium",
  "foundation_range": "medium",
  "sun_reaction": "rarely_burns",
  "face_vs_arm": "slightly_darker",
  "undertone_cast": "olive",
  "white_vs_cream": "neutral",
  "vein_color": "neutral",
  "neck_match": "same",
  "shade_problem": "none",
  "skin_type": "combination",
  "coverage_finish": "natural_satin",
  "lipstick_vibe": "rosy_berry",
  "user_notes": "Combination skin, prefer lightweight daily wear"
}
```

**Allowed values:**

| Field | Values |
|---|---|
| `lighting` | `daylight`, `indoor`, `makeup_memory` |
| `skin_depth` | `fair`, `light`, `medium`, `tan`, `brown`, `deep` (`unsure` is accepted) |
| `foundation_range` | `lightest`, `light`, `medium`, `medium_deep`, `deep`, `none`, `unsure` |
| `sun_reaction` | `always_burns`, `burns_then_tans`, `sometimes_burns`, `rarely_burns`, `never_burns` (`unsure` is accepted) |
| `face_vs_arm` | `noticeably_darker`, `slightly_darker`, `same` (`unsure` is accepted) |
| `undertone_cast` | `warm`, `cool`, `neutral`, `olive` (`unsure` is accepted) |
| `white_vs_cream` | `warm`, `cool`, `neutral` (`unsure` is accepted) |
| `vein_color` | `warm`, `cool`, `neutral`, `unsure` |
| `neck_match` | `lighter`, `same`, `darker`, `unsure` |
| `shade_problem` | `none`, `too_yellow`, `too_pink`, `ashy`, `too_light`, `too_dark`, `oxidizes` |
| `skin_type` | `oily`, `combination`, `normal`, `dry`, `unsure` |
| `coverage_finish` | `sheer_dewy`, `natural_satin`, `full_matte` |
| `lipstick_vibe` | `everyday_nude`, `rosy_berry`, `bold_statement` |

Skipped questions are omitted from the payload; `models.py` supplies safe defaults for any missing fields.