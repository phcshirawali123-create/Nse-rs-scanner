# NSE RS Scanner Pro V2

Replace the existing GitHub `app.py` with this V2 file and commit. Streamlit Cloud will rebuild automatically.

Features: sector rotation, Top 20 dual-timeframe RS, Top 5 in Leading sectors, RS Rating percentile (relative to scanned universe), 20-bar breakout + 1.5x volume filter, Daily/Weekly views, CSV download and custom universe upload.

CSV format: `Ticker,Stock,Sector` (example `INFY.NS,INFOSYS,NIFTY IT`). The bundled universe is a starter sample, not the full NSE. Upload a current maintained list for broader coverage. Data comes from Yahoo Finance via yfinance and may be delayed or incomplete; not exchange-certified or investment advice.
