'''
SCHD 50% + S&P 500 50% (배당금은 전부 S&P 500 에 넣기)  vs  S&P 500 100%

- 시작: 2011-11 말, $10,000
- 리밸런싱 없음, 세금·수수료 없음 (나중에 바꿔 보기)
- S&P 500 은 SPY 로 (배당을 따로 받아야 해서 지수가 아니라 ETF)
- 따라 하는 법: GUIDE.md 의 "번외: SCHD 반반" 을 한 단계씩
'''

import yfinance as yf
import pandas as pd
import numpy as np

url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_CSV.zip"

# data loading
schd_price = yf.download("SCHD", start="2011-11-01", auto_adjust=False)['Close'].squeeze()
schd_div = yf.Ticker("SCHD").dividends
spy = yf.download("SPY", start="2011-11-01", auto_adjust=False)['Close'].squeeze()

# 2단계 월말로 맞추기
schd_price_m = schd_price.resample('ME').last().iloc[:-1]
spy_m = spy.resample('ME').last().iloc[:-1]

schd_div_m = schd_div.resample('ME').sum().reindex(schd_price_m.index, fill_value=0)
schd_

# TODO 배당: 달마다 합계, 배당 없는 달은 0
# TODO 셋 다 "2011-11" 부터


# 3단계 반반 포트폴리오 (매달 한 줄씩)
# TODO 처음: 5000 달러씩 사서 몇 주(몇 단위)인지
# TODO 매달: SCHD 배당 현금 -> SPY 를 더 삼 -> 그달 평가액 기록


# 4단계 S&P 500 100%
# TODO 10000 달러를 처음에 SPY 에 넣고 그대로


# 5단계 지표 (CAGR, 변동성, 최대낙폭)
# TODO 평가액 -> 월 수익률 -> 이전 스크립트와 같은 공식


# 6단계 CSV (Power BI 용)
# TODO output/schd_mix.csv  열: date, mix, spy
