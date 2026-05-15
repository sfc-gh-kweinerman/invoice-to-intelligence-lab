import streamlit as st
import json
import pandas as pd

st.set_page_config(page_title="Legal Spend Intelligence", layout="wide")

st.markdown("""
<style>
    [data-testid="stAppViewContainer"] {
        background: linear-gradient(135deg, #0f1724 0%, #1a2332 50%, #0d1a2d 100%);
    }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stSidebar"] { background: #111b27; }
    h1 {
        background: linear-gradient(90deg, #29b5e8, #7dd3fc);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 700;
    }
    h2, h3, h5 { color: #e2e8f0 !important; }
    [data-testid="stMetricValue"] { color: #29b5e8 !important; font-weight: 600; }
    [data-testid="stMetricLabel"] { color: #94a3b8 !important; }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; background: rgba(255,255,255,0.03); border-radius: 12px; padding: 6px; }
    .stTabs [data-baseweb="tab"] { border-radius: 8px; color: #94a3b8; padding: 10px 20px; font-weight: 500; }
    .stTabs [aria-selected="true"] { background: rgba(41,181,232,0.15) !important; color: #29b5e8 !important; }
    div[data-testid="stDataFrame"] { border: 1px solid rgba(255,255,255,0.06); border-radius: 10px; overflow: hidden; }
    .stButton > button { background: linear-gradient(135deg, #29b5e8, #2196f3); color: white; border: none; border-radius: 8px; }
    div.stMarkdown p, div.stMarkdown li { color: #cbd5e1; }
    .info-card { background: rgba(41,181,232,0.08); border: 1px solid rgba(41,181,232,0.2); border-radius: 12px; padding: 1.2rem; margin-bottom: 1rem; }
</style>
""", unsafe_allow_html=True)

try:
    from snowflake.snowpark.context import get_active_session
    session = get_active_session()
    IS_SIS = True
except Exception:
    from snowflake.snowpark import Session
    import os
    session = Session.builder.config("connection_name", os.getenv("SNOWFLAKE_CONNECTION_NAME", "default")).create()
    IS_SIS = False

AGENT_ENDPOINT = "/api/v2/databases/LEGAL_SPEND_DB/schemas/PUBLIC/agents/LEGAL_SPEND_AGENT:run"
API_TIMEOUT_MS = 120000


def parse_agent_response(raw):
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except (json.JSONDecodeError, TypeError):
        data = raw

    full_text = ""
    sql_statements = []

    if isinstance(data, dict):
        for item in data.get("content", []):
            if item.get("type") == "text":
                full_text += item.get("text", "")
            elif item.get("type") == "tool_result":
                tr = item.get("tool_result", {})
                for c in tr.get("content", []):
                    if c.get("type") == "json":
                        sql = c.get("json", {}).get("sql", "")
                        if sql:
                            sql_statements.append(sql)
        if not full_text:
            messages = data.get("messages", [])
            if messages:
                last = messages[-1]
                for part in last.get("content", []):
                    if isinstance(part, dict) and part.get("type") == "text":
                        full_text += part.get("text", "")

    if not full_text and isinstance(raw, str) and "event:" in raw:
        for block in raw.split("\n\n"):
            lines = block.strip().split("\n")
            event_type = ""
            data_str = ""
            for line in lines:
                if line.startswith("event:"):
                    event_type = line[len("event:"):].strip()
                elif line.startswith("data:"):
                    data_str = line[len("data:"):].strip()
            if not data_str or data_str == "[DONE]":
                continue
            try:
                evt = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            if event_type in ("response.text.delta", "response.text"):
                full_text += evt.get("text", "")
            elif event_type == "response":
                for ci in evt.get("content", []):
                    if ci.get("type") == "text":
                        full_text += ci.get("text", "")

    if not full_text:
        full_text = f"[Debug] No text extracted. Raw preview: {str(raw)[:1000]}"

    return {"text": full_text, "sql": sql_statements}


def run_agent_sis(prompt, conversation_history):
    import _snowflake
    history = []
    for msg in conversation_history:
        role_content = [{"type": "text", "text": msg["content"]}]
        history.append({"role": msg["role"], "content": role_content})
    history.append({"role": "user", "content": [{"type": "text", "text": prompt}]})

    resp = _snowflake.send_snow_api_request(
        "POST", AGENT_ENDPOINT, {}, {},
        {"stream": False, "messages": history}, None, API_TIMEOUT_MS,
    )
    if resp.get("status", 0) != 200:
        return f"Agent error (HTTP {resp.get('status')}): {str(resp.get('content', ''))[:500]}"
    return parse_agent_response(resp.get("content", ""))


