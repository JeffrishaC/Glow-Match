# Glow Match (BestFit) ✨
**Camera-Free Online Shade & Undertone Finder**

Glow Match is a full-stack beauty recommendation web application that diagnoses a user's skin depth and undertone through a 6-step interactive quiz—no camera, selfies, or lighting calibration required. It uses **CIELAB perceptual color math** to match products from a local dataset (`products.csv`) and leverages **Groq LLM** to generate personalized styling advice and routine tips.

---

## 🌟 Key Features

- **100% Camera-Free Diagnosis:** Determines skin depth, undertone nuance (Warm, Cool, Neutral, Olive), and profile confidence from four proven undertone indicators (vein color, jewelry preference, sun reaction, and white-fabric cast).
- **CIELAB Perceptual Color Matching (Δ E):** Converts hex color codes into human-perceptual CIELAB coordinates (\(L^*, a^*, b^*\)) to find exact shade matches for foundations, brightening concealers, and mood-matched lipsticks.
- **Strict Local Catalog Grounding:** Recommends only verified products and shades stored in `data/products.csv`—zero hallucinated products.
- **AI-Personalised Insights (Groq LLM):** Enriches top matches with customized *"Why it fits"* explanations and application tips tailored to the user's quiz preferences and optional skin notes (with an automatic rule-based fallback if offline).
- **Responsive Editorial UI:** Built with lightweight vanilla HTML, CSS, and JavaScript featuring smooth step transitions, interactive swatch cards, and expandable product details.

---

## 🏗️ Project Structure

```text
BestFit/
├── app/
│   ├── main.py                  # FastAPI server, routes, and static file mounting
│   ├── models.py                # Pydantic request/response validation schemas
│   └── services/
│       ├── dataset_loader.py    # Loads and indexes products.csv into memory
│       ├── matcher.py           # Undertone voting, CIELAB conversion, and ΔE scoring
│       └── groq_advisor.py      # Groq LLM integration for personalized copy & tips
├── data/
│   └── products.csv             # Local makeup product catalog with shade hex values
├── static/
│   ├── index.html               # 6-step quiz & results interface
│   ├── styles.css               # Custom editorial styling and responsive grid layout
│   └── app.js                   # Quiz state management, API calls, and card rendering
├── requirements.txt             # Python dependencies
└── README.md
```

---

## ⚙️ How It Works

### 1. Undertone Voting & Profile Clarity
The user completes a 6-step quiz covering skin depth, undertone indicators, preferred coverage/finish (*Sheer & Dewy*, *Natural Satin*, *Full Velvet Matte*), and lipstick mood (*Everyday Nude*, *Rosy & Berry*, *Bold Statement*). The backend tallies weighted undertone votes and computes a **Profile Clarity %** based on signal consistency.

### 2. Target Hex Generation & CIELAB Scoring (`matcher.py`)
- **Target Calibration:** Maps the diagnosed depth and undertone to a reference skin hex, shifting lightness ($L^*$) slightly higher for concealers and adjusting chroma ($a^*, b^*$) for lipsticks based on the selected mood.
- **Perceptual Distance ($\Delta E$):** Computes Euclidean distance in CIELAB space between the target color and every shade in `products.csv`:
  $$\Delta E = \sqrt{(L_1 - L_2)^2 + (a_1 - a_2)^2 + (b_1 - b_2)^2}$$
- **Ranking:** Combines $\Delta E$ proximity with formula/finish tag bonuses to compute a **Match %** and selects the top 3 products per category along with close alternate shades.

### 3. AI Personalization (`groq_advisor.py`)
The shortlisted products and user notes are sent to the **Groq API** to write natural *"Why it fits"* summaries and routine tips. If `GROQ_API_KEY` is not set, the app seamlessly falls back to built-in expert templates.

---

## 🛠️ Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, Pydantic
- **Color Engine:** Pure Python (`math`, `csv`) CIELAB color space transformations
- **AI Layer:** Groq LLM SDK (with deterministic fallback)
- **Frontend:** HTML5, CSS3, Vanilla ES6 JavaScript

---

## 🚀 Getting Started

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
export GROQ_API_KEY="your_groq_api_key_here"   # Windows PowerShell: \$env:GROQ_API_KEY="your_key"
```
*(Note: The app works completely offline without an API key using its built-in rule-based advisor.)*

### 4. Run the Application
```bash
uvicorn app.main:app --reload
```
Open your browser and visit **`http://127.0.0.1:8000`**.

---

## 📡 API Reference

### `POST /api/match`
Evaluates user quiz responses and returns the diagnosed complexion profile, top 3 matches per category (`foundations`, `concealers`, `lipsticks`), and routine tips.

**Sample Request Body:**
```json
{
  "skin_depth": "medium",
  "vein_color": "green",
  "jewelry_preference": "gold",
  "sun_reaction": "tan_easily",
  "natural_cast": "golden",
  "coverage_finish": "natural_satin",
  "lipstick_vibe": "rosy_berry",
  "user_notes": "Combination skin, prefer lightweight daily wear"
}
```
