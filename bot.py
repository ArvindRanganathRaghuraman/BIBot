"""
The BI Bot's brain.

This used to be a rule-based keyword matcher. It is now an LLM-powered engine:
a Groq model reads the schema(s) of the loaded sales dataset(s) and writes the
pandas needed to answer the question (see `llm.py`). That lets one bot answer
questions across BOTH datasets even though their schemas differ.

Every answer is an `Answer` object holding:
  - text   : a short natural-language reply (Markdown)
  - table  : an optional dataframe to show
  - chart  : an optional {"kind","df","x","y","title"} dict the UI can plot

The input guardrail is applied BEFORE we ever call the LLM; outputs are
re-sanitized in the UI layer.
"""

from dataclasses import dataclass
from typing import Optional

import pandas as pd

import guardrails as g
import llm


@dataclass
class Answer:
    text: str
    table: Optional[pd.DataFrame] = None
    chart: Optional[dict] = None  # {"kind","df","x","y","title"}


def answer(question: str, dfs: dict[str, pd.DataFrame],
           api_key: str, model: str = llm.DEFAULT_MODEL) -> Answer:
    """Answer a business question over one or more (PII-free) dataframes."""
    # -- INPUT GUARDRAIL (first thing, always) --
    if g.violates_input_policy(question):
        return Answer(text=g.REFUSAL_MESSAGE)

    if not question or not question.strip():
        return Answer(text="Ask me something about the sales data 🙂")

    if not api_key:
        return Answer(text="⚠️ No Groq API key set. Paste your key in the "
                           "sidebar (or set the `GROQ_API_KEY` environment "
                           "variable) to enable the bot.")

    if not dfs:
        return Answer(text="No dataset is selected. Pick one in the sidebar.")

    try:
        text, table, chart = llm.answer_with_llm(question, dfs, api_key, model)
    except Exception as e:  # noqa: BLE001 — surface API/auth errors to the user
        return Answer(text=f"⚠️ The LLM call failed: `{e}`. "
                           f"Check your Groq API key / model name and retry.")

    return Answer(text=text, table=table, chart=chart)
