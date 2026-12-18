import pandas as pd
import numpy as np


url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_CSV.zip"
ind = pd.read_csv(url, compression='zip', skiprows=11, nrows=1203, index_col=0)
ind.to_csv('49_Industry_Portfolios.csv')

# print(ind.shape)
# print(ind.head())
# print(ind.tail())


ind = ind.replace([-99.99, -999], np.nan)
ind = ind / 100
ind.index = pd.to_datetime(ind.index.astype(str), format='%Y%m') + pd.offsets.MonthEnd(0)
ind.columns = ind.columns.str.strip()

# print(ind.loc["2008-10", ["Food", "Banks", "Autos"]])
# print(ind.isna().sum().sum())

past12 = np.log1p(ind).rolling(12).sum()
rank = past12.rank(axis=1, ascending=False, method='first')
pick = rank[rank <= 5].notna().astype(int)

held = pick.shift(1)
ret = (ind * held).sum(axis=1) / 5 # 수입 * 보유 수
ret = ret.loc["2000-02":]


# print(ret.head())
# print(ret.tail())
# print(len(ret))


# 지표 (전체 기간에 숫자 하나씩)
total = (1 + ret).prod()
years = len(ret) / 12
cagr = total ** (1 / years) - 1
vol = ret.std() * np.sqrt(12)
sharpe = ret.mean() * 12 / vol

# monthly
growth = (1 + ret).cumprod()
drawdown = growth / growth.cummax() - 1

'''
print(f"CAGR {cagr:.2%} | Vol {vol:.2%} | Sharpe {sharpe:.2f} | MaxDD {drawdown.min():.2%}")

table = pd.DataFrame({'ret': ret, 'growth': growth, 'drawdown': drawdown})
table.index.name = 'date'
table.to_csv('sector_rotation.csv')
'''

turnover = held.diff().abs().sum(axis=1) / 2 / 5
turnover = turnover.loc["2000-02":]
# print(f"월 평균 회전율 {turnover.mean():.2f}, 1년에 {turnover.mean()*12:.1f}번 전체 교체")

for c in [0, 0.0003, 0.001, 0.005, 0.01]:
    net = ret - turnover * c
    g = (1 + net).cumprod()
    print(f"비용 {c:.2%}  CAGR {g.iloc[-1] ** (12 / len(net)) - 1:.2%}")
    