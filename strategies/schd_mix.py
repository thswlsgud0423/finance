'''
SCHD 50% + S&P 500 50% (배당금은 50% S&P 500 / 50% SCHD에 넣기)  vs  S&P 500 100%

- 시작: 2011-11 말, $10,000
- 리밸런싱 없음, 세금·수수료 없음 (나중에 바꿔 보기)
- S&P 500 은 SPY 로 (배당을 따로 받아야 해서 지수가 아니라 ETF)
- 따라 하는 법: GUIDE.md 의 "번외: SCHD 반반" 을 한 단계씩
'''

import yfinance as yf
import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  
url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_CSV.zip"

# data loading
schd_price = yf.download("SCHD", start="2011-11-01", auto_adjust=False)['Close'].squeeze()
schd_div = yf.Ticker("SCHD").dividends
schd_div.index = schd_div.index.tz_localize(None)
spy = yf.download("SPY", start="2011-11-01", auto_adjust=True)['Close'].squeeze()
schd_price_m = schd_price.resample('ME').last().iloc[:-1]
spy_m = spy.resample('ME').last().iloc[:-1]

# 배당: 달마다 합계 (.sum), 배당 없는 달은 0 (.reindex + fill_value=0)
schd_div_m = schd_div.resample('ME').sum().reindex(schd_price_m.index, fill_value=0)

# 셋 다 "2011-11" 부터
schd_price_m = schd_price_m.loc["2011-11":]
spy_m = spy_m.loc["2011-11":]
schd_div_m = schd_div_m.loc["2011-11":]


# 반반 포트폴리오 (매달 한 줄씩)

schd_shares = 5000 / schd_price_m.iloc[0]
spy_shares = 5000 / spy_m.iloc[0]
values = [10000]

for t in range(1, len(spy_m)):
    cash = schd_shares * schd_div_m.iloc[t]
    spy_shares += (cash / 2) / spy_m.iloc[t] 
    schd_shares += (cash / 2) / schd_price_m.iloc[t]
    value = schd_shares * schd_price_m.iloc[t] + spy_shares * spy_m.iloc[t]
    values.append(value)

mix = pd.Series(values, index=spy_m.index)

# S&P 500 100%
spy100 = 10000 * spy_m / spy_m.iloc[0]

# CAGR, 변동성, 최대낙폭
def stats(value, name):
    ret = value.pct_change().dropna()          # 평가액 -> 월 수익률
    growth = (1 + ret).cumprod()
    drawdown = growth / growth.cummax() - 1

    cagr = growth.iloc[-1] ** (12 / len(ret)) - 1
    vol = ret.std() * np.sqrt(12)
    mdd = drawdown.min()
    print(f"{name:10} 끝 ${value.iloc[-1]:,.0f} | CAGR {cagr:.2%} | Vol {vol:.2%} | MaxDD {mdd:.2%}")

stats(mix, "SCHD 반반")
stats(spy100, "S&P 100%")


# Power BI
table = pd.DataFrame({'mix': mix, 'spy': spy100})
table.index.name = 'date'
table['mix_dd'] = mix / mix.cummax() - 1
table['spy_dd'] = spy100 / spy100.cummax() - 1
table.to_csv(ROOT / 'output' / 'schd_mix.csv')
print(table.head())
print(table.tail())

