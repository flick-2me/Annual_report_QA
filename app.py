"""Streamlit UI: Compare (R1 chart) and Ask (R2 grounded Q&A).

Run:  streamlit run app.py
"""
import pandas as pd
import plotly.graph_objects as go
import pymupdf
import streamlit as st

from src.config import CHUNKS_PATH, NOT_FOUND, RAW_DIR, REPORT_BY_COMPANY, REPORTS
from src.metrics import load_metrics

st.set_page_config(page_title="IT Annual Report Comparator", layout="wide")

# Categorical slots 1 and 2 of the validated reference palette.
FY_COLORS = {"FY2024-25": "#257de0", "FY2025-26": "#f47230"}

SAMPLE_QUESTIONS = [
    "What was HCLTech's consolidated revenue from operations?",
    "What was Tech Mahindra's voluntary attrition rate for IT employees?",
    "How many patents did HCLTech file in FY26?",
    "Compare the voluntary attrition of Wipro, Tech Mahindra and HCLTech",
    "What was Wipro's revenue in Antarctica?",
    "Should I buy HCLTech shares?",
]


@st.cache_data(show_spinner=False)
def page_image(company: str, page: int) -> bytes:
    doc = pymupdf.open(RAW_DIR / REPORT_BY_COMPANY[company]["file"])
    return doc[page - 1].get_pixmap(dpi=90).tobytes("png")


def ensure_index() -> bool:
    if CHUNKS_PATH.exists():
        return True
    st.warning("The search index has not been built yet.")
    if st.button("Build index from the PDFs (about 10 seconds)"):
        from src import ingest
        with st.spinner("Reading the three reports..."):
            ingest.main()
        st.rerun()
    return False


# ------------------------------------------------------------------ header
st.title("Annual Report Comparator: Wipro, Tech Mahindra, HCLTech")
st.caption(
    "Every figure and answer comes from the companies' FY2025-26 integrated annual reports "
    "and cites the PDF page. No news, broker notes or outside data. Not investment advice."
)

with st.sidebar:
    st.subheader("Sources")
    for r in REPORTS:
        st.markdown(f"**{r['company']}**: {r['report']} ({r['fy']})")
    st.divider()
    from src.qa import llm_available, model_name
    if llm_available():
        st.success(f"Answer mode: Groq ({model_name()}) with citation checks")
    else:
        st.info("Answer mode: quoted passages (no API key set). "
                "Add GROQ_API_KEY to .env for written answers.")
    st.caption("Page numbers are PDF page numbers, as shown by a PDF viewer.")

compare_tab, ask_tab = st.tabs(["Compare", "Ask"])

# ------------------------------------------------------------- R1: chart
with compare_tab:
    data = load_metrics()
    df = pd.DataFrame(data["entries"])
    st.subheader(f"{data['metric']}, {data['display_unit']}")
    st.caption(f"Basis: {data['basis']}. {data['conversion_note']}")

    companies = [r["company"] for r in REPORTS]
    fig = go.Figure()
    for fy in ["FY2024-25", "FY2025-26"]:
        rows = df[df["fy"] == fy].set_index("company").reindex(companies)
        fig.add_bar(
            name=fy,
            x=companies,
            y=rows["value_crore"],
            marker_color=FY_COLORS[fy],
            marker_cornerradius=4,
            text=[f"{v:,.0f}" for v in rows["value_crore"]],
            textposition="outside",
            customdata=list(zip(rows["value"], rows["unit"], rows["page"])),
            hovertemplate=(
                "<b>%{x}</b> " + fy + "<br>₹%{y:,.1f} crore"
                "<br>As reported: %{customdata[0]:,} %{customdata[1]}"
                "<br>PDF page %{customdata[2]}<extra></extra>"
            ),
        )
    fig.update_layout(
        barmode="group", bargap=0.35, bargroupgap=0.06, height=440,
        yaxis_title="₹ crore (consolidated)", legend_title_text="Fiscal year",
        legend=dict(orientation="h", y=1.08, x=0),
        margin=dict(t=40, l=10, r=10, b=10),
    )
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.15)", tickformat=",")
    st.plotly_chart(fig, width="stretch", theme="streamlit")

    st.markdown("**Where each value comes from**")
    table = df.assign(
        **{
            "As reported": df.apply(lambda r: f"{r['value']:,} {r['unit']}", axis=1),
            "₹ crore": df["value_crore"].map(lambda v: f"{v:,.1f}"),
        }
    )[["company", "fy", "As reported", "₹ crore", "basis", "page", "printed_page", "quote"]]
    table.columns = ["Company", "Fiscal year", "As reported", "₹ crore", "Basis",
                     "PDF page", "Printed page", "Text on the page"]
    st.dataframe(table, hide_index=True, width="stretch")

    with st.expander("View the source pages"):
        cols = st.columns(3)
        for col, company in zip(cols, companies):
            page = int(df[df["company"] == company]["page"].iloc[0])
            col.image(page_image(company, page), caption=f"{company}, PDF page {page}")

# ---------------------------------------------------------------- R2: Q&A
with ask_tab:
    if ensure_index():
        from src.qa import answer

        st.markdown("Ask about anything in the three reports. "
                    f'If the reports do not answer it, the reply is "{NOT_FOUND}".')
        if "question" not in st.session_state:
            st.session_state.question = ""
        cols = st.columns(3)
        for i, q in enumerate(SAMPLE_QUESTIONS):
            if cols[i % 3].button(q, key=f"sample{i}", width="stretch"):
                st.session_state.question = q
        question = st.text_input("Your question", key="question")

        if question:
            with st.spinner("Searching the reports..."):
                result = answer(question)
            if result["status"] == "answered":
                st.markdown(result["answer"])
                st.markdown("**Sources**")
                for c in result["citations"]:
                    label = f"{c['company']}, {c['report']}, PDF page {c['page']}"
                    with st.expander(label):
                        st.caption(f"Section: {c['section'].replace('_', ' ')}")
                        st.text(c["snippet"])
                        if st.checkbox("Show the page", key=f"img-{c['chunk_id']}"):
                            st.image(page_image(c["company"], c["page"]))
            else:
                st.error(NOT_FOUND)
                if result.get("reason"):
                    st.caption(f"Why: {result['reason']}")
            if result.get("reason") and result["status"] == "answered":
                st.caption(result["reason"])
