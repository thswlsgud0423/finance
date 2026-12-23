# S&P 500 벤치마크 → Power BI 가이드

진행 표시: [ ] 안 함 / [x] 끝

## 0단계 준비
- [x] `pip install yfinance pandas numpy`
- [x] Power BI Desktop 설치 (Microsoft Store, 무료, Windows 전용)
- 스크립트 맨 위: `import yfinance as yf`, `import pandas as pd`, `import numpy as np`

## 1단계 데이터 받기 (Python)
- [x] `yf.download("^SP500TR", start="1988-01-01", auto_adjust=True)`  (^SP500TR = 배당 포함 지수)
- [x] `df["Close"]` 로 종가만 (열이 2단이면 `.squeeze()`)
- [x] `.resample("ME").last()` 월말 값 (옛 pandas는 "M")
- [x] `.pct_change()` 월간 수익률
- [x] `.dropna()` 첫 행 NaN 제거
- 확인: `print(ret.head(), ret.tail(), len(ret))` -> 약 440개월

## 2단계 지표 4개
- [x] CAGR = `(1+ret).prod() ** (12/len(ret)) - 1`
- [x] 변동성 = `ret.std() * np.sqrt(12)`
- [x] Sharpe = `ret.mean()*12 / 변동성` (무위험이자율 0으로 시작)
- [x] 최대낙폭 = 3단계의 drawdown.min()
- 참고: 옛 결과 연 10.9%, Sharpe 0.61, 낙폭 -51% (기간이 달라 약간 다를 수 있음)

## 3단계 Power BI용 CSV
- [x] `growth = (1 + ret).cumprod()`
- [x] `drawdown = growth / growth.cummax() - 1`
- [x] `pd.DataFrame({...})` -> `.reset_index()` -> `.to_csv("sp500_benchmark.csv", index=False)`
- 열: date, ret, growth, drawdown

## 4단계 Power BI
- [x] 홈 -> 데이터 가져오기 -> 텍스트/CSV -> 변환 데이터 (date=날짜, 나머지=10진수) -> 닫기 및 적용
- [x] DAX 측정값 (새 열이 아니라 측정값):
  - `Max Drawdown = MIN(sp500[drawdown])`
  - `Ending Growth = CALCULATE(MAX(sp500[growth]), sp500[date] = MAX(sp500[date]))`
  - `CAGR = POWER(PRODUCTX(sp500, 1 + sp500[ret]), 12 / COUNTROWS(sp500)) - 1`  (기간 필터에도 맞음)
  - 주의: growth, drawdown 열은 2000년 기준이라 기간을 필터해도 다시 계산되지 않음
  - `Volatility = STDEV.S(sp500[ret]) * SQRT(12)`  (pandas의 std와 같은 방식)
  - `Sharpe = DIVIDE(AVERAGE(sp500[ret]) * 12, [Volatility])`
- [x] 카드 4개, 꺾은선(date, growth), 영역형(date, drawdown), date 슬라이서

## 다음
벤치마크가 끝나면 첫 전략(섹터 로테이션) 하나를 같은 열 구조로 만들어 겹쳐 본다.

---

# 5단계 현실 보정: 지금까지 결과는 너무 단순하게 계산됨

지금 숫자에 빠진 것 세 가지. 하나씩 고치고 숫자가 어떻게 바뀌는지 본다.

## 5-1 현금도 이자를 받는다 (무위험이자율 RF)
- 문제: Trend + Cash 에서 현금 달의 수익률이 0. 실제로는 단기 국채(T-bill) 이자를 받음 (2000년 이후 평균 연 약 1.9%)
- [x] RF 받기: Ken French `F-F_Research_Data_Factors_CSV.zip` (섹터 데이터와 같은 사이트, 같은 방식)
  - `pd.read_csv(url, compression='zip', skiprows=3, index_col=0)`
  - 아래쪽에 연간 표가 붙어 있음 -> 날짜가 6자리(YYYYMM)인 행만 남기기
  - 날짜를 월말로 바꾸는 건 sector_rotation.py 와 똑같이, `RF / 100`
- [x] trend.py: `ret_cash = stock_ret.where(hold_stock == True, rf)`  (0 대신 rf)
- 확인: Trend + Cash CAGR 약 7.9% -> 8.4%, 최대낙폭은 거의 그대로 (약 -22%)

## 5-2 Sharpe 는 "초과" 수익으로
- 정의: Sharpe = (수익률 - RF) 의 평균 * 12 / 변동성
- 이유: 아무 위험 없이도 RF 는 받을 수 있으니, 위험을 진 대가는 그 위의 부분뿐
- [x] 모든 스크립트에서 `excess = ret - rf.reindex(ret.index)` 후 Sharpe 다시 계산 (combine.py 한 곳에서 함, all_strategies.csv 에 rf, excess 열)
- 확인 (2000-02 ~ 2026-09):

| 전략 | RF=0 | RF 빼고 |
|---|---|---|
| S&P 500 | 0.62 | 0.50 |
| Sector Monthly | 0.72 | 0.64 |
| Sector Yearly | 0.59 | 0.50 |
| Trend + Bond | 0.86 | 0.70 |
| Trend + Cash (현금 0) | 0.80 | 0.62 |
| Trend + Cash (현금 RF, 5-1 후) | | 약 0.67 |

