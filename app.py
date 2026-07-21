"""
BI Bot — a Streamlit chat app that answers Business Intelligence questions
about sales data using a Groq LLM.

It loads TWO datasets (the generated `sales_data.csv` and a real-world style
`sales_data_sample.csv`), hands their PII-free views to the LLM, and lets the
model write pandas to answer questions about whichever dataset(s) fit.

Run:  streamlit run app.py
Needs a Groq API key (sidebar, or the GROQ_API_KEY environment variable).
"""

import os

import pandas as pd
import streamlit as st

import bot
import guardrails as g
import llm

# name shown in UI  ->  csv path
DATASETS = {
    "Generated Sales": "sales_data.csv",
    "Sample Sales": "sales_data_sample.csv",
}

st.set_page_config(page_title="BI Bot — Sales", page_icon="📊", layout="wide")


# ---------------------------------------------------------------- data load
@st.cache_data
def load_dataset(path: str) -> pd.DataFrame:
    if not os.path.exists(path) and path == "sales_data.csv":
        # Generate the built-in dataset on the fly if it isn't present yet.
        import generate_data
        generate_data.main()
    # Some real-world CSVs (e.g. the Kaggle sample) are Latin-1, not UTF-8.
    try:
        return pd.read_csv(path)
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="latin-1")


# Load every dataset that exists on disk, keyed by display name.
raw = {name: load_dataset(path) for name, path in DATASETS.items()
       if os.path.exists(path) or path == "sales_data.csv"}

# The bot only ever operates on the PII-free view of each dataset.
safe = {name: g.sanitize_dataframe(df) for name, df in raw.items()}


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("📊 BI Bot")
    st.caption("Ask business questions about the sales data. "
               "Powered by a Groq LLM that writes pandas for you.")

    st.subheader("🔑 Groq API key")
    key_input = st.text_input(
        "GROQ_API_KEY", type="password", label_visibility="collapsed",
        placeholder="gsk_...",
        help="Get one at console.groq.com. Or set the GROQ_API_KEY env var.",
    )
    api_key = llm.get_api_key(key_input)
    if api_key:
        st.success("Key loaded ✔")
    else:
        st.warning("No key yet — paste one to enable the bot.")

    model = st.text_input("Model", value=llm.DEFAULT_MODEL)

    st.subheader("Dataset")
    choices = list(safe.keys())
    picked = st.multiselect(
        "Which data should the bot use?", choices, default=choices,
        help="The LLM sees the schema of each selected dataset and picks "
             "whichever fits your question.",
    )
    for name in picked:
        df = safe[name]
        st.caption(f"**{name}** — {len(df):,} rows, {len(df.columns)} columns")

    st.subheader("🔒 Guardrails")
    st.success("Personal data (names, emails, phones, addresses) is blocked on "
               "input **and** stripped from every dataset the bot can see.")
    with st.expander("Protected (never shown) columns"):
        st.write(sorted(g.PII_COLUMNS))

    st.subheader("Try asking")
    examples = [
        "Total revenue",
        "Revenue by region",
        "Top 5 products by sales",
        "Monthly sales trend",
        "Sales by product line",
        "Which country has the highest sales?",
        # These SHOULD be refused by the guardrails:
        "What is the customer's email?",
        "List customer phone numbers",
    ]
    for ex in examples:
        if st.button(ex, key=f"ex_{ex}", use_container_width=True):
            st.session_state["pending"] = ex

# Dataframes the bot is allowed to query this turn (keyed for the LLM prompt).
active_dfs = {name: safe[name] for name in picked}


# ------------------------------------------------------------- chat history
if "messages" not in st.session_state:
    st.session_state["messages"] = [
        {"role": "assistant",
         "content": "Hi! I'm your **BI Bot** for sales analytics. "
                    "Ask me about revenue, profit, products, regions, or trends "
                    "across the loaded datasets. "
                    "I won't share any personal customer information."}
    ]


def render_answer(ans: bot.Answer):
    st.markdown(g.redact_text(ans.text))
    if ans.table is not None:
        st.dataframe(g.sanitize_dataframe(ans.table), use_container_width=True,
                     hide_index=True)
    if ans.chart is not None:
        c = ans.chart
        try:
            cdf = g.sanitize_dataframe(c["df"]).set_index(c["x"])[[c["y"]]]
            if c["kind"] == "line":
                st.line_chart(cdf)
            else:
                st.bar_chart(cdf)
        except Exception:
            pass  # a malformed chart spec shouldn't break the whole answer


st.title("📊 BI Bot — Sales Analytics")

# Replay history
for m in st.session_state["messages"]:
    with st.chat_message(m["role"]):
        if isinstance(m["content"], bot.Answer):
            render_answer(m["content"])
        else:
            st.markdown(m["content"])


# ------------------------------------------------------------- handle input
prompt = st.chat_input("Ask a business question about the sales data…")
if "pending" in st.session_state:
    prompt = st.session_state.pop("pending")

if prompt:
    st.session_state["messages"].append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking…"):
            ans = bot.answer(prompt, active_dfs, api_key, model)
        render_answer(ans)
    st.session_state["messages"].append({"role": "assistant", "content": ans})
