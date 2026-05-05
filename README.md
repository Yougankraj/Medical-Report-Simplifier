# AI Medical Report Simplifier

Upload a photo of your lab report or paste the text — get back plain English that actually tells you what your results mean.

---

## What it does

- **Reads images** — Snap a photo of a printed lab report and it'll OCR the values out spatially, row by row.
- **Reads text** — Paste copied text from a PDF or email. It handles messy formats, commas in numbers, inline results — all of it.
- **Fuzzy matching** — "Hb", "HGB", "haemoglobin" — it recognises abbreviations and typos across all test names.
- **Plain English** — Flags what's high or low and explains what it means, no medical jargon.

---

## How it works

**1. You send a request**
POST to `/api/v1/simplify-report` with either an image or text in a form field.

**2. Extraction**
Image → Tesseract OCR groups words by their Y-coordinate into rows, then filters out noise like patient name, date, lab ID, etc. Text → regex splits by newline, semicolon, pipe, or inline commas.

**3. Normalization**
Fuzzy-matches every test name against the knowledge base (threshold: 75). Extracts numeric values, detects reference ranges, labels each result `low` / `normal` / `high`.

**4. Summary generation**
Looks up plain-language explanations for anything abnormal and stitches them into a single readable sentence. Normal results get a clean "all within range" message.

**5. You get back JSON**
Structured test results, a summary string, a status field, and a confidence score (average of extraction + normalization confidence).

---

## Quick start

```bash
# 1. Install Tesseract (required for image input)
sudo apt install tesseract-ocr   # Ubuntu
brew install tesseract           # macOS

# 2. Install Python deps
pip install -r requirements.txt

# 3. Run
python main.py   # starts on http://localhost:8001

# 4. Try it
curl -X POST http://localhost:8001/api/v1/simplify-report \
  -F "text=Hemoglobin 10.5 g/dL (Low) 12.0-17.5"
```
OUTPUT

```json
{
  "tests": [
    {
      "name": "Hemoglobin",
      "value": 10.5,
      "unit": "g/dL",
      "status": "low",
      "ref_range": { "low": 12.0, "high": 17.5 }
    }
  ],
  "summary": "Low hemoglobin indicates a reduced number of red blood cells, which may relate to anemia.",
  "status": "ok",
  "confidence": 0.87
}
```


```SH
curl -X POST "http://127.0.0.1:8001/api/v1/simplify-report"         -H "accept: application/json"         -H "Content-Type: multipart/form-data"         -F "image=@demo2.webp"
```
![Demo image](demo2.webp)

OUTPUT

```JSON
{
  "tests": [
    {
      "name": "Hemoglobin",
      "value": 12.5,
      "unit": "g/dL",
      "status": "low",
      "ref_range": {
        "low": 13,
        "high": 17
      }
    },
    {
      "name": "Red Blood Cells (RBC)",
      "value": 5.2,
      "unit": "million/uL",
      "status": "normal",
      "ref_range": {
        "low": 4.5,
        "high": 5.5
      }
    },
    {
      "name": "Hematocrit",
      "value": 57.5,
      "unit": "%",
      "status": "high",
      "ref_range": {
        "low": 40,
        "high": 50
      }
    },
    {
      "name": "White Blood Cells (WBC)",
      "value": 9000,
      "unit": "/uL",
      "status": "normal",
      "ref_range": {
        "low": 4000,
        "high": 11000
      }
    },
    {
      "name": "Platelets",
      "value": 150000,
      "unit": "lacs/cumm",
      "status": "normal",
      "ref_range": {
        "low": 150000,
        "high": 410000
      }
    }
  ],
  "summary": "Low hemoglobin indicates a reduced number of red blood cells, which may relate to anemia. A high hematocrit percentage means your blood has a higher proportion of red blood cells, often due to dehydration.",
  "status": "ok",
  "confidence": 0.89
}
```



Interactive API docs live at `http://localhost:8001/docs`.

---

## API

### `POST /api/v1/simplify-report`

| Field   | Type         | Required | Description                        |
|---------|--------------|----------|------------------------------------|
| `text`  | string       | optional | Raw text of a lab report           |
| `image` | file upload  | optional | Photo or scan of a lab report      |

At least one of `text` or `image` must be provided.

**Success response (`200`)**

```json
{
  "tests": [
    {
      "name": "Hemoglobin",
      "value": 10.5,
      "unit": "g/dL",
      "status": "low",
      "ref_range": { "low": 12.0, "high": 17.5 }
    }
  ],
  "summary": "Low hemoglobin indicates a reduced number of red blood cells, which may relate to anemia.",
  "status": "ok",
  "confidence": 0.87
}
```

**Error responses**

| Code  | When                                                      |
|-------|-----------------------------------------------------------|
| `400` | No input provided, or the image file is invalid           |
| `422` | No recognisable medical tests found in the input          |

---

## Supported tests

| Test                        | Unit        |
|-----------------------------|-------------|
| Hemoglobin                  | g/dL        |
| White Blood Cells (WBC)     | /uL         |
| Red Blood Cells (RBC)       | million/uL  |
| Platelets                   | lacs/cumm   |
| Hematocrit                  | %           |
| Fasting Blood Sugar         | mg/dL       |
| Total Cholesterol           | mg/dL       |
| Creatinine                  | mg/dL       |
| Thyroid Stimulating Hormone | mIU/L       |

To add more, just edit `medical_knowledge.json` and follow the same structure — standard name, aliases, unit, and low/normal/high explanations.

---

## Project files

```
├── main.py                  # FastAPI app and the single API endpoint
├── processor.py             # All the logic: OCR, extraction, normalization, summary
├── schemas.py               # Pydantic models for input/output validation
├── medical_knowledge.json   # The test database
└── requirements.txt         # Dependencies
```

---

## Dependencies

| Package                          | What it's for                     |
|----------------------------------|-----------------------------------|
| fastapi + uvicorn                | The web server                    |
| pytesseract + Pillow             | OCR on image inputs               |
| thefuzz + python-Levenshtein     | Fuzzy test-name matching (fast)   |
| pydantic                         | Request/response validation       |
| python-multipart                 | File upload handling in FastAPI   |

---

> ⚠️ **Disclaimer** — This is a tool for curiosity and convenience, not clinical decisions. Always talk to a doctor about your actual results.