- 질문: 순위가 바뀌었나? 왜 모두 비슷한 만큼 내려가나?

## 5-3 거래비용
- 문제: Sector Monthly 는 매달 5개 중 일부를 바꿈. 바꿀 때마다 수수료 + 호가 차이가 듦
- [x] 회전율(turnover) = 이번 달에 바꾼 비중. `held.diff().abs().sum(axis=1) / 2 / 5`
  - 예: 5개 중 1개 교체 -> 0.2
- [x] 비용 차감: `ret_net = ret - turnover * cost`  (cost = 0.001 = 0.1% 로 시작, 0.005 도 해보기)
- 확인: 월 평균 회전율 약 0.28 (연 3.3번 전체를 갈아치우는 셈)
- [ ] Sector Yearly, Trend 도 같은 방법 (Trend 는 끝: 0.03% 8.17%, 0.1% 8.06%, 0.5% 7.45%, 1% 6.69% / Trend 주식<->국채 바꾼 달만 회전율 1)
- 질문: 비용이 얼마일 때 Sector Monthly 가 S&P 500 보다 못해지나? (손익분기 비용)

## 5-4 Power BI 에 반영
- [ ] combine.py 에 `ret_net`, `excess` 열 추가 -> Sharpe 측정값을 excess 기준으로 바꾸기
- [ ] 비용 슬라이더: 모델링 -> 새 매개 변수 (0% ~ 0.5%) 로 비용을 바꿔 가며 보기

## 다음
6단계: Lazy Prices 본론 (SEC 10-K 텍스트가 작년과 얼마나 달라졌나 -> 수익률)

---

# 번외: SCHD 반반 (배당은 S&P 500 으로) vs S&P 500 100%

파일: `strategies/schd_mix.py` (TODO 자리를 채우기). 실행은 `Lazy Prices` 폴더에서 `python strategies/schd_mix.py`

## 0 질문과 가정
- 질문: 처음에 SCHD 50% + S&P 500 50% 를 사고, SCHD 에서 나오는 배당을 전부 S&P 500 에 넣으면, 처음부터 S&P 500 100% 보다 나을까?
- 시작 2011-11 말 (SCHD 상장이 2011-10-20 이라 그 전 데이터가 없음), $10,000
- 리밸런싱 없음: 한 번 사고 그대로. 세금·수수료 없음
- S&P 500 은 `^SP500TR` 대신 **SPY**: 실제로 사고 배당을 받는 ETF 라서
- SPY 자신의 배당은 SPY 에 재투자 (두 경우 똑같이) -> 그래서 SPY 는 배당 포함 가격을 쓴다

## 1 데이터 세 가지
- [x] `schd_price = yf.download("SCHD", start="2011-10-01", auto_adjust=False)['Close'].squeeze()`
  - 왜 False: True 면 배당이 SCHD 에 다시 들어간 것처럼 계산된 가격. 우리는 배당을 **빼서 SPY 로 옮기니까** 배당이 안 들어간 가격이 필요
- [x] `schd_div = yf.Ticker("SCHD").dividends` -> 날짜별 주당 배당금 (분기마다 한 번)
  - 날짜에 시간대(뉴욕)가 붙어 있어 가격과 안 맞음 -> `schd_div.index = schd_div.index.tz_localize(None)`
- [x] `spy`: 위와 같은데 `"SPY"`, `auto_adjust=True` (배당 재투자 포함)
- 확인 (주식 분할): SCHD 는 2024-10 에 1주를 3주로 나눔. 가격과 배당이 둘 다 분할 기준으로 맞춰져 있어야 함
  - `print(schd_price.loc["2024-10-08":"2024-10-14"])` -> 약 28 (84 면 안 맞춰진 것)
  - `print(schd_div.loc["2024"])` -> 한 번에 약 0.25 ~ 0.27
  - 배당률: `schd_div.loc["2023"].sum() / schd_price.loc["2023"].mean()` -> 약 3.6%

## 2 월말로 맞추기
- [x] 가격 두 개: `.resample('ME').last().iloc[:-1]` (지금까지와 같음, `iloc[:-1]` 은 안 끝난 이번 달 빼기)
- [x] 배당: `.resample('ME').sum()` -> 그달에 받은 배당 합계 (가격은 마지막 값, 배당은 합계인 이유를 생각해 보기)
- [x] `.reindex(price_m.index, fill_value=0)` -> 배당 없는 달도 줄을 만들고 0 (안 하면 1년에 4줄뿐이라 가격과 안 맞음)
- [x] 셋 다 `.loc["2011-11":]`
- 확인: 첫 날짜 2011-11-30, 약 181개월 (2026-11 까지)

