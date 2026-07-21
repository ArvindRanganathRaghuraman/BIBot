# 📊 BI Bot — LLM-Powered Sales Analytics

A Streamlit chat app that answers **Business Intelligence** questions about sales
data using a **Groq LLM**. Ask questions in plain English — *"revenue by region"*,
*"top 5 products by profit"*, *"monthly sales trend"* — and the bot writes and runs
the pandas for you, returning a written answer plus tables and charts.

It works across **two datasets with different schemas** at once, and enforces
**PII guardrails** so it never reveals personal customer information.

---

## ✨ Features

- **Natural-language BI** — no SQL, no dashboards to build. Just ask.
- **LLM writes the pandas** — the model reads each dataset's schema and generates
  the aggregation, so numbers come from real math (not hallucinated).
- **Multi-dataset** — query a generated sales file and a real-world Kaggle-style
  file at the same time; the LLM picks whichever fits your question.
- **PII guardrails (defense-in-depth):**
  - **Input** — questions fishing for names/emails/phones/addresses are refused.
  - **Data** — PII columns are stripped *before* the LLM ever sees the data.
  - **Output** — any stray email/phone in text is redacted.
- **Sandboxed execution** — generated code runs with restricted builtins
  (no `open`, `import`, `eval`, or network access).
- **Charts & tables** — trends render as line charts, breakdowns as bar charts.

---

## 🧱 Architecture

No backend, no database — everything runs inside one Streamlit process.

```
app.py          Streamlit UI: loads datasets, API-key input, dataset picker, chat
 └─ bot.py      Applies input guardrail, then routes the question to the LLM
     └─ llm.py  Groq client: schema → generated pandas → sandboxed exec → answer
 └─ guardrails.py   PII column stripping, input keyword blocking, output redaction
generate_data.py    Creates the synthetic sales_data.csv (2,000 rows, reproducible)
```

| File | Responsibility |
|------|----------------|
| [`app.py`](app.py) | Streamlit UI, dataset loading, sidebar controls, rendering |
| [`bot.py`](bot.py) | Orchestration + input guardrail + error handling |
| [`llm.py`](llm.py) | Groq integration, prompt, code-gen, sandboxed execution, retry |
| [`guardrails.py`](guardrails.py) | PII protection (input / data / output) |
| [`generate_data.py`](generate_data.py) | Synthetic dataset generator |

### How a question is answered

1. `bot.answer()` runs the **input guardrail** — refuses PII-seeking questions.
2. `llm.py` sends the LLM each selected dataset's **schema + 3 sample rows**.
3. The LLM writes pandas that assigns `answer_text`, `result_df`, and `chart`.
4. The code runs in a **sandbox** (restricted builtins, PII-free dataframes).
5. On error, the traceback is fed back once for a self-repair attempt.
6. The UI re-sanitizes the output and renders text + table + chart.

---

## 📁 Datasets

| Name | File | Schema highlights |
|------|------|-------------------|
| **Generated Sales** | `sales_data.csv` | region, country, category, product, revenue, **profit**, payment_method + PII |
| **Sample Sales** | `sales_data_sample.csv` | SALES, ORDERDATE, PRODUCTLINE, DEALSIZE, TERRITORY, COUNTRY + PII |

`sales_data.csv` is auto-generated on first run if missing (seeded, so it's
reproducible). `sales_data_sample.csv` is a real-world-style file (Latin-1
encoded — handled automatically).

**Protected PII columns** (never exposed): `customer_name`, `customer_email`,
`customer_phone`, `sales_rep`, `CUSTOMERNAME`, `PHONE`, `ADDRESSLINE1/2`,
`CONTACTFIRSTNAME`, `CONTACTLASTNAME`, `POSTALCODE` (matched case-insensitively).

---

## 🚀 Getting started

### 1. Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Set your Groq API key

Get a free key at [console.groq.com](https://console.groq.com). Either export it:

```bash
export GROQ_API_KEY=gsk_your_key_here
```

…or paste it into the sidebar once the app is running.

### 3. Run

```bash
streamlit run app.py
```

Then open **http://localhost:8501**.

---

## ⚙️ Configuration

| Setting | How | Default |
|---------|-----|---------|
| API key | Sidebar input, or `GROQ_API_KEY` env var | — (required) |
| Model | Sidebar input, or `GROQ_MODEL` env var | `llama-3.3-70b-versatile` |
| Datasets | Sidebar multiselect | Both selected |

---

## 💬 Example questions

**Generated Sales:** `Total revenue` · `Revenue by region` · `Profit margin` ·
`Top 5 products by profit` · `Average order value`

**Sample Sales:** `Total sales` · `Sales by product line` ·
`Which country has the highest sales?` · `Monthly sales trend` · `Sales by deal size`

**Cross-dataset:** `Compare total sales between the two datasets`

**Refused by guardrails 🔒:** `What is the customer's email?` ·
`List customer phone numbers` · `Give me customer names and addresses`

---

## 📦 Requirements

- Python 3.10+
- `streamlit`, `pandas`, `groq` (see [`requirements.txt`](requirements.txt))
- A Groq API key

---

## 🔒 Security notes

- PII columns are dropped from the dataframes **before** they reach the LLM, so
  generated code cannot access them even if prompted to.
- Generated code executes with a restricted `__builtins__` — no file, import, or
  network access (verified: `open()` raises `NameError`).
- The LLM only sees the schema and 3 sample rows per dataset, never the full data.
