import pandas as pd
import numpy as np


url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_CSV.zip"
ind = pd.read_csv(url, compression='zip', skiprows=11, nrows=1203, index_col=0)
ind.to_csv('49_Industry_Portfolios.csv')


ind = ind.replace([-99.99, -999], np.nan)
ind = ind / 100
ind.index = pd.to_datetime(ind.index.astype(str), format='%Y%m') + pd.offsets.MonthEnd(0)
ind.columns = ind.columns.str.strip()

past12 = np.log1p(ind).rolling(12).sum()
rank = past12.rank(axis=1, ascending=False, method='first')
pick = rank[rank <= 5].notna().astype(int)

# 12월만 봄
yearly = pick[pick.index.month == 12]

# 월간: held = pick.shift(1)  -> 매달 새 선택을 다음 달에 보유
# 연간: 12월 선택을 다음 12월까지 반복해서 채운(ffill) 뒤, 한 달 밀어 1월부터 보유
held = yearly.reindex(pick.index, method='ffill').shift(1)

ret = (ind * held).sum(axis=1) / 5
ret = ret.loc["2000-02":]

total = (1 + ret).prod()
years = len(ret) / 12
cagr = total ** (1 / years) - 1
vol = ret.std() * np.sqrt(12)
sharpe = ret.mean() * 12 / vol
growth = (1 + ret).cumprod()
drawdown = growth / growth.cummax() - 1

print(f"CAGR {cagr:.2%} | Vol {vol:.2%} | Sharpe {sharpe:.2f} | MaxDD {drawdown.min():.2%}")

table = pd.DataFrame({'ret': ret, 'growth': growth, 'drawdown': drawdown})
table.index.name = 'date'
table.to_csv('output/sector_rotation_yearly.csv')