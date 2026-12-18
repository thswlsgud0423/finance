'''
매달 말에 S&P 500을 봅니다.
- 10개월 평균보다 위면 다음 달은 주식
- 아래면 다음 달은 국채

and vice versa
'''

import yfinance as yf
import pandas as pd
import numpy as np

# Data download
stock = yf.download("^SP500TR", start="1998-01-01", auto_adjust=True)['Close'].squeeze()
bond = yf.download("VUSTX", start="1998-01-01", auto_adjust=True)['Close'].squeeze()

stock = stock.resample('ME').last().iloc[:-1]
bond = bond.resample('ME').last().iloc[:-1]
stock_ret = stock.pct_change()
bond_ret = bond.pct_change()


avg10 = stock.rolling(10).mean()
above = stock > avg10
hold_stock = above.shift(1)

ret = stock_ret.where(hold_stock == True, bond_ret)
ret = ret.loc["2000-02":]

ret_reverse = stock_ret.where(hold_stock == False, bond_ret)
ret_reverse = ret_reverse.loc["2000-02":]

# cash
ret_cash = ret.where(hold_stock == True, 0)
ret_cash = ret_cash.loc["2000-02":]


# dataframe
growth = (1 + ret).cumprod()
drawdown = growth / growth.cummax() - 1
cagr = growth.iloc[-1] ** (12 / len(ret)) - 1
vol = ret.std() * np.sqrt(12)
sharpe = ret.mean() * 12 / vol

# reverse dataframe
growth_reverse = (1 + ret_reverse).cumprod()
drawdown_reverse = growth_reverse / growth_reverse.cummax() - 1
cagr_reverse = growth_reverse.iloc[-1] ** (12 / len(ret_reverse)) - 1
vol_reverse = ret_reverse.std() * np.sqrt(12)
sharpe_reverse = ret_reverse.mean() * 12 / vol_reverse

# cash dataframe
growth_cash = (1 + ret_cash).cumprod()
drawdown_cash = growth_cash / growth_cash.cummax() - 1
cagr_cash = growth_cash.iloc[-1] ** (12 / len(ret_cash)) - 1
vol_cash = ret_cash.std() * np.sqrt(12)
sharpe_cash = ret_cash.mean() * 12 / vol_cash

# print(f"CAGR {cagr:.2%} | Vol {vol:.2%} | Sharpe {sharpe:.2f} | MaxDD {drawdown.min():.2%}")
# print(f"CAGR_reserve {cagr_reverse:.2%} | Vol_reserve {vol_reverse:.2%} | Sharpe_reserve {sharpe_reverse:.2f} | MaxDD_reserve {drawdown_reverse.min():.2%}")
# print(f"CAGR_cash {cagr_cash:.2%} | Vol_cash {vol_cash:.2%} | Sharpe_cash {sharpe_cash:.2f} | MaxDD_cash {drawdown_cash.min():.2%}")


# dataframe table
table = pd.DataFrame({'ret': ret, 'growth': growth, 'drawdown': drawdown})
table.index.name = 'date'
# table.to_csv('output/trend.csv')

table_reverse = pd.DataFrame({'ret': ret_reverse, 'growth': growth_reverse, 'drawdown': drawdown_reverse})
table_reverse.index.name = 'date'
table_reverse.to_csv('output/trend_reverse.csv')

table_cash = pd.DataFrame({'ret': ret_cash})
table_cash.index.name = 'date'
# table_cash.to_csv('output/trend_cash.csv')

# lets be more realistic

# RF (T-bill 월수익률)
url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip"
ff = pd.read_csv(url, compression='zip', skiprows=3, index_col=0)

ff = ff[ff.index.astype(str).str.strip().str.len() == 6]
ff.index = pd.to_datetime(ff.index.str.strip(), format='%Y%m') + pd.offsets.MonthEnd(0)
rf = ff['RF'].astype(float) / 100

# cash (이자 0%)  <- 기존 그대로
ret_cash = ret.where(hold_stock == True, 0)
ret_cash = ret_cash.loc["2000-02":]

# cash (실제 T-bill 이자)
ret_cash_rf = stock_ret.where(hold_stock == True, rf)
ret_cash_rf = ret_cash_rf.loc["2000-02":]

# cash (T-bill 이자) 지표
growth_cash_rf = (1 + ret_cash_rf).cumprod()
drawdown_cash_rf = growth_cash_rf / growth_cash_rf.cummax() - 1
cagr_cash_rf = growth_cash_rf.iloc[-1] ** (12 / len(ret_cash_rf)) - 1
vol_cash_rf = ret_cash_rf.std() * np.sqrt(12)
sharpe_cash_rf = (ret_cash_rf - rf.reindex(ret_cash_rf.index)).mean() * 12 / vol_cash_rf  # 초과수익 기준

#print(f"CAGR_cash    {cagr_cash:.2%} | MaxDD {drawdown_cash.min():.2%}")
#print(f"CAGR_cash_rf {cagr_cash_rf:.2%} | Vol {vol_cash_rf:.2%} | Sharpe(초과) {sharpe_cash_rf:.2f} | MaxDD {drawdown_cash_rf.min():.2%}")

# transaction cost
transaction_cost = 0.0003  # 0.03% transaction cost
switch = (hold_stock != hold_stock.shift(1)).astype(int)
switch = switch.loc["2000-02":]
# print(switch.loc["2000-02":].sum())

ret_cash_rf_net = ret_cash_rf - switch * transaction_cost 
growth_net = (1 + ret_cash_rf_net).cumprod()
cagr_net = growth_net.iloc[-1] ** (12 / len(ret_cash_rf_net)) - 1
# print(f"비용 전 {cagr_cash_rf:.2%} -> 비용 후 {cagr_net:.2%}")

for c in [0.0003, 0.001, 0.005, 0.01]:
    net = ret_cash_rf - switch * c
    g = (1 + net).cumprod()
    print(f"{c:.2%}  CAGR {g.iloc[-1] ** (12 / len(net)) - 1:.2%}")