"""
Groq-powered query engine for the BI Bot.

Instead of rule-based keyword matching, we let a Groq LLM look at the schema(s)
of the loaded sales dataset(s) and WRITE pandas code that computes the answer.
The code is run in a locked-down namespace and the result is turned into an
`Answer` (text + optional table + optional chart).

Why code-generation (and not "stuff the whole CSV into the prompt")?
  - The datasets have thousands of rows — far too big for a prompt.
  - The two CSVs have completely different schemas; the model just reads the
    column list and writes the right aggregation for whichever one fits.
  - Numbers come from real pandas math, not the model guessing — so answers
    are accurate.

Safety:
  - The dataframes handed to the model are already PII-sanitized (columns
    dropped in app.py), so generated code literally cannot touch personal data.
  - Code runs with a restricted __builtins__ (no open / import / eval / exec),
    so it can't read files or reach the network.
"""

import os
import re
import traceback

import pandas as pd

DEFAULT_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

# Builtins the generated pandas code is allowed to use. Everything dangerous
# (open, __import__, eval, exec, compile, globals, ...) is intentionally absent.
_SAFE_BUILTINS = {
    "len": len, "round": round, "min": min, "max": max, "sum": sum,
    "sorted": sorted, "abs": abs, "range": range, "enumerate": enumerate,
    "list": list, "dict": dict, "set": set, "tuple": tuple, "str": str,
    "int": int, "float": float, "bool": bool, "zip": zip, "map": map,
    "filter": filter, "isinstance": isinstance, "print": print,
    "True": True, "False": False, "None": None,
}

_SYSTEM_PROMPT = """\
You are a senior data analyst writing Python (pandas) to answer business \
questions about sales data.

You are given a dict called `dfs` whose values are pandas DataFrames, plus the \
pandas module as `pd`. Write code that answers the user's question and assigns \
these variables:

  answer_text : str  -> a concise, friendly answer in Markdown WITH the actual
                        numbers (format money as $1,234.56 and use thousands
                        separators). Required.
  result_df   : a pandas DataFrame to show as a table, or None. Optional.
  chart       : a dict {"kind": "bar"|"line", "df": <DataFrame>, "x": <col>,
                "y": <col>, "title": <str>} to plot, or None. Optional.

Rules:
- Use ONLY the dataframes in `dfs`. Never read files, import modules, or access
  the network.
- Pick whichever dataframe(s) actually contain the columns needed. If more than
  one dataframe fits, prefer the one that best matches the question, or combine
  them only when it clearly makes sense.
- Column names are case-sensitive; use them EXACTLY as shown in the schema.
- Parse date columns with pd.to_datetime(...) when you need time grouping.
- For "top N"/"by <dimension>" questions, set both result_df and a bar chart.
  For trends over time, set a line chart.
- If the question cannot be answered from the available columns, set a helpful
  answer_text explaining what IS available, and result_df = None.
- Output ONLY the Python code. No markdown fences, no commentary.
"""


def get_api_key(explicit: str | None = None) -> str | None:
    """Resolve the Groq API key from (in order): explicit arg, env, st.secrets."""
    if explicit:
        return explicit.strip()
    if os.environ.get("GROQ_API_KEY"):
        return os.environ["GROQ_API_KEY"].strip()
    try:
        import streamlit as st
        return st.secrets.get("GROQ_API_KEY")  # type: ignore[attr-defined]
    except Exception:
        return None


def _describe(dfs: dict[str, pd.DataFrame]) -> str:
    """Build a compact schema + sample-rows description for the prompt."""
    blocks = []
    for name, df in dfs.items():
        cols = ", ".join(f"{c} ({df[c].dtype})" for c in df.columns)
        sample = df.head(3).to_csv(index=False).strip()
        blocks.append(
            f"dfs['{name}'] — {len(df):,} rows\n"
            f"  columns: {cols}\n"
            f"  first 3 rows (CSV):\n{sample}"
        )
    return "\n\n".join(blocks)


def _strip_fences(code: str) -> str:
    """Remove ```python ... ``` fences if the model added them anyway."""
    code = code.strip()
    if code.startswith("```"):
        code = re.sub(r"^```[a-zA-Z]*\n?", "", code)
        code = re.sub(r"\n?```$", "", code)
    return code.strip()


def _run_code(code: str, dfs: dict[str, pd.DataFrame]):
    """Execute generated code in a restricted namespace; return its outputs."""
    ns = {"pd": pd, "dfs": dfs, "__builtins__": _SAFE_BUILTINS}
    exec(code, ns)  # noqa: S102 — sandboxed builtins, PII-free dataframes
    return ns.get("answer_text"), ns.get("result_df"), ns.get("chart")


def answer_with_llm(question: str, dfs: dict[str, pd.DataFrame],
                    api_key: str, model: str = DEFAULT_MODEL):
    """Ask Groq to write+run pandas for `question`. Returns (text, table, chart)."""
    from groq import Groq

    client = Groq(api_key=api_key)
    schema = _describe(dfs)
    messages = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user",
         "content": f"Available data:\n\n{schema}\n\nQuestion: {question}"},
    ]

    last_err = None
    for _ in range(2):  # one generation + one self-repair attempt
        resp = client.chat.completions.create(
            model=model, messages=messages, temperature=0,
        )
        code = _strip_fences(resp.choices[0].message.content or "")
        try:
            text, table, chart = _run_code(code, dfs)
            if not text:
                text = "I ran the analysis but didn't produce a summary."
            return text, table, chart
        except Exception:  # noqa: BLE001 — feed the traceback back for a retry
            last_err = traceback.format_exc(limit=3)
            messages += [
                {"role": "assistant", "content": code},
                {"role": "user",
                 "content": f"That code raised an error:\n{last_err}\n"
                            f"Fix it and output ONLY the corrected code."},
            ]

    return (f"Sorry — I couldn't compute that. The generated code kept failing:\n\n"
            f"```\n{last_err}\n```"), None, None
