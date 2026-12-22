import pandas as pd
import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent   # Lazy Prices 폴더

# RF (T-bill 월 수익률), trend.py 와 같은 코드
url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip"
ff = pd.read_csv(url, compression='zip', skiprows=3, index_col=0)
ff = ff[ff.index.astype(str).str.strip().str.len() == 6]
ff.index = pd.to_datetime(ff.index.str.strip(), format='%Y%m') + pd.offsets.MonthEnd(0)
rf = ff['RF'].astype(float) / 100

# 보고서에 보일 이름 : output 폴더의 파일 이름
files = {
    'S&P 500': 'SP500_benchmark',
    'Sector Monthly': 'sector_rotation',
    'Sector Yearly': 'sector_rotation_yearly',
    'Trend + Bond': 'trend',
    'Trend + Cash': 'trend_cash',
}

tables = []
for name, file in files.items():
    t = pd.read_csv(ROOT / 'output' / f'{file}.csv', parse_dates=['date'])
    t = t[t['date'] <= '2026-09-30'][['date', 'ret']].copy()  # 모두 같은 기간으로
    t['strategy'] = name                                      # 전략 이름표

    # 초과수익: 같은 달의 RF 를 옆에 붙여서 빼기
    t['rf'] = t['date'].map(rf)
    t['excess'] = t['ret'] - t['rf']

    vol = t['ret'].std() * np.sqrt(12)
    print(f"{name:15} Sharpe(RF=0) {t['ret'].mean()*12/vol:.2f} | Sharpe(초과) {t['excess'].mean()*12/vol:.2f}")

    # 전체 기간(2000~) 기준 누적값과 낙폭. $1에서 시작
    t['growth'] = (1 + t['ret']).cumprod()
    t['drawdown'] = t['growth'] / t['growth'].cummax().clip(lower=1) - 1

    # 2페이지용: 기간을 나눠서 낙폭을 다시 계산
    t['period'] = t['date'].dt.year.map(lambda y: '2000-2013' if y < 2014 else '2014-2026')
    g = (1 + t['ret']).groupby(t['period']).cumprod()
    t['period_drawdown'] = g / g.groupby(t['period']).cummax().clip(lower=1) - 1

    tables.append(t)

pd.concat(tables).to_csv(ROOT / 'output' / 'all_strategies.csv', index=False)
