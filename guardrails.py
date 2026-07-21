"""
Guardrails for the BI Bot.

Goal: the bot answers AGGREGATE business-intelligence questions about sales,
but must NEVER reveal personally identifiable information (PII) about
individual customers or reps.

Two layers of defense (defense-in-depth):

  1. INPUT guardrail  -> block questions that are asking for PII
                         (e.g. "what is john's email", "list phone numbers").
  2. OUTPUT guardrail -> PII columns can never be selected/returned, and any
                         leaked email / phone in text is redacted.

Both layers are pure Python (no external service / no LLM), so the whole app
runs client-side inside Streamlit with no backend.
"""

import re

# Columns that are personal and must never be exposed at the row level.
# Matched case-insensitively so both dataset schemas are covered:
#   - generated file: customer_name, customer_email, customer_phone, sales_rep
#   - sample file:    CUSTOMERNAME, PHONE, ADDRESSLINE1/2, CONTACT*, POSTALCODE
PII_COLUMNS = {
    # generated sales_data.csv
    "customer_name", "customer_email", "customer_phone", "sales_rep",
    # sample sales_data_sample.csv
    "customername", "phone", "addressline1", "addressline2",
    "contactfirstname", "contactlastname", "postalcode",
}

# Words that signal the user is fishing for personal / individual-level info.
PII_KEYWORDS = [
    "email", "e-mail", "phone", "mobile", "contact", "address",
    "customer name", "customer names", "name of the customer", "who bought",
    "who purchased", "personal", "individual customer", "credit card number",
    "card number", "ssn", "social security", "full name", "list customers",
    "list of customers", "customer list", "customer details", "phone number",
    "telephone", "sales rep name", "rep name", "reps name",
]

# Regexes to catch PII that might slip into any text output.
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"\+?\d[\d\-\s().]{7,}\d")

REFUSAL_MESSAGE = (
    "🔒 I can't share personal or individual-level information "
    "(names, emails, phone numbers, or contact details of customers or reps). "
    "I can only answer aggregate business questions — for example: "
    "*'total revenue'*, *'top 5 products by revenue'*, or "
    "*'monthly sales trend'*."
)


def violates_input_policy(question: str) -> bool:
    """Return True if the question is asking for personal / PII data."""
    q = question.lower()
    return any(kw in q for kw in PII_KEYWORDS)


def safe_columns(columns):
    """Filter out any PII columns from a list of column names.

    Matching is case-insensitive so both dataset schemas are covered
    (e.g. `customer_name` and `CUSTOMERNAME`).
    """
    return [c for c in columns if str(c).lower() not in PII_COLUMNS]


def redact_text(text: str) -> str:
    """Scrub any stray email/phone that appears in free text output."""
    text = EMAIL_RE.sub("[redacted-email]", text)
    text = PHONE_RE.sub("[redacted-phone]", text)
    return text


def sanitize_dataframe(df):
    """Drop PII columns from a dataframe before it is ever displayed."""
    keep = safe_columns(list(df.columns))
    return df[keep]
