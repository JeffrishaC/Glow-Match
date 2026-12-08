# Glow Match (BestFit) 
**Camera-Free Online Shade & Undertone Finder**

Glow Match is a  beauty recommendation web application that diagnoses a user's skin depth and undertone through a 7-question interactive quiz plus a short preferences step—no camera, selfies, or lighting calibration required. It uses **CIELAB perceptual color math** to match products from a local dataset (`products.csv`) and leverages **Groq LLM** to generate personalized styling advice and routine tips.

---

## Key Features

- **100% Camera-Free Diagnosis:** Determines skin depth, undertone nuance (Warm, Cool, Neutral, Olive), and profile clarity from your answers on bare-skin shade, past foundation range, sun reaction, face-vs-arm comparison, skin tint, and the white-vs-cream fabric test. Every question has to be answered except the foundation question, which also offers "I don't wear foundation" and "I'm not sure".
- **Visual Skin Tone Picker:** The first question uses real face photos from Fair to Deep, so users can pick the face closest to their own skin instead of guessing from a colour name.
- **Depth-Aware Undertone Swatches:** The colour swatches in the undertone question (Warm, Cool, Neutral, Olive) change automatically to match the skin depth chosen in question 1, so deeper skin tones see deeper swatches.
- **Profile Clarity Score:** Shows how reliable the diagnosis is. It drops when undertone answers disagree, when depth answers conflict, when the user answers under indoor lights or while wearing makeup, and for each "I'm not sure".
- **CIELAB Perceptual Color Matching (Δ E):** Converts hex color codes into human-perceptual CIELAB coordinates (\(L^*, a^*, b^*\)) to find exact shade matches for foundations, brightening concealers, and mood-matched lipsticks.
- **Strict Local Catalog Grounding:** Recommends only verified products and shades stored in `data/products.csv`—zero hallucinated products.
- **AI-Personalised Insights (Groq LLM):** Enriches top matches with customized *"Why it fits"* explanations and application tips tailored to the user's quiz preferences and optional skin notes (with an automatic rule-based fallback if offline).
- **Responsive Editorial UI:** Built with lightweight vanilla HTML, CSS, and JavaScript featuring smooth step transitions, photo and swatch option cards, and expandable product details.

---

## Project Structure

```text
BestFit/
├── app/
│   ├── main.py                  # FastAPI server, routes, and static file mounting
│   ├── models.py                # Pydantic request/response validation schemas
│   └── services/
│       ├── dataset_loader.py    # Loads and indexes products.csv into memory
│       ├── quiz_engine.py       # Reads quiz.json and picks the next question
│       ├── matcher.py           # Depth resolution, undertone voting, CIELAB conversion, and ΔE scoring
│       └── groq_advisor.py      # Groq LLM integration for personalized copy & tips
├── data/
│   ├── quiz.json                # The quiz script: questions, options, images, ask_if / show_if rules
│   └── products.csv             # Local makeup product catalog with shade hex values
├── static/
│   ├── index.html               # 8-step quiz (7 questions + preferences) & results interface
│   ├── styles.css               # Custom editorial styling and responsive grid layout
│   ├── app.js                   # Quiz state management, API calls, and card rendering
│   └── img/                     # Face photos for the skin tone question (fair, light, medium, tan, brown, deep)
├── requirements.txt             # Python dependencies
└── README.md
```

---

## How It Works

### 1. Depth, Undertone Voting & Profile Clarity
The user completes a 7-question diagnostic (skin tone, undertone, and answering conditions) followed by a preferences step covering preferred coverage/finish (*Sheer & Dewy*, *Natural Satin*, *Full Velvet Matte*), and lipstick mood (*Everyday Nude*, *Rosy & Berry*, *Bold Statement*).

- **Skin depth** comes mainly from question 1 (the face photos). The foundation range (question 2) and sun reaction (question 3) act as a back-up and as a cross-check. If they disagree with question 1 by two or more levels, the profile clarity score is reduced. If the face is noticeably darker than the inner arm (question 4), the sun-reaction answer is ignored in that cross-check.
- **Undertone** is decided by weighted votes from the skin tint question (question 5) and the white-vs-cream test (question 6).
- **Profile Clarity %** is based on how strongly the undertone answers agree, then reduced for indoor lighting or makeup (question 7), conflicting answers, and "I'm not sure" answers.

### 2. Target Hex Generation & CIELAB Scoring (`matcher.py`)
- **Target Calibration:** Maps the diagnosed depth and undertone to a reference skin hex, shifting lightness ($L^*$) slightly higher for concealers and adjusting chroma ($a^*, b^*$) for lipsticks based on the selected mood.
- **Perceptual Distance ($\Delta E$):** Computes Euclidean distance in CIELAB space between the target color and every shade in `products.csv`:
  $$\Delta E = \sqrt{(L_1 - L_2)^2 + (a_1 - a_2)^2 + (b_1 - b_2)^2}$$
- **Ranking:** Combines $\Delta E$ proximity with formula/finish tag bonuses to compute a **Match %** and selects the top 3 products per category along with close alternate shades.

### 3. AI Personalization (`groq_advisor.py`)
The shortlisted products and user notes are sent to the **Groq API** to write natural *"Why it fits"* summaries and routine tips. If `GROQ_API_KEY` is not set, the app seamlessly falls back to built-in expert templates. If the user answered under indoor lights or while wearing makeup, the advice also includes a tip to re-check the shade in daylight.

---

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, Pydantic
- **Color Engine:** Pure Python (`math`, `csv`) CIELAB color space transformations
- **AI Layer:** Groq LLM SDK (with deterministic fallback)
- **Frontend:** HTML5, CSS3, Vanilla ES6 JavaScript

---

## Getting Started

### 1. Clone & Navigate to the Project
```bash
cd BestFit
```

### 2. Create a Virtual Environment & Install Dependencies
```bash
python -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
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

---

## API Reference

### `POST /api/match`
Evaluates user quiz responses and returns the diagnosed complexion profile, top 3 matches per category (`foundations`, `concealers`, `lipsticks`), and routine tips.

**Sample Request Body:**
```json
{
  "skin_depth": "medium",
  "foundation_range": "medium",
  "sun_reaction": "rarely_burns",
  "face_vs_arm": "slightly_darker",
  "undertone_cast": "warm",
  "white_vs_cream": "warm",
  "lighting": "daylight",
  "coverage_finish": "natural_satin",
  "lipstick_vibe": "rosy_berry",
  "user_notes": "Combination skin, prefer lightweight daily wear"
}
```

**Allowed values:**

| Field | Values |
|---|---|
| `skin_depth` | `fair`, `light`, `medium`, `tan`, `brown`, `deep` (`unsure` is still accepted) |
| `foundation_range` | `lightest`, `light`, `medium`, `medium_deep`, `deep`, `none`, `unsure` |
| `sun_reaction` | `always_burns`, `burns_then_tans`, `sometimes_burns`, `rarely_burns`, `never_burns` |
| `face_vs_arm` | `noticeably_darker`, `slightly_darker`, `same` |
| `undertone_cast` | `warm`, `cool`, `neutral`, `olive` |
| `white_vs_cream` | `warm`, `cool`, `neutral` |
| `lighting` | `daylight`, `indoor`, `makeup_memory` |
| `coverage_finish` | `sheer_dewy`, `natural_satin`, `full_matte` |
| `lipstick_vibe` | `everyday_nude`, `rosy_berry`, `bold_statement` |

Fields that are left out use safe defaults, so older requests still work.