def run_agent_local(prompt, conversation_history):
    import requests
    account_url = session.sql("SELECT CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME()").collect()[0][0]
    host = f"{account_url}.snowflakecomputing.com"
    token = session.connection.rest.token

    history = []
    for msg in conversation_history:
        history.append({"role": msg["role"], "content": [{"type": "text", "text": msg["content"]}]})
    history.append({"role": "user", "content": [{"type": "text", "text": prompt}]})

    resp = requests.post(
        f"https://{host}{AGENT_ENDPOINT}",
        headers={"Authorization": f'Snowflake Token="{token}"', "Content-Type": "application/json", "Accept": "application/json"},
        json={"stream": False, "messages": history},
    )
    if resp.status_code >= 400:
        return f"Error {resp.status_code}: {resp.text[:500]}"
    return parse_agent_response(resp.text)


@st.cache_data(ttl=30)
def get_invoices():
    return session.sql("SELECT * FROM LEGAL_SPEND_DB.PUBLIC.INVOICES ORDER BY ISSUE_DATE DESC").to_pandas()

@st.cache_data(ttl=30)
def get_time_entries():
    return session.sql("SELECT * FROM LEGAL_SPEND_DB.PUBLIC.TIME_ENTRIES ORDER BY INVOICE_NUMBER, LINE_NUMBER").to_pandas()

@st.cache_data(ttl=30)
def get_expense_items():
    return session.sql("SELECT * FROM LEGAL_SPEND_DB.PUBLIC.EXPENSE_ITEMS ORDER BY INVOICE_NUMBER, LINE_NUMBER").to_pandas()


st.title("Legal Spend Intelligence")
st.caption("Summit Ridge Financial -- Outside Counsel Invoice Analytics, powered by Snowflake AI")

tab_data, tab_agent = st.tabs(["Legal Spend Dashboard", "Agent Chat"])

with tab_data:
    invoices = get_invoices()
    time_entries = get_time_entries()
    expense_items = get_expense_items()

    if invoices.empty:
        st.info("No invoice data yet. Run Sections 1 and 2 of the lab first.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Invoices", len(invoices))
        c2.metric("Total Legal Spend", f"${invoices['TOTAL_DUE'].sum():,.0f}")
        c3.metric("Unique Firms", invoices["FIRM_NAME"].nunique())
        c4.metric("Active Matters", invoices["MATTER_NUMBER"].nunique())

        c5, c6, c7, c8 = st.columns(4)
        c5.metric("Avg Invoice", f"${invoices['TOTAL_DUE'].mean():,.0f}")
        c6.metric("Largest Invoice", f"${invoices['TOTAL_DUE'].max():,.0f}")
        c7.metric("Total Time Entries", len(time_entries))
        c8.metric("Total Expenses", len(expense_items))

        st.markdown("---")

        left, right = st.columns(2)
        with left:
            st.markdown("##### Spend by Practice Area")
            practice_spend = invoices.groupby("PRACTICE_AREA")["TOTAL_DUE"].sum().reset_index()
            practice_spend.columns = ["Practice Area", "Total Spend"]
            practice_spend = practice_spend.sort_values("Total Spend", ascending=False)
            st.bar_chart(practice_spend, x="Practice Area", y="Total Spend")

        with right:
            st.markdown("##### Spend by Firm")
            firm_spend = invoices.groupby("FIRM_NAME")["TOTAL_DUE"].sum().reset_index()
            firm_spend.columns = ["Firm", "Total Spend"]
            firm_spend = firm_spend.sort_values("Total Spend", ascending=False)
            st.bar_chart(firm_spend, x="Firm", y="Total Spend")

        left2, right2 = st.columns(2)
        with left2:
            st.markdown("##### Invoices by Billing Period")
            period_spend = invoices.groupby("BILLING_PERIOD").agg(
                Invoices=("INVOICE_NUMBER", "count"),
                Spend=("TOTAL_DUE", "sum")
            ).reset_index()
            st.bar_chart(period_spend, x="BILLING_PERIOD", y="Spend")

        with right2:
            st.markdown("##### Top Matters by Cost")
            matter_spend = invoices.groupby(["MATTER_NUMBER", "MATTER_DESCRIPTION"])["TOTAL_DUE"].sum().reset_index()
            matter_spend.columns = ["Matter", "Description", "Total"]
            matter_spend = matter_spend.sort_values("Total", ascending=False).head(10)
            st.dataframe(matter_spend, use_container_width=True)

        st.markdown("---")

        left3, right3 = st.columns(2)
        with left3:
            st.markdown("##### Top Billing Attorneys")
            if not time_entries.empty:
                atty_summary = time_entries.groupby(["ATTORNEY_NAME", "TITLE"]).agg(
                    Hours=("HOURS", "sum"),
                    Billed=("AMOUNT", "sum")
                ).reset_index().sort_values("Billed", ascending=False).head(10)
                atty_summary["Billed"] = atty_summary["Billed"].apply(lambda x: f"${x:,.0f}")
                atty_summary["Hours"] = atty_summary["Hours"].apply(lambda x: f"{x:.1f}")
                st.dataframe(atty_summary, use_container_width=True)

        with right3:
            st.markdown("##### Top Expense Categories")
            if not expense_items.empty:
                exp_summary = expense_items.groupby("DESCRIPTION").agg(
                    Count=("AMOUNT", "count"),
                    Total=("AMOUNT", "sum")
                ).reset_index().sort_values("Total", ascending=False).head(10)
                exp_summary["Total"] = exp_summary["Total"].apply(lambda x: f"${x:,.0f}")
                st.dataframe(exp_summary, use_container_width=True)

        st.markdown("---")
        st.markdown("##### All Invoices")
        display_cols = ["INVOICE_NUMBER", "FIRM_NAME", "PRACTICE_AREA", "MATTER_NUMBER", "BILLING_PERIOD", "ISSUE_DATE", "SERVICES_TOTAL", "EXPENSES_TOTAL", "TOTAL_DUE"]
        st.dataframe(invoices[display_cols], use_container_width=True)

        st.markdown("##### Invoice Detail")
        selected_inv = st.selectbox("Select an invoice", invoices["INVOICE_NUMBER"].tolist())
        if selected_inv:
            inv_time = time_entries[time_entries["INVOICE_NUMBER"] == selected_inv]
            inv_exp = expense_items[expense_items["INVOICE_NUMBER"] == selected_inv]
            t_left, t_right = st.columns(2)
            with t_left:
                st.markdown("**Time Entries**")
                if not inv_time.empty:
                    st.dataframe(inv_time[["ATTORNEY_NAME", "TITLE", "WORK_DESCRIPTION", "HOURS", "HOURLY_RATE", "AMOUNT"]], use_container_width=True)
                else:
                    st.info("No time entries.")
            with t_right:
                st.markdown("**Expenses**")
                if not inv_exp.empty:
                    st.dataframe(inv_exp[["DESCRIPTION", "AMOUNT"]], use_container_width=True)
                else:
                    st.info("No expenses.")

