# NSE RS Scanner Pro

A Streamlit dashboard for **NSE sector rotation + individual stock relative-strength scanning**, with Daily and Weekly views.

## Run locally
1. Install Python 3.10+.
2. Unzip the project and open a terminal in the folder.
3. Run:
   ```bash
   python -m venv .venv
   # Windows: .venv\\Scripts\\activate
   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   streamlit run app.py
   ```
4. Open the local URL printed by Streamlit (usually http://localhost:8501).

## Included
- NIFTY 50 benchmark
- Sector rotation scatter plot with Leading / Improving / Weakening / Lagging quadrants
- Individual stock RS ranking and filters
- Daily and Weekly timeframes
- CSV download of stock scan
- Optional custom universe upload

## Custom stock universe CSV
Upload a CSV with exactly these required column names (extra columns are ignored):
```csv
Ticker,Stock,Sector
INFY.NS,INFOSYS,NIFTY IT
HDFCBANK.NS,HDFC BANK,NIFTY BANK
```
Yahoo Finance NSE tickers commonly end in `.NS`. Sector values should match the sector index labels used by the dashboard if you want the Sector RS context column populated.

## RS methodology
- RS ratio = instrument adjusted close / NIFTY 50 adjusted close.
- RS Trend = current RS ratio rebased to 100 at the selected lookback start.
- RS Momentum = current RS ratio divided by its value approximately one-quarter of the lookback bars earlier, multiplied by 100.
- Quadrants use 100 as the neutral line on both axes.
- Weekly data uses Friday weekly closes. Lookback is in bars.

## Data limitations
Market data is fetched from Yahoo Finance via `yfinance`, not directly from NSE. Coverage, ticker symbols, adjustments, delays, and availability can vary. This is a research/educational tool, not investment advice or a trade execution system. Validate important data with an exchange or broker source.
