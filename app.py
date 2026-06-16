import base64
import os
import re
import streamlit as st
import plotly.graph_objects as go
from cms_api import fetch_provider, fetch_claims_qm, fetch_state_averages

st.set_page_config(page_title="Medelite Facility Assessment", layout="wide")

LOGO_PATH = os.path.join(os.path.dirname(__file__), "assets", "logo.png")

# ── Header (rendered exactly once per page load) ──────────────────────────────

def render_header(state_code=""):
    if os.path.exists(LOGO_PATH):
        with open(LOGO_PATH, "rb") as _f:
            _b64 = base64.b64encode(_f.read()).decode()
        st.markdown(
            f'<div style="text-align:center;margin-bottom:0.4rem;">'
            f'<img src="data:image/png;base64,{_b64}" width="300">'
            f'</div>',
            unsafe_allow_html=True,
        )
    st.markdown(
        f"""
        <div style="text-align:center;margin:0.6rem 0 0.8rem;">
          <div style="font-size:1.2rem;font-weight:700;letter-spacing:2px;">
            FACILITY ASSESSMENT SNAPSHOT
          </div>
          <div style="font-size:1.1rem;font-weight:700;">{state_code}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ── Session state defaults ────────────────────────────────────────────────────

if "report_ready" not in st.session_state:
    st.session_state.report_ready = False


# ── Sidebar ───────────────────────────────────────────────────────────────────

# Widget keys allow the clear button to reset all fields
_WIDGET_KEYS = ["w_ccn", "w_custom", "w_emr", "w_census",
                "w_patient", "w_prev_cov", "w_prev_perf", "w_med_cov"]

with st.sidebar:
    st.header("Report Inputs")
    ccn             = st.text_input("CCN (CMS Certification Number)",
                                    placeholder="e.g. 686123", key="w_ccn").strip()
    custom_name     = st.text_input("Custom Facility Name (optional — overrides API name)",
                                    key="w_custom").strip()
    emr             = st.text_input("EMR", key="w_emr")
    current_census  = st.number_input("Current Census", min_value=0, step=1,
                                      value=0, key="w_census")
    type_of_patient = st.text_input("Type of Patient", key="w_patient")
    prev_coverage   = st.selectbox("Previous Coverage from Medelite",
                                   ["", "Yes", "No"], key="w_prev_cov")
    prev_performance = st.text_input("Previous Provider Performance from Medelite",
                                     key="w_prev_perf")
    medical_coverage = st.text_input("Medical Coverage", key="w_med_cov")

    col_gen, col_clr = st.columns(2)
    with col_gen:
        generate = st.button("Generate Report", type="primary", use_container_width=True)
    with col_clr:
        clear = st.button("Clear / New", use_container_width=True)


# ── BUG 3 — Clear button ──────────────────────────────────────────────────────

if clear:
    _SESSION_KEYS = ["report_ready", "provider", "claims", "averages",
                     "state_code", "ccn_used", "facility_name",
                     "emr_s", "census_s", "patient_s",
                     "prev_cov_s", "prev_perf_s", "med_cov_s"]
    for k in _WIDGET_KEYS + _SESSION_KEYS:
        st.session_state.pop(k, None)
    st.rerun()


# ── BUG 1 — Header rendered exactly once, using state from session ────────────

render_header(st.session_state.get("state_code", ""))


# ── BUG 2 — Fetch on generate and persist to session state ───────────────────

if generate:
    if not ccn:
        st.error("Please enter a CCN.")
        st.stop()

    if not ccn.isdigit() or len(ccn) != 6:
        st.error("Please enter a valid 6-digit CCN number.")
        st.stop()

    # ── Manual field validation (collect all errors, show together) ───────────
    _errors = []

    if custom_name and not re.match(r"^[a-zA-Z\s\-\',\.]*$", custom_name):
        _errors.append("Custom Facility Name must contain letters only. Numbers and special characters are not allowed.")

    if emr and not re.match(r"^[a-zA-Z0-9\s\-]*$", emr):
        _errors.append("EMR contains invalid characters. Only letters, numbers and hyphens allowed.")

    if not (0 <= int(current_census) <= 999):
        _errors.append("Current Census must be a number between 0 and 999.")

    if type_of_patient and not re.match(r"^[a-zA-Z0-9\s\&\-\,]*$", type_of_patient):
        _errors.append("Type of Patient contains invalid characters.")

    if prev_performance and not re.match(r"^[a-zA-Z0-9\s\/\.\,]*$", prev_performance):
        _errors.append("Previous Provider Performance contains invalid characters.")

    if medical_coverage and not re.match(r"^[a-zA-Z0-9\s\,\.\-]*$", medical_coverage):
        _errors.append("Medical Coverage contains invalid characters.")

    if _errors:
        st.error("\n\n".join(f"• {e}" for e in _errors))
        st.stop()

    try:
        provider = fetch_provider(ccn)
    except ValueError as e:
        st.error(str(e)); st.stop()
    except TimeoutError as e:
        st.error(str(e)); st.stop()
    except Exception as e:
        st.error(f"Unexpected error: {e}"); st.stop()

    try:
        claims = fetch_claims_qm(ccn)
    except TimeoutError as e:
        st.error(str(e)); st.stop()
    except Exception as e:
        st.error(f"Unexpected error fetching quality measures: {e}"); st.stop()

    sc = provider["state"] if provider["state"] != "N/A" else ""
    try:
        averages = fetch_state_averages(sc)
    except TimeoutError as e:
        st.error(str(e)); st.stop()
    except Exception as e:
        st.error(f"Unexpected error fetching state averages: {e}"); st.stop()

    fn = custom_name if custom_name else provider["provider_name"]

    # Persist everything so download buttons never re-fetch
    st.session_state.provider      = provider
    st.session_state.claims        = claims
    st.session_state.averages      = averages
    st.session_state.state_code    = sc
    st.session_state.ccn_used      = ccn
    st.session_state.facility_name = fn
    st.session_state.emr_s         = emr
    st.session_state.census_s      = current_census
    st.session_state.patient_s     = type_of_patient
    st.session_state.prev_cov_s    = prev_coverage
    st.session_state.prev_perf_s   = prev_performance
    st.session_state.med_cov_s     = medical_coverage
    st.session_state.report_ready  = True
    st.rerun()  # rerun so header picks up the new state_code


# ── Gate — nothing to show yet ────────────────────────────────────────────────

if not st.session_state.report_ready:
    st.info("Enter a CCN in the sidebar and click **Generate Report**.")
    st.stop()


# ── Load from session state (safe across all button clicks) ──────────────────

provider       = st.session_state.provider
claims         = st.session_state.claims
averages       = st.session_state.averages
state_code     = st.session_state.state_code
ccn_used       = st.session_state.ccn_used
facility_name  = st.session_state.facility_name
emr_s          = st.session_state.get("emr_s", "")
census_s       = st.session_state.get("census_s", 0)
patient_s      = st.session_state.get("patient_s", "")
prev_cov_s     = st.session_state.get("prev_cov_s", "")
prev_perf_s    = st.session_state.get("prev_perf_s", "")
med_cov_s      = st.session_state.get("med_cov_s", "")


# ── Build rows ────────────────────────────────────────────────────────────────

rows = [
    ("Name of Facility",                            facility_name),
    ("Location",                                    provider["location"]),
    ("EMR",                                         emr_s or "N/A"),
    ("Census Capacity",                             provider["census_capacity"]),
    ("Current Census",                              str(census_s) if census_s else "N/A"),
    ("Type of Patient",                             patient_s or "N/A"),
    ("Previous Coverage from Medelite",             prev_cov_s or "N/A"),
    ("Previous Provider Performance from Medelite", prev_perf_s or "N/A"),
    ("Medical Coverage",                            med_cov_s or "N/A"),
    ("Overall Star Rating",                         provider["overall_rating"]),
    ("Health Inspection",                           provider["health_inspection"]),
    ("Staffing",                                    provider["staffing"]),
    ("Quality of Resident Care",                    provider["qm_rating"]),
    ("Short Term Hospitalization",                  claims["str_hospitalization"]),
    ("STR National Avg. for Hospitalization",       averages["str_hosp_national"]),
    ("STR State National Avg. for Hospitalization", averages["str_hosp_state"]),
    ("STR ED Visit",                                claims["str_ed_visit"]),
    ("STR ED Visits National Avg.",                 averages["str_ed_national"]),
    ("STR ED Visits State Avg.",                    averages["str_ed_state"]),
    ("LT Hospitalization",                          claims["lt_hospitalization"]),
    ("LT National Avg. for Hospitalization",        averages["lt_hosp_national"]),
    ("LT State National Avg. for Hospitalization",  averages["lt_hosp_state"]),
    ("ED Visit",                                    claims["lt_ed_visit"]),
    ("LT ED Visits National Avg.",                  averages["lt_ed_national"]),
    ("LT ED Visits State Avg.",                     averages["lt_ed_state"]),
]


# ── Display table ─────────────────────────────────────────────────────────────

st.markdown("### Facility Assessment Report")

table_html = """
<table style="width:100%;border-collapse:collapse;font-size:0.9rem;">
  <colgroup><col style="width:45%"><col style="width:55%"></colgroup>
"""
for label, value in rows:
    table_html += (
        f'<tr>'
        f'<td style="border:1px solid #ccc;padding:6px 10px;font-weight:700">{label}</td>'
        f'<td style="border:1px solid #ccc;padding:6px 10px;font-style:italic">{value}</td>'
        f'</tr>'
    )
table_html += "</table>"
st.markdown(table_html, unsafe_allow_html=True)

medicare_url = f"https://www.medicare.gov/care-compare/details/nursing-home/{ccn_used}"
st.markdown(
    f'<p style="margin-top:1rem;font-size:0.85rem;">'
    f'<a href="{medicare_url}" target="_blank">View on Medicare Care Compare</a></p>',
    unsafe_allow_html=True,
)


# ── Performance Charts ────────────────────────────────────────────────────────

def _parse_num(val):
    """Strip % sign and convert to float; returns None for N/A."""
    if val == "N/A" or val is None:
        return None
    try:
        return float(str(val).replace("%", "").strip())
    except ValueError:
        return None

def _safe_max(values):
    nums = [v for v in values if v is not None]
    return max(nums) if nums else 1

st.markdown("---")
st.markdown("### Performance Metrics")

# ── Star Rating Gauges ────────────────────────────────────────────────────────
st.markdown("#### CMS Star Ratings")

rating_items = [
    ("Overall",                 provider["overall_rating"]),
    ("Health Inspection",       provider["health_inspection"]),
    ("Staffing",                provider["staffing"]),
    ("Quality of Resident Care",provider["qm_rating"]),
]

gauge_cols = st.columns(4)
for col, (label, raw) in zip(gauge_cols, rating_items):
    val = _parse_num(raw)
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=val if val is not None else 0,
        title={"text": label, "font": {"size": 12}},
        number={"font": {"size": 32, "color": "#e91e8c"}},
        gauge={
            "axis": {"range": [0, 5], "tickvals": [1, 2, 3, 4, 5], "tickwidth": 1},
            "bar": {"color": "#e91e8c", "thickness": 0.3},
            "bgcolor": "white",
            "steps": [
                {"range": [0, 2], "color": "#fce4ec"},
                {"range": [2, 4], "color": "#f8bbd0"},
                {"range": [4, 5], "color": "#f48fb1"},
            ],
            "threshold": {
                "line": {"color": "#9c27b0", "width": 4},
                "thickness": 0.75,
                "value": val if val is not None else 0,
            },
        },
    ))
    fig.update_layout(height=220, margin=dict(t=60, b=10, l=20, r=20), paper_bgcolor="white")
    col.plotly_chart(fig, use_container_width=True)

# ── STR Comparison Bar Charts ─────────────────────────────────────────────────
st.markdown("#### Short-Term Resident Quality Measures")
col_str1, col_str2 = st.columns(2)

PINK   = "#e91e8c"
PURPLE = "#9c27b0"
VIOLET = "#ce93d8"

with col_str1:
    fac   = _parse_num(claims["str_hospitalization"])
    natl  = _parse_num(averages["str_hosp_national"])
    state_v = _parse_num(averages["str_hosp_state"])
    vals  = [fac, natl, state_v]
    fig = go.Figure(go.Bar(
        x=["Facility", "National Avg", f"{state_code} Avg"],
        y=vals,
        marker_color=[PINK, PURPLE, VIOLET],
        text=[f"{v:.1f}%" if v is not None else "N/A" for v in vals],
        textposition="outside",
        textfont=dict(size=12),
        width=0.5,
    ))
    fig.update_layout(
        title=dict(text="STR Hospitalization Rate (%)", font=dict(size=14)),
        yaxis=dict(title="%", range=[0, _safe_max(vals) * 1.35]),
        height=340, margin=dict(t=50, b=20, l=40, r=20),
        showlegend=False, paper_bgcolor="white", plot_bgcolor="white",
    )
    col_str1.plotly_chart(fig, use_container_width=True)

with col_str2:
    fac   = _parse_num(claims["str_ed_visit"])
    natl  = _parse_num(averages["str_ed_national"])
    state_v = _parse_num(averages["str_ed_state"])
    vals  = [fac, natl, state_v]
    fig = go.Figure(go.Bar(
        x=["Facility", "National Avg", f"{state_code} Avg"],
        y=vals,
        marker_color=[PINK, PURPLE, VIOLET],
        text=[f"{v:.1f}%" if v is not None else "N/A" for v in vals],
        textposition="outside",
        textfont=dict(size=12),
        width=0.5,
    ))
    fig.update_layout(
        title=dict(text="STR ED Visit Rate (%)", font=dict(size=14)),
        yaxis=dict(title="%", range=[0, _safe_max(vals) * 1.35]),
        height=340, margin=dict(t=50, b=20, l=40, r=20),
        showlegend=False, paper_bgcolor="white", plot_bgcolor="white",
    )
    col_str2.plotly_chart(fig, use_container_width=True)

# ── LT Comparison Bar Charts ──────────────────────────────────────────────────
st.markdown("#### Long-Term Resident Quality Measures")
col_lt1, col_lt2 = st.columns(2)

with col_lt1:
    fac   = _parse_num(claims["lt_hospitalization"])
    natl  = _parse_num(averages["lt_hosp_national"])
    state_v = _parse_num(averages["lt_hosp_state"])
    vals  = [fac, natl, state_v]
    fig = go.Figure(go.Bar(
        x=["Facility", "National Avg", f"{state_code} Avg"],
        y=vals,
        marker_color=[PINK, PURPLE, VIOLET],
        text=[f"{v:.2f}" if v is not None else "N/A" for v in vals],
        textposition="outside",
        textfont=dict(size=12),
        width=0.5,
    ))
    fig.update_layout(
        title=dict(text="LT Hospitalizations (per 1,000 resident days)", font=dict(size=14)),
        yaxis=dict(title="per 1,000 days", range=[0, _safe_max(vals) * 1.35]),
        height=340, margin=dict(t=50, b=20, l=40, r=20),
        showlegend=False, paper_bgcolor="white", plot_bgcolor="white",
    )
    col_lt1.plotly_chart(fig, use_container_width=True)

with col_lt2:
    fac   = _parse_num(claims["lt_ed_visit"])
    natl  = _parse_num(averages["lt_ed_national"])
    state_v = _parse_num(averages["lt_ed_state"])
    vals  = [fac, natl, state_v]
    fig = go.Figure(go.Bar(
        x=["Facility", "National Avg", f"{state_code} Avg"],
        y=vals,
        marker_color=[PINK, PURPLE, VIOLET],
        text=[f"{v:.2f}" if v is not None else "N/A" for v in vals],
        textposition="outside",
        textfont=dict(size=12),
        width=0.5,
    ))
    fig.update_layout(
        title=dict(text="LT ED Visits (per 1,000 resident days)", font=dict(size=14)),
        yaxis=dict(title="per 1,000 days", range=[0, _safe_max(vals) * 1.35]),
        height=340, margin=dict(t=50, b=20, l=40, r=20),
        showlegend=False, paper_bgcolor="white", plot_bgcolor="white",
    )
    col_lt2.plotly_chart(fig, use_container_width=True)


# ── Export buttons (use session state — no re-fetch needed) ──────────────────

st.markdown("---")
col_pdf, col_docx = st.columns(2)

with col_pdf:
    from pdf_export import build_pdf
    pdf_bytes = build_pdf(ccn_used, state_code, rows, LOGO_PATH, medicare_url)
    st.download_button(
        label="Download PDF",
        data=pdf_bytes,
        file_name=f"facility_assessment_{ccn_used}.pdf",
        mime="application/pdf",
    )

with col_docx:
    from docx_export import build_docx
    docx_bytes = build_docx(ccn_used, state_code, rows, LOGO_PATH)
    st.download_button(
        label="Download Word Doc",
        data=docx_bytes,
        file_name=f"facility_assessment_{ccn_used}.docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
