import yfinance as yf
import pandas as pd
import numpy as np

# Download Index
df = yf.download("^SP500TR", start="2000-01-01", auto_adjust=True) # SP500TR includes dividends


close = df['Close'].squeeze()

monthly_close = close.resample('ME').last()
ret = monthly_close.pct_change().dropna()
ret = ret.iloc[:-1]

# Test outputs
'''
print(ret.head())
print(ret.tail())
print(len(ret))
'''

total = (1 + ret).prod()
# print(total)


# test = pd.Series([-0.5, 0.5])
# print((1 + test).cumprod()) # 0.5 * 1.5 = 0.75

years = len(ret) / 12
cagr = total ** (1 / years) - 1
# print(years, cagr)
vol = ret.std() * np.sqrt(12)
sharpe = ret.mean() * 12 / vol
# print(vol, sharpe)
growth = (1 + ret).cumprod()
peak = growth.cummax()
drawdown = (growth - peak) / peak
# print(drawdown.min(), drawdown.idxmin())

table = pd.DataFrame({
    'ret': ret,
    'growth': growth,
    'drawdown': drawdown
})
table.index.name = 'date'
table.to_csv('SP500_benchmark.csv')

print(table.head())
print(table.shape)