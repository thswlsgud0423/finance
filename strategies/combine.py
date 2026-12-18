import pandas as pd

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
    t = pd.read_csv(f'output/{file}.csv', parse_dates=['date'])
    t = t[t['date'] <= '2026-09-30'][['date', 'ret']].copy()  # 모두 같은 기간으로
    t['strategy'] = name                                      # 전략 이름표

    # 전체 기간(2000~) 기준 누적값과 낙폭. $1에서 시작
    t['growth'] = (1 + t['ret']).cumprod()
    t['drawdown'] = t['growth'] / t['growth'].cummax().clip(lower=1) - 1

    # 2페이지용: 기간을 나눠서 낙폭을 다시 계산
    t['period'] = t['date'].dt.year.map(lambda y: '2000-2013' if y < 2014 else '2014-2026')
    g = (1 + t['ret']).groupby(t['period']).cumprod()
    t['period_drawdown'] = g / g.groupby(t['period']).cummax().clip(lower=1) - 1

    tables.append(t)

pd.concat(tables).to_csv('output/all_strategies.csv', index=False)
