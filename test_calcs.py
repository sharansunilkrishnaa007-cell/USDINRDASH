import numpy as np, pandas as pd
from calcs import *
df, msgs = load_and_validate("data/USD_INR_Master_Dataset.csv")
for m, ok in msgs: print("OK " if ok else "FAIL", m); assert ok
d = add_carry_and_ife(tidy(df))
for base in [d.Date.iloc[0], d.Date.iloc[10], d.Date.iloc[-1]]:
    p = add_ppp(d, base); row = p[p.Date == base].iloc[0]
    assert abs(row.PPP_Implied-row.USDINR)<1e-9 and abs(row.Misalignment_Pct)<1e-9
print("PPP base checks pass")
c = carry_index(d)
assert c.Carry_Index.iloc[0] == 100
# manual check of one month
i=5; man=((1+d.India_Rate[i]/1200)*(d.USDINR[i-1]/d.USDINR[i])/(1+d.US_Rate[i]/1200))-1
assert abs(man-d.Monthly_Carry_Return[i])<1e-12
assert abs(c.Carry_Index.iloc[-1]-100*np.prod(1+c.Monthly_Carry_Return.fillna(0)))<1e-9
assert d.India_Inflation.iloc[:12].isna().all() and d.India_Inflation.notna().iloc[12:].all()
p=add_ppp(d,d.Date.iloc[0]).iloc[-1]
print(p[["Date","USDINR","PPP_Implied","Misalignment_Pct","Valuation"]].to_dict())
print(c.iloc[-1][["Carry_Index","Cumulative_Carry_Return_Pct","Annual_Spot_Change_Pct"]].to_dict())
print(ife_stats(d))
