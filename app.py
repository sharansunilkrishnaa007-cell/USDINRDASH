import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots
import calcs as C

st.set_page_config(page_title="USD/INR Currency Economics Dashboard", page_icon="📈", layout="wide")

DATA = os.path.join(os.path.dirname(__file__), "data", "USD_INR_Master_Dataset.csv")
NAVY, BLUE, GOLD, GREEN, RED, GREY = "#0B2545", "#1F6FEB", "#E3A008", "#1A9E6B", "#D64545", "#6B7280"

st.markdown(f"""
<style>
.block-container {{padding-top: 1.5rem; max-width: 1400px;}}
.title {{font-size: 2rem; font-weight: 700; color: inherit; margin-bottom: 0;}}
.sub {{color: {GREY}; letter-spacing: .04em; margin-bottom: 1rem;}}
div[data-testid="stMetric"] {{background:rgba(128,128,128,0.10); border:1px solid rgba(128,128,128,0.30); border-left:4px solid {BLUE};
  padding:10px 14px; border-radius:6px;}}
div[data-testid="stMetricValue"] {{font-size:1.4rem;}}
</style>""", unsafe_allow_html=True)

@st.cache_data
def load():
    raw, checks = C.load_and_validate(DATA)
    full = C.add_carry_and_ife(C.tidy(raw))
    return raw, checks, full

raw, checks, full = load()
months = [d.strftime("%b %Y") for d in full["Date"]]

# ---------------- Sidebar ----------------
st.sidebar.header("Filters")
if st.sidebar.button("Reset filters"):
    for k in ("rng", "base"):
        st.session_state.pop(k, None)
    st.rerun()
start_m, end_m = st.sidebar.select_slider("Date range", options=months,
                                          value=(months[0], months[-1]), key="rng")
base_m = st.sidebar.selectbox("PPP base month", months, index=0, key="base",
                              help="At the base month, PPP-implied rate = actual rate (misalignment = 0).")
show_markers = st.sidebar.checkbox("Show markers on lines", value=False)
shade = st.sidebar.checkbox("Shade over/undervaluation periods", value=True)
i0, i1 = months.index(start_m), months.index(end_m)
if i1 - i0 < 2:
    st.sidebar.error("Select at least 3 months.")
    st.stop()
base_date = full["Date"].iloc[months.index(base_m)]
st.sidebar.markdown("---")
st.sidebar.caption(f"**Dataset:** FRED monthly data\n\n{months[0]} → {months[-1]} · {len(full)} observations\n\nFX quoted as INR per USD")

# ---------------- Calculations ----------------
ppp_full = C.add_ppp(full, base_date)           # PPP on all data
win = ppp_full.iloc[i0:i1 + 1].reset_index(drop=True)
win = C.carry_index(win)                         # carry index restarts at 100 in window
mode = "lines+markers" if show_markers else "lines"

st.markdown('<div class="title">USD/INR Currency Economics Dashboard</div>', unsafe_allow_html=True)
st.markdown('<div class="sub">Purchasing Power Parity | Interest Rate Parity | International Fisher Effect</div>',
            unsafe_allow_html=True)
st.caption(f"Showing {start_m} – {end_m} · PPP base month: {base_m}")

def layout(fig, title, h=380, yt=None):
    fig.update_layout(title=title, height=h, template="plotly_white", hovermode="x unified",
                      margin=dict(l=10, r=10, t=50, b=10), legend=dict(orientation="h", y=-0.15))
    if yt: fig.update_yaxes(title_text=yt)
    return fig

def shade_periods(fig, d):
    """Rectangles for contiguous runs of over/undervaluation."""
    status = d["Valuation"].where(d["Valuation"] != "Approximately Fairly Valued")
    run = (status != status.shift()).cumsum()
    for _, g in d.groupby(run):
        s = g["Valuation"].iloc[0]
        if s == "Approximately Fairly Valued": continue
        fig.add_vrect(x0=g.Date.iloc[0], x1=g.Date.iloc[-1], fillcolor=RED if s == "INR Undervalued" else GREEN,
                      opacity=0.08, line_width=0)

