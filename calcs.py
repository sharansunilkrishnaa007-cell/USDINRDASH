"""All finance calculations (kept separate from the UI so they can be tested)."""
import numpy as np
import pandas as pd

COLS = {
    "date": "observation_date",
    "fx": "EXINUS",          # INR per USD
    "cpi_in": "INDCPIALLMINMEI",
    "cpi_us": "CPIAUCSL",
    "r_in": "INDIR3TIB01STM",  # % p.a.
    "r_us": "DGS3MO",          # % p.a.
}
THRESHOLD = 2.0  # +/- % band for "fairly valued"


def load_and_validate(path):
    """Load the master CSV and return (dataframe, list of validation messages)."""
    df = pd.read_csv(path)
    msgs = []
    df[COLS["date"]] = pd.to_datetime(df[COLS["date"]])
    df = df.sort_values(COLS["date"]).reset_index(drop=True)
    msgs.append(("Dates parsed & sorted chronologically", df[COLS["date"]].is_monotonic_increasing))
    msgs.append(("No duplicate monthly observations", not df[COLS["date"]].dt.to_period("M").duplicated().any()))
    msgs.append(("Exchange rates all positive", bool((df[COLS["fx"]] > 0).all())))
    msgs.append(("CPI values all positive", bool((df[[COLS["cpi_in"], COLS["cpi_us"]]] > 0).all().all())))
    msgs.append(("No missing values", not df.isna().any().any()))
    gaps = df[COLS["date"]].dt.to_period("M").diff().dropna()
    msgs.append(("No gaps in the monthly series", bool((gaps.apply(lambda x: x.n) == 1).all())))
    msgs.append(("Interest rates look like % values (0-100)",
                 bool(df[[COLS["r_in"], COLS["r_us"]]].max().max() < 100)))
    return df, msgs


def tidy(df):
    out = pd.DataFrame({
        "Date": df[COLS["date"]],
        "USDINR": df[COLS["fx"]],
        "India_CPI": df[COLS["cpi_in"]],
        "US_CPI": df[COLS["cpi_us"]],
        "India_Rate": df[COLS["r_in"]],
        "US_Rate": df[COLS["r_us"]],
    })
    return out


def add_ppp(d, base_date):
    d = d.copy()
    b = d.loc[d["Date"] == pd.Timestamp(base_date)].iloc[0]
    d["PPP_Implied"] = b.USDINR * (d.India_CPI / b.India_CPI) / (d.US_CPI / b.US_CPI)
    d["Misalignment_Pct"] = (d.USDINR / d.PPP_Implied - 1) * 100
    d["Valuation"] = np.select(
        [d.Misalignment_Pct > THRESHOLD, d.Misalignment_Pct < -THRESHOLD],
        ["INR Undervalued", "INR Overvalued"], default="Approximately Fairly Valued")
    return d


def add_carry_and_ife(d):
    """Calculations that need 12-month / 1-month lags; run on the FULL dataset."""
    d = d.copy()
    d["Yield_Diff"] = d.India_Rate - d.US_Rate
    d["Annual_Spot_Change_Pct"] = (d.USDINR / d.USDINR.shift(12) - 1) * 100
    d["Monthly_Carry_Return"] = ((1 + d.India_Rate / 100 / 12) * (d.USDINR.shift(1) / d.USDINR)
                                 / (1 + d.US_Rate / 100 / 12)) - 1
    d["India_Inflation"] = (d.India_CPI / d.India_CPI.shift(12) - 1) * 100
    d["US_Inflation"] = (d.US_CPI / d.US_CPI.shift(12) - 1) * 100
    d["Inflation_Diff"] = d.India_Inflation - d.US_Inflation
    return d


def carry_index(d):
    """Index = 100 at first row of the (filtered) window, then compounds monthly returns."""
    d = d.copy()
    r = d["Monthly_Carry_Return"].fillna(0.0)
    r.iloc[0] = 0.0  # first month of the window has no conversion return
    d["Carry_Index"] = 100 * (1 + r).cumprod()
    d["Cumulative_Carry_Return_Pct"] = d.Carry_Index - 100
    return d


def ife_stats(d):
    x = d[["Inflation_Diff", "Yield_Diff"]].dropna()
    if len(x) < 3:
        return None
    r = np.corrcoef(x.Inflation_Diff, x.Yield_Diff)[0, 1]
    slope, intercept = np.polyfit(x.Inflation_Diff, x.Yield_Diff, 1)
    return dict(n=len(x), r=r, r2=r ** 2, slope=slope, intercept=intercept)


def strength_label(r):
    a = abs(r)
    s = "very weak" if a < 0.2 else "weak" if a < 0.4 else "moderate" if a < 0.7 else "strong"
    return s, ("positive" if r > 0 else "negative")
