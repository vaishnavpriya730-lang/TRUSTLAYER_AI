import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="TRUSTLAYER AI",
    page_icon="🛡️",
    layout="wide"
)

st.title("🛡️ TRUSTLAYER AI")
st.subheader("AI Trust, Safety & Intelligence Platform")

st.markdown(
    "Monitor AI reliability, privacy, bias and security."
)

st.divider()

col1, col2, col3, col4 = st.columns(4)

col1.metric("AI Systems", "0")
col2.metric("Risk Alerts", "0")
col3.metric("Privacy Issues", "0")
col4.metric("Security Issues", "0")

st.divider()

st.header("AI Risk Monitoring")

risk_data = pd.DataFrame({
    "Risk Category": [
        "Reliability",
        "Privacy",
        "Bias",
        "Security"
    ],
    "Status": [
        "Not Tested",
        "Not Tested",
        "Not Tested",
        "Not Tested"
    ]
})

st.dataframe(risk_data, use_container_width=True)

st.info("TRUSTLAYER AI monitoring system is ready for development.")

st.success("Dashboard successfully initialized!")