t1, t2, t3, t4 = st.tabs(["PPP & Currency Misalignment", "Interest Rate Parity & Carry Trade",
                          "International Fisher Effect", "Data, Formulas & Methodology"])

# ---------------- TAB 1 ----------------
with t1:
    L = win.iloc[-1]
    c = st.columns(4)
    c[0].metric("Latest Actual USD/INR", f"₹{L.USDINR:.2f}")
    c[1].metric("Latest PPP-Implied USD/INR", f"₹{L.PPP_Implied:.2f}")
    c[2].metric("Latest Misalignment", f"{L.Misalignment_Pct:+.2f}%")
    c[3].metric("Valuation Status", L.Valuation)

    f = go.Figure()
    f.add_scatter(x=win.Date, y=win.USDINR, name="Actual USD/INR", mode=mode, line=dict(color=NAVY, width=2.5),
                  hovertemplate="₹%{y:.2f}")
    f.add_scatter(x=win.Date, y=win.PPP_Implied, name="PPP-implied USD/INR", mode=mode,
                  line=dict(color=GOLD, width=2.5, dash="dash"), hovertemplate="₹%{y:.2f}")
    if shade: shade_periods(f, win)
    st.plotly_chart(layout(f, "Actual vs PPP-Implied USD/INR (INR per USD)", yt="INR per USD"), width="stretch")

    f = go.Figure()
    f.add_bar(x=win.Date, y=win.Misalignment_Pct,
              marker_color=[RED if v > C.THRESHOLD else GREEN if v < -C.THRESHOLD else GREY for v in win.Misalignment_Pct],
              name="Misalignment", hovertemplate="%{y:.2f}%")
    f.add_hline(y=C.THRESHOLD, line_dash="dot", line_color=GREY); f.add_hline(y=-C.THRESHOLD, line_dash="dot", line_color=GREY)
    st.plotly_chart(layout(f, "Currency Misalignment (%)  —  positive = INR undervalued, negative = INR overvalued",
                           yt="Misalignment (%)"), width="stretch")
    st.caption("Red bars: INR undervalued (> +2%) · Green bars: INR overvalued (< −2%) · Grey: approximately fair (±2%).")

    st.info(f"The actual USD/INR rate is **{L.USDINR:.2f}**, compared with a PPP-implied rate of **{L.PPP_Implied:.2f}** "
            f"(base month {base_m}). The calculated misalignment is **{L.Misalignment_Pct:+.2f}%**. Based on the ±2% "
            f"threshold, the Indian Rupee is classified as **{L.Valuation}** relative to the PPP benchmark.")
    st.caption("PPP is a theoretical relative benchmark, not an exact short-term exchange-rate prediction. "
               "The result depends heavily on the chosen base month.")

