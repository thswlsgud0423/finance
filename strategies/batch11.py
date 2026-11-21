import numpy as np, pandas as pd
import lazy_prices.lazy_prices as lp
pd.set_option("display.width",250)
ff=lp.french_factors(); rf=ff["RF"]; mkt=ff["Mkt-RF"]+rf
fr=lp._french_csv
def dec(f,c): return fr(f)[c]
mom=dec("10_Portfolios_Prior_12_2_CSV.zip","Hi PRIOR")
val=dec("Portfolios_Formed_on_BE-ME_CSV.zip","Hi 10"); mid=dec("Portfolios_Formed_on_BE-ME_CSV.zip","6-Dec")
op=dec("Portfolios_Formed_on_OP_CSV.zip","Hi 10"); ep=dec("Portfolios_Formed_on_E-P_CSV.zip","Hi 10")
sv=dec("25_Portfolios_5x5_CSV.zip","SMALL HiBM")
ind=fr("49_Industry_Portfolios_CSV.zip").where(lambda x:x>-0.99); lr=np.log1p(ind)
sc=lr.rolling(12).sum().shift(2); w=pd.DataFrame(0.0,index=ind.index,columns=ind.columns)
for t in ind.index:
    s=sc.loc[t].dropna()
    if len(s)>=5: w.loc[t,s.nlargest(5).index]=.2
rot=(w*ind.fillna(0)).sum(axis=1)[sc.notna().sum(axis=1)>=5]
lvl=(1+mkt).cumprod(); on=(lvl>lvl.rolling(10).mean()).shift(1).astype(float)
trend=on*mkt+(1-on)*rf
H=lambda g,h:g-h/1200
S={"1 Momentum (top decile, 12-2)":H(mom,3),"2 Value (top B/M decile)":H(val,1),"3 Quality (top profitability decile)":H(op,1),
"4 Small-cap value (smallest/highest B/M)":H(sv,2),"5 GARP* (profitable + mid-valued)":H((op+mid)/2,1),
"6 Multi-factor (value+momentum+quality)":H((val+mom+op)/3,2),"7 Trend following (10m)":H(trend,0.5),
"9 Magic Formula* (cheap E/P + profitability)":H((ep+op)/2,1),"10 Sector rotation (top 5 of 49, 12m)":H(rot,1)}
def st(r,lo):
    r=r[r.index>=pd.Period(lo,"M")].dropna(); b=mkt.reindex(r.index); f=rf.reindex(r.index)
    ann=lambda x:(1+x).prod()**(12/len(x))-1; sh=lambda x:(x-f).mean()*12/(x.std()*np.sqrt(12))
    a,t=lp.ols_hac(r-f,pd.DataFrame({"m":b-f}),lags=6)
    c=(1+r).cumprod()
    return dict(ret=100*ann(r),mkt=100*ann(b),diff=100*(ann(r)-ann(b)),sh=sh(r),msh=sh(b),t=t["alpha"],dd=100*(c/c.cummax()-1).min())
rows=[]
for k,r in S.items():
    for lo in ("1963-07","2000-01","2014-01","2020-01"):
        rows.append(dict(strategy=k,since=lo[:4],**st(r,lo)))
d=pd.DataFrame(rows)
print(d.pivot(index="strategy",columns="since",values=["ret","diff","sh","t"]).round(1).to_string())
print(d[d.since=="1963"][["strategy","ret","mkt","msh","sh","dd"]].round(2).to_string(index=False))
# ETFs (real products, fees included)
def m(t,s="2003-01-01"):
    x=lp.daily_adjclose(t,start=s).resample("ME").last(); x.index=x.index.to_period("M"); return x
px=pd.DataFrame({t:m(t) for t in ["SPY","EFA","AGG","MTUM","QUAL","VLUE","IJS","VIG","NOBL","DGRO","COWZ","SPHQ","RPV","IWN"]})
r=px.pct_change()
print("\nREAL ETFs vs SPY (since each launch):")
rows=[]
for t in px.columns[1:]:
    if t in("EFA","AGG"):continue
    x=r[t].dropna(); b=r.SPY.reindex(x.index); f=rf.reindex(x.index)
    ann=lambda z:(1+z).prod()**(12/len(z))-1; a,tt=lp.ols_hac(x-f,pd.DataFrame({"m":b-f}),lags=6)
    rows.append(dict(etf=t,start=str(x.index[0]),ret=100*ann(x),spy=100*ann(b),diff=100*(ann(x)-ann(b)),t=tt["alpha"]))
print(pd.DataFrame(rows).round(1).to_string(index=False))
# dual momentum
ok=r[["SPY","EFA","AGG"]].dropna().index[0]
px2=px[(px.index>=ok)&(px.index<=rf.index[-1])]; r2=px2.pct_change(); rows=[]
p12=px2.pct_change(12); rfl=(1+rf).rolling(12).apply(np.prod,raw=True)-1
out={}
idx=r2.index
for i in range(13,len(idx)):
    p=idx[i-1]; t=idx[i]
    s,e=p12.SPY.loc[p],p12.EFA.loc[p]
    pick="AGG" if s<=rfl.loc[p] else ("SPY" if s>=e else "EFA")
    out[t]=r2[pick].loc[t]-(0.001*(1 if pick!=out.get("prev") else 0))*0
dm=pd.Series({k:v for k,v in out.items()})
b=r2.SPY.reindex(dm.index);f=rf.reindex(dm.index);ann=lambda z:(1+z).prod()**(12/len(z))-1
a,tt=lp.ols_hac(dm-f,pd.DataFrame({"m":b-f}),lags=6)
print(f"\n12 Dual momentum (SPY/EFA/AGG, 12m) from {dm.index[0]}: {100*ann(dm):.1f}% vs SPY {100*ann(b):.1f}%  diff {100*(ann(dm)-ann(b)):+.1f}  alpha t {tt['alpha']:.1f}")