with tab_agent:
    if "agent_messages" not in st.session_state:
        st.session_state.agent_messages = []

    header_left, header_right = st.columns([4, 1])
    with header_left:
        st.subheader("Legal Spend Agent")
    with header_right:
        if st.session_state.agent_messages:
            if st.button("Clear chat", key="clear_agent"):
                st.session_state.agent_messages = []
                st.rerun()

    st.markdown('<div class="info-card">Ask natural language questions about your legal spend. The agent uses Cortex Analyst for structured queries and Cortex Search for invoice content lookups.</div>', unsafe_allow_html=True)

    if not st.session_state.agent_messages:
        st.markdown("##### Try asking:")
        suggested = [
            "What is our total legal spend?",
            "Which firm has the highest average hourly rate?",
            "Find invoices mentioning the SEC examination",
            "Break down spend by practice area",
        ]
        cols = st.columns(2)
        for i, q in enumerate(suggested):
            with cols[i % 2]:
                if st.button(q, key=f"sq_{i}", use_container_width=True):
                    st.session_state["suggested_prompt"] = q

    chat_container = st.container(height=500)
    with chat_container:
        for msg in st.session_state.agent_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg.get("sql_results"):
                    for item in msg["sql_results"]:
                        with st.expander("SQL Query"):
                            st.code(item["sql"], language="sql")
                        if item.get("data"):
                            st.dataframe(pd.DataFrame(item["data"]), use_container_width=True)

    prompt = st.chat_input("Ask about your legal spend...", key="agent_input")
    if "suggested_prompt" in st.session_state:
        prompt = st.session_state.pop("suggested_prompt")

    if prompt:
        st.session_state.agent_messages.append({"role": "user", "content": prompt})
        with chat_container:
            with st.chat_message("user"):
                st.markdown(prompt)
            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    if IS_SIS:
                        response = run_agent_sis(prompt, st.session_state.agent_messages[:-1])
                    else:
                        response = run_agent_local(prompt, st.session_state.agent_messages[:-1])

                    if isinstance(response, str):
                        st.error(response)
                        st.session_state.agent_messages.append({"role": "assistant", "content": response})
                    elif response:
                        st.markdown(response["text"])
                        sql_results = []
                        for sql_stmt in response.get("sql", []):
                            with st.expander("SQL Query"):
                                st.code(sql_stmt, language="sql")
                            try:
                                df = session.sql(sql_stmt).to_pandas()
                                st.dataframe(df, use_container_width=True)
                                sql_results.append({"sql": sql_stmt, "data": df.to_dict("records")})
                            except Exception:
                                sql_results.append({"sql": sql_stmt, "data": []})
                        st.session_state.agent_messages.append({
                            "role": "assistant",
                            "content": response["text"],
                            "sql_results": sql_results,
                        })