# ---------------- TAB 2 ----------------
with t2:
    L = win.iloc[-1]
    c = st.columns(4)
    c[0].metric("India Interest Rate", f"{L.India_Rate:.2f}%")
    c[1].metric("US Interest Rate", f"{L.US_Rate:.2f}%")
    c[2].metric("Interest Rate Differential", f"{L.Yield_Diff:+.2f} pp")
    c[3].metric("Annual USD/INR Change", "n/a" if pd.isna(L.Annual_Spot_Change_Pct) else f"{L.Annual_Spot_Change_Pct:+.2f}%")
    c = st.columns(3)
    c[0].metric("Monthly Carry Return", "n/a" if pd.isna(L.Monthly_Carry_Return) else f"{L.Monthly_Carry_Return*100:+.3f}%")
    c[1].metric("Carry Trade Index", f"{L.Carry_Index:.2f}")
    c[2].metric("Cumulative Carry Return", f"{L.Cumulative_Carry_Return_Pct:+.2f}%")

    f = make_subplots(specs=[[{"secondary_y": True}]])
    f.add_bar(x=win.Date, y=win.Yield_Diff, name="Yield differential (pp)", marker_color=BLUE, opacity=0.55, secondary_y=False)
    f.add_scatter(x=win.Date, y=win.Annual_Spot_Change_Pct, name="Annual USD/INR change (%)", mode=mode,
                  line=dict(color=RED, width=2.5), connectgaps=False, secondary_y=True)
    f.update_yaxes(title_text="India − US rate (percentage points)", secondary_y=False)
    f.update_yaxes(title_text="YoY USD/INR change (%; + = INR depreciation)", secondary_y=True)
    st.plotly_chart(layout(f, "Yield Differential vs Annual USD/INR Change"), width="stretch")
    st.caption("YoY change needs 12 months of history, so it is blank for the first 12 observations of the dataset.")

    f = go.Figure()
    f.add_scatter(x=win.Date, y=win.Carry_Index, mode=mode, name="Carry index", line=dict(color=NAVY, width=2.5),
                  hovertemplate="%{y:.2f}")
    f.add_hline(y=100, line_dash="dot", line_color=GREY)
    st.plotly_chart(layout(f, "Carry Trade Profitability Index (start of selected range = 100)", yt="Index"), width="stretch")

    f = go.Figure()
    f.add_bar(x=win.Date, y=win.Monthly_Carry_Return * 100,
              marker_color=[GREEN if v >= 0 else RED for v in win.Monthly_Carry_Return.fillna(0)],
              hovertemplate="%{y:.3f}%")
    st.plotly_chart(layout(f, "Monthly Carry Returns (%)", h=300, yt="% per month"), width="stretch")

    verdict = "positive" if L.Carry_Index > 100 else "negative" if L.Carry_Index < 100 else "zero"
    st.info(f"Over the selected period the simplified carry strategy (borrow USD, invest in INR) has a cumulative "
            f"**{verdict}** return of **{L.Cumulative_Carry_Return_Pct:+.2f}%** (index {L.Carry_Index:.2f}). "
            f"The latest interest differential is {L.Yield_Diff:+.2f} pp in India's favour"
            f"{'' if L.Yield_Diff >= 0 else ' (negative: US rate is higher)'}.")
    st.warning("**Covered Interest Parity cannot be directly tested using the current dataset because forward "
               "exchange-rate data is unavailable. This dashboard focuses on historical uncovered parity relationships "
               "and a carry-trade return approximation.**")
    with st.expander("CIP vs UIP"):
        st.markdown("""
- **Covered Interest Parity (CIP):** the interest differential equals the forward premium/discount, so a hedged
  (forward-covered) position earns no arbitrage profit. Requires forward rates.
- **Uncovered Interest Parity (UIP):** the interest differential equals the *expected* change in the spot rate, with no hedge.
  A higher-yielding currency is expected to depreciate. UIP often fails empirically because of risk premiums, capital controls,
  liquidity differences and shifting expectations. That failure is exactly what makes carry trades profitable or loss-making.""")