## 3 반반 포트폴리오 (핵심)
기억할 것은 숫자 두 개뿐: **SCHD 몇 주, SPY 몇 주**. 평가액은 매달 주 수 × 가격.
- [x] 처음: `schd_shares = 5000 / schd_price_m.iloc[0]`, `spy_shares = 5000 / spy_m.iloc[0]`
- [x] `values = [10000]` (첫 달 평가액)
- [x] `for t in range(1, len(spy_m)):` 안에서 매달
  1. 배당 현금 = SCHD 주 수 × 그달 주당 배당 (`schd_div_m.iloc[t]`)
  2. 그 현금으로 SPY 를 더 삼: `spy_shares += 현금 / spy_m.iloc[t]`
  3. 평가액 = SCHD 주 수 × SCHD 가격 + SPY 주 수 × SPY 가격 -> `values.append(...)`
- [x] `mix = pd.Series(values, index=spy_m.index)`
- 왜 SCHD 주 수는 안 바뀌나: 배당을 SCHD 에 다시 넣지 않으니까
- 왜 for 문: 이번 달 SPY 주 수가 지난달 주 수에 달려 있어서 한 줄로 쓰기 어렵다 (쓸 수는 있지만 for 가 읽기 쉬움)

## 4 S&P 500 100%
- [x] `spy100 = 10000 * spy_m / spy_m.iloc[0]` (가격이 몇 배 됐나 × 10000)

## 5 지표
- [x] 평가액을 수익률로: `ret = mix.pct_change().dropna()` (spy100 도 똑같이)
- [x] 그다음은 지금까지와 같은 공식: CAGR, 변동성, 최대낙폭 (Sharpe 는 선택, trend.py 의 rf 쓰기)
- [x] 마지막 평가액도 출력: `mix.iloc[-1]`
- 확인 (2011-11 ~ 2026-11, 실행 날짜에 따라 조금 다름)

| | 마지막 평가액 | CAGR | 변동성 | 최대낙폭 |
|---|---|---|---|---|
| SCHD 반반 + 배당 SPY 로 | 약 $71,800 | 약 14.0% | 약 13.3% | 약 -21% |
| S&P 500 100% | 약 $76,100 | 약 14.5% | 약 13.9% | 약 -24% |

## 6 CSV
- [x] `pd.DataFrame({'mix': mix, 'spy': spy100})`, 인덱스 이름 `date` -> `output/schd_mix.csv`
- [ ] Power BI: 꺾은선 하나에 mix, spy 두 줄 (나중에)

## 질문
1. 반반이 수익은 낮고 낙폭은 작다. 왜? (SCHD 는 어떤 회사들을 담나, 2012~2026 에 무엇이 많이 올랐나)
2. 끝에 가면 반반 포트폴리오에서 SCHD 비중은 몇 %? (`schd_shares * schd_price_m.iloc[-1] / mix.iloc[-1]`) 리밸런싱 없이 배당을 계속 옮기면 결국 무엇과 비슷해지나?
3. 배당을 **어디에** 넣느냐가 차이를 만드나? 비교: 반반인데 배당은 각자 자기에게 재투자 (SCHD 도 `auto_adjust=True`, 그러면 for 문 없이 4단계처럼 두 줄)
4. 세금: 한국 투자자는 미국 배당에서 15% 를 떼임. 배당 현금에 `* 0.85` 를 하면? 그런데 SPY 쪽 배당은 `auto_adjust=True` 안에 세전으로 들어가 있다. 공정한 비교인가?
5. (확장) 매년 12월 말에 다시 50:50 으로 맞추면?

---

# 6단계 Lazy Prices 본론

논문: Cohen, Malloy, Nguyen (2020) "Lazy Prices", Journal of Finance
주장: 10-K 를 작년과 많이 바꾼 회사는 그 뒤 주가가 나쁘다 (투자자가 바뀐 걸 늦게 알아채서)
파일: `Lazy_Prices.py`. 설치할 것 없음 (requests, bs4, sklearn 이미 있음)

## 6-1 회사 하나: Apple 10-K 두 해 비교
- [ ] ① 공시 목록 받기: `https://data.sec.gov/submissions/CIK0000320193.json` (CIK = SEC 회사 번호, 10자리로 0 채움)
  - SEC 규칙: `headers={"User-Agent": "이름 이메일"}` 필수 (본인 것), 1초에 10번 이하
  - `pd.DataFrame(j['filings']['recent'])` -> `form == '10-K'` 만
  - 확인: 맨 위가 2026-11-03, `aapl-20260926.htm`
- [ ] ② 보고서 받기: `https://www.sec.gov/Archives/edgar/data/{cik}/{accessionNumber 에서 - 뺀 것}/{primaryDocument}`
  - `BeautifulSoup(html, 'html.parser').get_text(" ")` -> 글만
  - 확인: 2026년 약 3만 6천 단어, 2025년 약 3만 2천 단어
- [ ] ③ 유사도: `CountVectorizer().fit_transform([올해, 작년])` -> `cosine_similarity`
  - 확인: 2026 vs 2025 약 0.989, 2025 vs 2024 약 0.988
- 질문: 거의 1 인데, 이 숫자로 회사끼리 차이를 볼 수 있을까? 어떤 단어들이 숫자를 1 에 가깝게 만드나?

## 6-2 (다음) 여러 해, 여러 회사 -> 유사도 표
## 6-3 (다음) 유사도 5그룹 -> 수익률 비교