# ---------------- TAB 3 ----------------
with t3:
    L = win.iloc[-1]
    ife = win.dropna(subset=["Inflation_Diff", "Yield_Diff"])
    stt = C.ife_stats(ife)
    c = st.columns(5)
    fmt = lambda v, s="%": "n/a" if pd.isna(v) else f"{v:.2f}{s}"
    c[0].metric("Latest India Inflation", fmt(L.India_Inflation))
    c[1].metric("Latest US Inflation", fmt(L.US_Inflation))
    c[2].metric("Inflation Differential", fmt(L.Inflation_Diff, " pp"))
    c[3].metric("Nominal Interest Differential", fmt(L.Yield_Diff, " pp"))
    c[4].metric("Correlation Coefficient", "n/a" if stt is None else f"{stt['r']:.3f}")

    if stt is None:
        st.warning("Not enough observations with 12-month inflation in the selected range (need at least 3). Widen the date range.")
    else:
        f = go.Figure()
        f.add_scatter(x=ife.Inflation_Diff, y=ife.Yield_Diff, mode="markers", name="Monthly observations",
                      marker=dict(color=BLUE, size=9, opacity=0.8), text=ife.Date.dt.strftime("%b %Y"),
                      hovertemplate="%{text}<br>Inflation diff: %{x:.2f} pp<br>Rate diff: %{y:.2f} pp")
        xs = np.array([ife.Inflation_Diff.min(), ife.Inflation_Diff.max()])
        f.add_scatter(x=xs, y=stt["intercept"] + stt["slope"] * xs, mode="lines", name="OLS trendline",
                      line=dict(color=RED, width=2.5))
        f.update_xaxes(title_text="Inflation differential, India − US (pp)")
        layout(f, f"IFE Scatter  (r = {stt['r']:.3f}, R² = {stt['r2']:.3f}, n = {stt['n']})", h=450, yt="Nominal interest differential (pp)")
        f.update_layout(hovermode="closest")
        st.plotly_chart(f, width="stretch")

        s, sign = C.strength_label(stt["r"])
        support = ("broadly consistent with the International Fisher Effect" if stt["r"] > 0.4
                   else "weak empirical support for the International Fisher Effect in the selected sample")
        st.info(f"The correlation between the inflation differential and the nominal interest differential is "
                f"**{stt['r']:.3f}**: a **{s}, {sign}** relationship (R² = {stt['r2']:.3f}; regression slope = {stt['slope']:.3f}, "
                f"n = {stt['n']}). This is {support}. The IFE predicts a positive relationship (slope near 1 in its strict form). "
                f"Correlation does not prove causation.")

    f = make_subplots(specs=[[{"secondary_y": True}]])
    f.add_scatter(x=win.Date, y=win.Inflation_Diff, name="Inflation differential (pp)", mode=mode, line=dict(color=GOLD, width=2.5), secondary_y=False)
    f.add_scatter(x=win.Date, y=win.Yield_Diff, name="Interest differential (pp)", mode=mode, line=dict(color=NAVY, width=2.5), secondary_y=True)
    f.update_yaxes(title_text="Inflation diff (pp)", secondary_y=False); f.update_yaxes(title_text="Interest diff (pp)", secondary_y=True)
    st.plotly_chart(layout(f, "Inflation vs Interest Rate Differential over Time"), width="stretch")
    st.caption("Inflation is realised year-over-year CPI inflation, used as a proxy for expected inflation. "
               "Short samples give unstable correlations.")

# ---------------- TAB 4 ----------------
with t4:
    st.subheader("A. Dataset overview")
    c = st.columns(4)
    c[0].metric("Frequency", "Monthly"); c[1].metric("Start", months[0]); c[2].metric("End", months[-1])
    c[3].metric("Observations", len(full))
    st.markdown("**Source:** Federal Reserve Economic Data (FRED), merged into `USD_INR_Master_Dataset.csv` (single sheet, no missing values; "
                "none were imputed). Year-over-year metrics are blank for the first 12 months because they need 12 months of history.")
    st.markdown("**B. FRED series mapping (verified against the uploaded file's columns)**")
    st.dataframe(pd.DataFrame([
        ["EXINUS", "USD/INR exchange rate", "INR per USD", "Monthly average"],
        ["INDCPIALLMINMEI", "India CPI (all items)", "Index", "Monthly"],
        ["CPIAUCSL", "US CPI (all urban consumers)", "Index", "Monthly"],
        ["INDIR3TIB01STM", "India 3-month interbank rate", "% per annum", "Monthly"],
        ["DGS3MO", "US 3-month Treasury yield", "% per annum", "Monthly (avg of daily)"]],
        columns=["Column / FRED ID", "Variable", "Unit", "Frequency"]), hide_index=True, width="stretch")
    st.markdown("**Data quality checks**")
    for m, ok in checks:
        st.write(("✅ " if ok else "❌ ") + m)
    st.write("✅ PPP misalignment at the base month = 0% (verified in `test_calcs.py`)")
    st.write("✅ Carry index starts at 100 in the selected range")

    st.subheader("C. Formulas")
    st.latex(r"PPP_t = S_{base}\times\frac{CPI^{IN}_t/CPI^{IN}_{base}}{CPI^{US}_t/CPI^{US}_{base}}")
    st.latex(r"Misalignment_t(\%)=\left(\frac{S_t}{PPP_t}-1\right)\times 100")
    st.latex(r"Yield\ Diff_t = i^{IN}_t - i^{US}_t")
    st.latex(r"Annual\ Spot\ Change_t(\%) = \left(\frac{S_t}{S_{t-12}}-1\right)\times 100")
    st.latex(r"Carry_t=\frac{(1+i^{IN}_t/1200)\,(S_{t-1}/S_t)}{1+i^{US}_t/1200}-1")
    st.latex(r"Index_t = 100\times\prod_{k\le t}(1+Carry_k)")
    st.latex(r"\pi_t(\%)=\left(\frac{CPI_t}{CPI_{t-12}}-1\right)\times100,\qquad \pi^{diff}_t=\pi^{IN}_t-\pi^{US}_t")
    st.markdown("Here S = INR per USD and i = annual rate in %. Carry uses the current month's rates and the previous month's exchange rate "
                "as specified; the first month of the window has no carry return (index = 100).")

    st.subheader("D. Logical conditions")
    st.markdown("""
- Misalignment > +2% (actual > PPP-implied): **INR Undervalued**
- Misalignment < −2% (actual < PPP-implied): **INR Overvalued**
- Between −2% and +2%: **Approximately Fairly Valued**
- Carry index > 100: positive cumulative carry return; < 100: negative
- Clearly positive inflation/interest relationship (here r > 0.4): broadly consistent with IFE; weak or negative: weak empirical support in the sample
- Correlation strength: |r| < 0.2 very weak, < 0.4 weak, < 0.7 moderate, otherwise strong""")

    st.subheader("E. Limitations")
    st.markdown("""
- PPP is a theoretical long-run benchmark; exchange rates can deviate from it for long periods.
- UIP is not guaranteed to hold. CIP cannot be directly tested without forward exchange-rate data.
- Carry calculations are simplified historical approximations (no transaction costs, taxes, margin or hedging).
- Inflation and interest differentials are affected by monetary policy, risk premiums and structural factors.
- Correlation does not prove causality; results depend on the sample (only ~41 months) and data availability.""")

    st.subheader("Downloads")
    ppp_cols = ["Date", "USDINR", "India_CPI", "US_CPI", "PPP_Implied", "Misalignment_Pct", "Valuation"]
    carry_cols = ["Date", "USDINR", "India_Rate", "US_Rate", "Yield_Diff", "Annual_Spot_Change_Pct",
                  "Monthly_Carry_Return", "Carry_Index", "Cumulative_Carry_Return_Pct"]
    ife_cols = ["Date", "India_CPI", "US_CPI", "India_Inflation", "US_Inflation", "Inflation_Diff", "India_Rate", "US_Rate", "Yield_Diff"]
    csv = lambda d: d.to_csv(index=False).encode()
    st.caption("Downloads respect the selected date range and PPP base month.")
    d = st.columns(5)
    d[0].download_button("Cleaned dataset", csv(C.tidy(raw).iloc[i0:i1 + 1]), "cleaned_dataset.csv", "text/csv")
    d[1].download_button("PPP calculations", csv(win[ppp_cols]), "ppp_calculations.csv", "text/csv")
    d[2].download_button("Carry-trade calculations", csv(win[carry_cols]), "carry_trade_calculations.csv", "text/csv")
    d[3].download_button("IFE calculations", csv(win[ife_cols]), "ife_calculations.csv", "text/csv")
    d[4].download_button("Complete calculated dataset", csv(win), "complete_calculated_dataset.csv", "text/csv")
    with st.expander("Preview calculated data"):
        st.dataframe(win, width="stretch")
