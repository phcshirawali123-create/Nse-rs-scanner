import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
import plotly.express as px
import requests
import io
from datetime import date, datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="NSE RS Scanner Pro V5", page_icon="📈", layout="wide")

st.markdown("""<style>
.block-container {padding-top:1.1rem;padding-bottom:2rem;max-width:1500px;}
[data-testid="stMetric"] {background:rgba(128,128,128,.09);padding:10px 12px;border-radius:10px;border:1px solid rgba(128,128,128,.18);}
[data-testid="stDataFrame"] {border:1px solid rgba(128,128,128,.18);border-radius:9px;}
.quad-card {padding:13px 14px;border-radius:11px;min-height:128px;margin-bottom:10px;border:1px solid rgba(128,128,128,.18);}
.quad-card h4 {margin:0 0 8px 0;font-size:1rem;}
.quad-card .count {font-size:1.8rem;font-weight:750;line-height:1.2;margin-bottom:7px;}
.quad-card .members {font-size:.88rem;line-height:1.6;overflow-wrap:anywhere;}
@media(max-width:700px){.block-container{padding-left:.65rem;padding-right:.65rem}.quad-card{min-height:115px;padding:10px}}
</style>""", unsafe_allow_html=True)

st.title("📈 NSE RS Scanner Pro V5")
st.caption("NSE Mainboard EQ universe • NIFTY 50 benchmark • Daily + Weekly RS Rotation • Cached data")

BENCH = "^NSEI"
SECTORS = {
    "NIFTY AUTO": "^CNXAUTO",
    "NIFTY BANK": "^NSEBANK",
    "NIFTY FINANCIAL SERVICES": "^CNXFINANCE",
    "NIFTY FMCG": "^CNXFMCG",
    "NIFTY IT": "^CNXIT",
    "NIFTY MEDIA": "^CNXMEDIA",
    "NIFTY METAL": "^CNXMETAL",
    "NIFTY PHARMA": "^CNXPHARMA",
    "NIFTY REALTY": "^CNXREALTY",
    "NIFTY PSU BANK": "^CNXPSUBANK",
    "NIFTY ENERGY": "^CNXENERGY",
    "NIFTY INFRA": "^CNXINFRA",
    "NIFTY COMMODITIES": "^CNXCOMMODITIES",
    "NIFTY CONSUMER DURABLES": "^CNXCONSUMER",
    "NIFTY OIL & GAS": "^CNXOILGAS",
}
NSE_MAIN = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
NSE_SME = "https://nsearchives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv"
HEAD = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36",
    "Accept": "text/csv,*/*",
}

# This is a partial, manually maintained sector mapping, not the complete NSE index constituent list.
SECTOR_MAP = {
    "RELIANCE":"NIFTY ENERGY","ONGC":"NIFTY ENERGY","IOC":"NIFTY ENERGY","NTPC":"NIFTY ENERGY","POWERGRID":"NIFTY ENERGY","COALINDIA":"NIFTY ENERGY","BPCL":"NIFTY ENERGY",
    "HDFCBANK":"NIFTY BANK","ICICIBANK":"NIFTY BANK","SBIN":"NIFTY BANK","AXISBANK":"NIFTY BANK","KOTAKBANK":"NIFTY BANK","INDUSINDBK":"NIFTY BANK","BANKBARODA":"NIFTY PSU BANK","PNB":"NIFTY PSU BANK","CANBK":"NIFTY PSU BANK",
    "BAJFINANCE":"NIFTY FINANCIAL SERVICES","BAJAJFINSV":"NIFTY FINANCIAL SERVICES","SHRIRAMFIN":"NIFTY FINANCIAL SERVICES",
    "INFY":"NIFTY IT","TCS":"NIFTY IT","HCLTECH":"NIFTY IT","WIPRO":"NIFTY IT","TECHM":"NIFTY IT","LTIM":"NIFTY IT",
    "ITC":"NIFTY FMCG","HINDUNILVR":"NIFTY FMCG","NESTLEIND":"NIFTY FMCG","BRITANNIA":"NIFTY FMCG","DABUR":"NIFTY FMCG","TATACONSUM":"NIFTY FMCG",
    "SUNPHARMA":"NIFTY PHARMA","DRREDDY":"NIFTY PHARMA","CIPLA":"NIFTY PHARMA","DIVISLAB":"NIFTY PHARMA","APOLLOHOSP":"NIFTY PHARMA",
    "TATASTEEL":"NIFTY METAL","HINDALCO":"NIFTY METAL","JSWSTEEL":"NIFTY METAL","VEDL":"NIFTY METAL",
    "ULTRACEMCO":"NIFTY INFRA","LT":"NIFTY INFRA","ADANIPORTS":"NIFTY INFRA",
    "MARUTI":"NIFTY AUTO","M&M":"NIFTY AUTO","TATAMOTORS":"NIFTY AUTO","EICHERMOT":"NIFTY AUTO","BAJAJ-AUTO":"NIFTY AUTO",
    "DLF":"NIFTY REALTY","GODREJPROP":"NIFTY REALTY",
}

@st.cache_data(ttl=86400, show_spinner=False)
def load_universe():
    session = requests.Session()
    session.headers.update(HEAD)
    session.get("https://www.nseindia.com", timeout=15)
    response = session.get(NSE_MAIN, timeout=30)
    response.raise_for_status()
    main = pd.read_csv(io.BytesIO(response.content))
    main.columns = [str(c).strip().upper() for c in main.columns]

    if not {"SERIES", "SYMBOL"}.issubset(main.columns):
        raise ValueError("NSE equity CSV is missing SERIES or SYMBOL columns.")

    # NSE mainboard EQ series; separately remove symbols found in the NSE SME list if available.
    main = main[main["SERIES"].astype(str).str.upper().eq("EQ")].copy()
    main["SYMBOL"] = main["SYMBOL"].astype(str).str.strip()
    main["Stock"] = main.get("NAME OF COMPANY", main["SYMBOL"]).astype(str).str.strip()

    sme_symbols = set()
    try:
        sme_response = session.get(NSE_SME, timeout=20)
        sme_response.raise_for_status()
        sme = pd.read_csv(io.BytesIO(sme_response.content))
        sme.columns = [str(c).strip().upper() for c in sme.columns]
        if "SYMBOL" in sme.columns:
            sme_symbols = set(sme["SYMBOL"].astype(str).str.strip())
    except Exception:
        pass

    if sme_symbols:
        main = main[~main["SYMBOL"].isin(sme_symbols)].copy()

    # Name-based filter for common exchange-traded funds and fund units.
    # NSE's equity master does not provide a universal instrument-type flag here.
    excluded = r"(?i)(\bETF\b|EXCHANGE\s*TRADED\s*FUND|MUTUAL\s*FUND|\bBEES\b|GILT\s*FUND|LIQUID\s*FUND)"
    keep = ~(
        main["SYMBOL"].str.contains(excluded, regex=True, na=False)
        | main["Stock"].str.contains(excluded, regex=True, na=False)
    )
    main = main.loc[keep].copy()
    main["Ticker"] = main["SYMBOL"] + ".NS"
    main["Sector"] = main["SYMBOL"].map(SECTOR_MAP).fillna("Unmapped")
    main["BOARD"] = "MAIN"
    return main[["SYMBOL", "Ticker", "Stock", "Sector", "BOARD"]].drop_duplicates("Ticker").reset_index(drop=True)

@st.cache_data(ttl=43200, show_spinner=False)
def fetch_prices(tickers, period, refresh_slot):
    close_frames, volume_frames, failed_batches = [], [], []
    for start in range(0, len(tickers), 80):
        chunk = tickers[start:start + 80]
        try:
            raw = yf.download(
                chunk, period=period, auto_adjust=True, progress=False,
                threads=True, group_by="column"
            )
            if raw.empty:
                failed_batches.extend(chunk)
                continue
            if isinstance(raw.columns, pd.MultiIndex):
                close = raw["Close"] if "Close" in raw.columns.get_level_values(0) else pd.DataFrame()
                volume = raw["Volume"] if "Volume" in raw.columns.get_level_values(0) else pd.DataFrame()
            else:
                close = raw[["Close"]].copy() if "Close" in raw.columns else pd.DataFrame()
                volume = raw[["Volume"]].copy() if "Volume" in raw.columns else pd.DataFrame()
                if len(chunk) == 1 and not close.empty:
                    close.columns = [chunk[0]]
                    volume.columns = [chunk[0]] if not volume.empty else []
            if not close.empty:
                close_frames.append(close)
            if not volume.empty:
                volume_frames.append(volume)
        except Exception:
            failed_batches.extend(chunk)

    if not close_frames:
        return pd.DataFrame(), pd.DataFrame(), sorted(set(failed_batches))

    closes = pd.concat(close_frames, axis=1)
    volumes = pd.concat(volume_frames, axis=1) if volume_frames else pd.DataFrame()
    closes = closes.loc[:, ~closes.columns.duplicated()].sort_index()
    volumes = volumes.loc[:, ~volumes.columns.duplicated()].sort_index() if not volumes.empty else volumes
    return closes, volumes, sorted(set(failed_batches))

def resample(frame, timeframe):
    if frame.empty:
        return frame
    return frame.resample("W-FRI").last().dropna(how="all") if timeframe == "Weekly" else frame

def score(close, volume, look):
    """
    Transparent RRG-style approximation:
    RS Ratio = (stock / benchmark) divided by its lookback moving average, x 100.
    RS Momentum = current RS Ratio / RS Ratio momentum-lookback bars ago, x 100.
    100 is the neutral axis for both measures. This is not StockMojo's proprietary formula.
    """
    if close.empty or BENCH not in close:
        return pd.DataFrame()

    benchmark = close[BENCH].dropna()
    rows = []
    momentum_lookback = max(5, look // 4)

    for ticker in close.columns:
        if ticker == BENCH:
            continue
        if ticker not in close:
            continue

        pair = pd.concat(
            [close[ticker].rename("stock"), benchmark.rename("benchmark")], axis=1
        ).dropna()
        if len(pair) < look + momentum_lookback + 2:
            continue

        relative_line = pair["stock"] / pair["benchmark"]
        rs_ratio_series = (relative_line / relative_line.rolling(look).mean()) * 100
        rs_momentum_series = (rs_ratio_series / rs_ratio_series.shift(momentum_lookback)) * 100

        rs_ratio = rs_ratio_series.iloc[-1]
        rs_momentum = rs_momentum_series.iloc[-1]
        if not np.isfinite(rs_ratio) or not np.isfinite(rs_momentum):
            continue

        price_series = close[ticker].dropna()
        previous_bars = price_series.iloc[-21:-1]
        volume_series = volume[ticker].dropna() if ticker in volume else pd.Series(dtype=float)
        volume_avg = volume_series.iloc[-21:-1].mean() if len(volume_series) >= 21 else np.nan
        volume_multiple = (
            float(volume_series.iloc[-1] / volume_avg)
            if len(volume_series) >= 21 and pd.notna(volume_avg) and volume_avg > 0
            else np.nan
        )

        rows.append({
            "Ticker": ticker,
            "RS Trend": float(rs_ratio),
            "RS Momentum": float(rs_momentum),
            "20-bar Breakout": bool(len(previous_bars) > 0 and price_series.iloc[-1] > previous_bars.max()),
            "Volume x Avg": volume_multiple,
        })

    result = pd.DataFrame(rows)
    if result.empty:
        return result

    result["RS Rating"] = (result["RS Trend"].rank(pct=True) * 100).round(1)
    result["RS Rank"] = result["RS Trend"].rank(ascending=False, method="min").astype(int)
    result["Quadrant"] = np.select(
        [
            (result["RS Trend"] >= 100) & (result["RS Momentum"] >= 100),
            (result["RS Trend"] < 100) & (result["RS Momentum"] >= 100),
            (result["RS Trend"] >= 100) & (result["RS Momentum"] < 100),
        ],
        ["Leading", "Improving", "Weakening"],
        default="Lagging",
    )
    result["Breakout + Volume"] = result["20-bar Breakout"] & (result["Volume x Avg"] >= 1.5)
    return result

with st.sidebar:
    st.header("Scanner controls")
    timeframe = st.radio("Sector view timeframe", ["Daily", "Weekly"], horizontal=True)
    history = st.selectbox("Price history", ["2y", "3y", "5y"], index=1)
    lookback = st.selectbox("RS lookback bars", [20, 40, 60, 90], index=1)
    min_price = st.number_input("Minimum last price (₹)", min_value=0.0, value=0.0, step=5.0)
    min_avg_volume = st.number_input("Minimum average daily volume (shares)", min_value=0, value=0, step=10000)

    now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))
    after_close = now_ist.hour > 16 or (now_ist.hour == 16 and now_ist.minute >= 15)
    refresh_slot = now_ist.strftime("%Y-%m-%d") + ("-post-close" if after_close else "-pre-close")
    st.caption("Cache: prices 12 hours; NSE universe 24 hours.")
    st.caption("Streamlit Cloud refreshes on app visit/reload; it does not guarantee an unattended daily background refresh.")
    if st.button("🔄 Refresh all data now", use_container_width=True):
        fetch_prices.clear()
        load_universe.clear()
        st.rerun()

try:
    with st.spinner("Loading NSE equity universe…"):
        universe = load_universe()
except Exception as error:
    st.error(f"Could not retrieve the NSE equity list: {error}")
    upload = st.file_uploader("Upload NSE equity list CSV", type=["csv"])
    if upload is not None:
        uploaded = pd.read_csv(upload)
        uploaded.columns = [str(c).strip().upper() for c in uploaded.columns]
        if "SYMBOL" not in uploaded.columns:
            st.error("CSV must contain a SYMBOL column.")
            st.stop()
        names = uploaded["NAME OF COMPANY"] if "NAME OF COMPANY" in uploaded.columns else uploaded["SYMBOL"]
        universe = pd.DataFrame({
            "SYMBOL": uploaded["SYMBOL"].astype(str).str.strip(),
            "Ticker": uploaded["SYMBOL"].astype(str).str.strip() + ".NS",
            "Stock": names.astype(str),
            "Sector": uploaded["SYMBOL"].astype(str).map(SECTOR_MAP).fillna("Unmapped"),
            "BOARD": "MAIN",
        })
    else:
        st.stop()

st.info(f"Universe loaded: {len(universe):,} NSE EQ symbols. SME symbols are removed when the NSE SME list is reachable; common ETF/fund names are filtered.")
all_tickers = list(dict.fromkeys([BENCH] + list(SECTORS.values()) + universe["Ticker"].tolist()))

with st.spinner(f"Downloading price history for {len(universe):,} stocks (12-hour cache)…"):
    daily_close, daily_volume, failed_batches = fetch_prices(all_tickers, history, refresh_slot)

if daily_close.empty or BENCH not in daily_close:
    st.error("Benchmark/index download failed. Yahoo Finance may be unavailable or rate-limiting. Try Refresh later.")
    st.stop()

missing_tickers = [ticker for ticker in all_tickers if ticker not in daily_close.columns]
failed_tickers = sorted(set(failed_batches + missing_tickers))

def build_timeframe(tf):
    close_tf = resample(daily_close, tf)
    volume_tf = resample(daily_volume, tf)

    sector_tickers = [ticker for ticker in [BENCH] + list(SECTORS.values()) if ticker in close_tf.columns]
    sector_volume_tickers = [ticker for ticker in SECTORS.values() if ticker in volume_tf.columns]
    sector_scores = score(close_tf[sector_tickers], volume_tf[sector_volume_tickers], lookback) if len(sector_tickers) > 1 else pd.DataFrame()
    if not sector_scores.empty:
        reverse_sector_map = {ticker: name for name, ticker in SECTORS.items()}
        sector_scores["Sector"] = sector_scores["Ticker"].map(reverse_sector_map)

    stock_tickers = [ticker for ticker in [BENCH] + universe["Ticker"].tolist() if ticker in close_tf.columns]
    stock_volume_tickers = [ticker for ticker in universe["Ticker"].tolist() if ticker in volume_tf.columns]
    stock_scores = score(close_tf[stock_tickers], volume_tf[stock_volume_tickers], lookback) if len(stock_tickers) > 1 else pd.DataFrame()
    if not stock_scores.empty:
        stock_scores = stock_scores.merge(
            universe[["Ticker", "Stock", "Sector", "SYMBOL"]], on="Ticker", how="left"
        )
    return sector_scores, stock_scores

sector_view, stock_view = build_timeframe(timeframe)
sector_daily, stocks_daily = build_timeframe("Daily")
sector_weekly, stocks_weekly = build_timeframe("Weekly")

# Use each ticker's latest available close rather than requiring a value on the market-wide last date.
latest_close = daily_close.ffill().iloc[-1]
average_volume = daily_volume.tail(20).mean() if not daily_volume.empty else pd.Series(dtype=float)

for stock_frame in (stock_view, stocks_daily, stocks_weekly):
    if not stock_frame.empty:
        stock_frame["Last Price"] = stock_frame["Ticker"].map(latest_close)
        stock_frame["Avg Volume 20D"] = stock_frame["Ticker"].map(average_volume)
        stock_frame["Avg Turnover ₹"] = stock_frame["Last Price"] * stock_frame["Avg Volume 20D"]
        stock_frame["Sector"] = stock_frame["Sector"].fillna("Unmapped")
        stock_frame.drop(
            stock_frame[
                (stock_frame["Last Price"] < min_price)
                | (stock_frame["Avg Volume 20D"] < min_avg_volume)
            ].index,
            inplace=True,
        )

tabs = st.tabs([
    "Sector Rotation", "All Stocks RS", "Top 20", "Sector Top 5",
    "Breakout + Volume", "Data Diagnostics", "Methodology"
])

with tabs[0]:
    st.subheader(f"Sector Rotation — {timeframe}")
    if not sector_view.empty:
        chart = px.scatter(
            sector_view, x="RS Trend", y="RS Momentum", text="Sector", color="Quadrant",
            color_discrete_map={
                "Leading": "#16a34a", "Improving": "#2563eb",
                "Weakening": "#d97706", "Lagging": "#dc2626",
            },
        )
        chart.add_hline(y=100, line_dash="dash")
        chart.add_vline(x=100, line_dash="dash")
        chart.update_traces(textposition="top center")
        chart.update_layout(height=520)
        st.plotly_chart(chart, use_container_width=True)

        quadrant_specs = [
            ("Improving", "#2563eb", "#eaf2ff"),
            ("Leading", "#16a34a", "#e8f7ee"),
            ("Lagging", "#dc2626", "#ffeded"),
            ("Weakening", "#d97706", "#fff4df"),
        ]
        for row_specs in (quadrant_specs[:2], quadrant_specs[2:]):
            columns = st.columns(2)
            for column, (quadrant, color, background) in zip(columns, row_specs):
                members = sector_view.loc[
                    sector_view["Quadrant"] == quadrant, "Sector"
                ].dropna().astype(str).sort_values().tolist()
                member_text = " · ".join(members) if members else "No sectors in this quadrant"
                with column:
                    card = (
                        f"<div class='quad-card' style='background:{background};color:#172033;"
                        f"border-left:5px solid {color}'><h4 style='color:{color}'>{quadrant}</h4>"
                        f"<div class='count'>{len(members)}</div>"
                        f"<div class='members'>{member_text}</div></div>"
                    )
                    st.markdown(card, unsafe_allow_html=True)

        st.subheader("Sector RS Ranking")
        st.dataframe(
            sector_view.sort_values("RS Trend", ascending=False),
            use_container_width=True, hide_index=True,
        )
    else:
        st.warning("No sector index has enough usable history for the selected lookback. Check Data Diagnostics or reduce the lookback.")

with tabs[1]:
    st.subheader("NSE Mainboard EQ Stocks — RS Ranking")
    if not stock_view.empty:
        st.caption(f"Successfully scored: {len(stock_view):,} • Failed/missing tickers: {len(failed_tickers):,}")
        selected_quadrants = st.multiselect(
            "Quadrant",
            ["Leading", "Improving", "Weakening", "Lagging"],
            default=["Leading", "Improving", "Weakening", "Lagging"],
        )
        available_sectors = sorted(stock_view["Sector"].dropna().unique())
        selected_sectors = st.multiselect("Sector filter", available_sectors)
        output = stock_view[stock_view["Quadrant"].isin(selected_quadrants)]
        if selected_sectors:
            output = output[output["Sector"].isin(selected_sectors)]
        st.dataframe(
            output.sort_values("RS Trend", ascending=False),
            use_container_width=True, hide_index=True,
        )
        st.download_button(
            "Download filtered stocks CSV", output.to_csv(index=False).encode("utf-8"),
            "nse_all_rs.csv", "text/csv",
        )
    else:
        st.warning("No stocks could be scored. Try a longer history or a shorter RS lookback.")

with tabs[2]:
    st.subheader("Top 20 — Daily + Weekly confirmation")
    if not stocks_daily.empty and not stocks_weekly.empty:
        daily_part = stocks_daily[
            ["Ticker", "RS Trend", "RS Momentum", "RS Rating"]
        ].rename(columns={
            "RS Trend": "Daily RS Ratio",
            "RS Momentum": "Daily RS Momentum",
            "RS Rating": "Daily Rating",
        })
        weekly_part = stocks_weekly[
            ["Ticker", "RS Trend", "RS Momentum", "RS Rating"]
        ].rename(columns={
            "RS Trend": "Weekly RS Ratio",
            "RS Momentum": "Weekly RS Momentum",
            "RS Rating": "Weekly Rating",
        })
        combined = daily_part.merge(weekly_part, on="Ticker")
        combined = combined.merge(
            universe[["Ticker", "Stock", "Sector"]], on="Ticker", how="left"
        )
        combined["Both TF Strong"] = (
            (combined["Daily RS Ratio"] >= 100)
            & (combined["Daily RS Momentum"] >= 100)
  import streamlit as st, pandas as pd, numpy as np, yfinance as yf, plotly.express as px, requests, io, time
from datetime import date, datetime
from zoneinfo import ZoneInfo
st.set_page_config(page_title="NSE RS Scanner Pro V4",page_icon="📈",layout="wide")
st.markdown("""<style>
.block-container {padding-top:1.1rem;padding-bottom:2rem;max-width:1500px;}
[data-testid="stMetric"] {background:rgba(128,128,128,.09);padding:10px 12px;border-radius:10px;border:1px solid rgba(128,128,128,.18);}
[data-testid="stDataFrame"] {border:1px solid rgba(128,128,128,.18);border-radius:9px;}
.quad-card {padding:13px 14px;border-radius:11px;min-height:128px;margin-bottom:10px;border:1px solid rgba(128,128,128,.18);}
.quad-card h4 {margin:0 0 8px 0;font-size:1rem;}
.quad-card .count {font-size:1.8rem;font-weight:750;line-height:1.2;margin-bottom:7px;}
.quad-card .members {font-size:.88rem;line-height:1.6;overflow-wrap:anywhere;}
@media(max-width:700px){.block-container{padding-left:.65rem;padding-right:.65rem}.quad-card{min-height:115px;padding:10px}}
</style>""", unsafe_allow_html=True)
st.title("📈 NSE RS Scanner Pro V4 — Full NSE Mainboard Universe")
st.caption("NSE Mainboard Equity only • SME / ETF / Mutual Funds excluded • Daily + Weekly RS • Fast cached browsing")
BENCH="^NSEI"
SECTORS={"NIFTY AUTO":"^CNXAUTO","NIFTY BANK":"^NSEBANK","NIFTY FINANCIAL SERVICES":"^CNXFINANCE","NIFTY FMCG":"^CNXFMCG","NIFTY IT":"^CNXIT","NIFTY MEDIA":"^CNXMEDIA","NIFTY METAL":"^CNXMETAL","NIFTY PHARMA":"^CNXPHARMA","NIFTY REALTY":"^CNXREALTY","NIFTY PSU BANK":"^CNXPSUBANK","NIFTY ENERGY":"^CNXENERGY","NIFTY INFRA":"^CNXINFRA","NIFTY COMMODITIES":"^CNXCOMMODITIES","NIFTY CONSUMER DURABLES":"^CNXCONSUMER","NIFTY OIL & GAS":"^CNXOILGAS"}
NSE_MAIN="https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
NSE_SME="https://nsearchives.nseindia.com/emerge/corporates/content/SME_EQUITY_L.csv"
HEAD={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36","Accept":"text/csv,*/*"}
# Sector labels are supplied only where mapped; unknown means NSE sector mapping is not available in the source list.
SECTOR_MAP={
"RELIANCE":"NIFTY ENERGY","ONGC":"NIFTY ENERGY","IOC":"NIFTY ENERGY","NTPC":"NIFTY ENERGY","POWERGRID":"NIFTY ENERGY","COALINDIA":"NIFTY ENERGY","BPCL":"NIFTY ENERGY",
"HDFCBANK":"NIFTY BANK","ICICIBANK":"NIFTY BANK","SBIN":"NIFTY BANK","AXISBANK":"NIFTY BANK","KOTAKBANK":"NIFTY BANK","INDUSINDBK":"NIFTY BANK","BANKBARODA":"NIFTY PSU BANK","PNB":"NIFTY PSU BANK","CANBK":"NIFTY PSU BANK",
"BAJFINANCE":"NIFTY FINANCIAL SERVICES","BAJAJFINSV":"NIFTY FINANCIAL SERVICES","SHRIRAMFIN":"NIFTY FINANCIAL SERVICES",
"INFY":"NIFTY IT","TCS":"NIFTY IT","HCLTECH":"NIFTY IT","WIPRO":"NIFTY IT","TECHM":"NIFTY IT","LTIM":"NIFTY IT",
"ITC":"NIFTY FMCG","HINDUNILVR":"NIFTY FMCG","NESTLEIND":"NIFTY FMCG","BRITANNIA":"NIFTY FMCG","DABUR":"NIFTY FMCG","TATACONSUM":"NIFTY FMCG",
"SUNPHARMA":"NIFTY PHARMA","DRREDDY":"NIFTY PHARMA","CIPLA":"NIFTY PHARMA","DIVISLAB":"NIFTY PHARMA","APOLLOHOSP":"NIFTY PHARMA",
"TATASTEEL":"NIFTY METAL","HINDALCO":"NIFTY METAL","JSWSTEEL":"NIFTY METAL","VEDL":"NIFTY METAL",
"ULTRACEMCO":"NIFTY INFRA","LT":"NIFTY INFRA","ADANIPORTS":"NIFTY INFRA",
"MARUTI":"NIFTY AUTO","M&M":"NIFTY AUTO","TATAMOTORS":"NIFTY AUTO","EICHERMOT":"NIFTY AUTO","BAJAJ-AUTO":"NIFTY AUTO",
"DLF":"NIFTY REALTY","GODREJPROP":"NIFTY REALTY"}
@st.cache_data(ttl=86400,show_spinner=False)
def load_universe():
    s=requests.Session();s.headers.update(HEAD)
    s.get("https://www.nseindia.com",timeout=15)
    r=s.get(NSE_MAIN,timeout=30);r.raise_for_status()
    main=pd.read_csv(io.BytesIO(r.content))
    main.columns=[str(c).strip().upper() for c in main.columns]
    main=main[main["SERIES"].astype(str).str.upper().eq("EQ")].copy()
    main["SYMBOL"]=main["SYMBOL"].astype(str).str.strip()
    main["Stock"]=main.get("NAME OF COMPANY",main["SYMBOL"]).astype(str).str.strip()
    # Exclude exchange-traded products and fund units even if NSE lists them in EQ series.
    excluded=r"(?i)(\bETF\b|EXCHANGE\s*TRADED\s*FUND|MUTUAL\s*FUND|\bBEES\b|GILT\s*FUND|LIQUID\s*FUND)"
    mask=~(main["SYMBOL"].str.contains(excluded,regex=True,na=False)|main["Stock"].str.contains(excluded,regex=True,na=False))
    main=main.loc[mask].copy()
    main["Ticker"]=main["SYMBOL"]+".NS"
    main["Sector"]=main["SYMBOL"].map(SECTOR_MAP).fillna("Unmapped")
    main["BOARD"]="MAIN"
    return main[["SYMBOL","Ticker","Stock","Sector","BOARD"]].drop_duplicates("Ticker").reset_index(drop=True)
@st.cache_data(ttl=43200,show_spinner=False)
def fetch_prices(tickers,period,refresh_slot):
    closes=[];volumes=[];failed=[]
    for i in range(0,len(tickers),80):
        chunk=tickers[i:i+80]
        try:
            raw=yf.download(chunk,period=period,auto_adjust=True,progress=False,threads=True,group_by="column")
            if raw.empty: failed.extend(chunk);continue
            if isinstance(raw.columns,pd.MultiIndex):
                c=raw["Close"];v=raw["Volume"]
            else:
                c=raw[["Close"]].rename(columns={"Close":chunk[0]});v=raw[["Volume"]].rename(columns={"Volume":chunk[0]})
            closes.append(c);volumes.append(v)
        except Exception: failed.extend(chunk)
    if not closes:return pd.DataFrame(),pd.DataFrame(),failed
    return pd.concat(closes,axis=1).loc[:,lambda x:~x.columns.duplicated()],pd.concat(volumes,axis=1).loc[:,lambda x:~x.columns.duplicated()],failed
def resample(x,tf): return x.resample("W-FRI").last().dropna(how="all") if tf=="Weekly" else x
def score(close,volume,look):
    if BENCH not in close:return pd.DataFrame()
    base=close[BENCH].dropna(); rows=[]
    for ticker in close.columns:
        if ticker==BENCH:continue
        pair=pd.concat([close[ticker].rename("p"),base.rename("b")],axis=1).dropna()
        if len(pair)<look+2:continue
        ratio=pair.p/pair.b; idx=max(0,len(ratio)-1-look); momidx=max(0,len(ratio)-1-max(5,look//4))
        pxs=close[ticker].dropna(); prior=pxs.iloc[-21:-1]
        vol=volume[ticker].dropna() if ticker in volume else pd.Series(dtype=float)
        vr=float(vol.iloc[-1]/vol.iloc[-21:-1].mean()) if len(vol)>=22 and vol.iloc[-21:-1].mean()>0 else np.nan
        rows.append({"Ticker":ticker,"RS Trend":ratio.iloc[-1]/ratio.iloc[idx]*100,"RS Momentum":ratio.iloc[-1]/ratio.iloc[momidx]*100,"20-bar Breakout":bool(len(prior)>0 and pxs.iloc[-1]>prior.max()),"Volume x Avg":vr})
    d=pd.DataFrame(rows)
    if d.empty:return d
    d["RS Rating"]=(d["RS Trend"].rank(pct=True)*100).round(1)
    d["RS Rank"]=d["RS Trend"].rank(ascending=False,method="min").astype(int)
    d["Quadrant"]=np.select([(d["RS Trend"]>=100)&(d["RS Momentum"]>=100),(d["RS Trend"]<100)&(d["RS Momentum"]>=100),(d["RS Trend"]>=100)&(d["RS Momentum"]<100)],["Leading","Improving","Weakening"],default="Lagging")
    d["Breakout + Volume"]=d["20-bar Breakout"]&(d["Volume x Avg"]>=1.5)
    return d
with st.sidebar:
    st.header("Scanner controls")
    tf=st.radio("Sector view timeframe",["Daily","Weekly"],horizontal=True)
    period=st.selectbox("Price history",["2y","3y","5y"],index=0)
    look=st.selectbox("RS lookback bars",[20,40,60,90,120],index=2)
    min_price=st.number_input("Minimum last price (₹)",min_value=0.0,value=0.0,step=5.0)
    min_turnover=st.number_input("Minimum average daily volume (shares)",min_value=0,value=0,step=10000)
    st.caption("Only NSE Mainboard EQ shares. SME, ETF and mutual funds are excluded. Cached prices make repeat visits faster.")
    ist_now=datetime.now(ZoneInfo("Asia/Kolkata"))
    after_close=ist_now.hour>16 or (ist_now.hour==16 and ist_now.minute>=15)
    refresh_slot=ist_now.strftime("%Y-%m-%d")+ ("-post-close" if after_close else "-pre-close")
    st.caption("Daily data refresh window: after 4:15 PM IST on the first app visit/reload. Weekly values update from the latest available weekly close.")
    if st.button("🔄 Refresh all data now",use_container_width=True):
        fetch_prices.clear()
        load_universe.clear()
        st.rerun()
try:
    with st.spinner("Loading current NSE equity universe…"): universe=load_universe()
except Exception as e:
    st.error("Could not retrieve the official NSE equity list. Try again later, or upload a CSV with SYMBOL and NAME OF COMPANY columns.")
    upload=st.file_uploader("Upload NSE equity list CSV",type=["csv"])
    if upload:
        u=pd.read_csv(upload);u.columns=[str(c).strip().upper() for c in u.columns]
        if "SYMBOL" in u:
            universe=pd.DataFrame({"SYMBOL":u.SYMBOL.astype(str),"Ticker":u.SYMBOL.astype(str)+".NS","Stock":u.get("NAME OF COMPANY",u.SYMBOL).astype(str),"Sector":u.SYMBOL.map(SECTOR_MAP).fillna("Unmapped"),"BOARD":"MAIN"})
        else:st.stop()
    else:st.stop()
st.info(f"Universe loaded: {len(universe):,} Mainboard equities • SME / ETF / Mutual Funds excluded • Yahoo Finance data (12-hour cache)")
tickers=[BENCH]+list(SECTORS.values())+universe.Ticker.tolist()
with st.spinner(f"Updating price history for {len(universe):,} Mainboard stocks (cached for 12 hours)…"):
    dailyc,dailyv,failed=fetch_prices(tickers,period,refresh_slot)
if dailyc.empty or BENCH not in dailyc:st.error("Price download failed. Yahoo Finance may be throttling requests. Retry later.");st.stop()
def make(tf0):
    c=resample(dailyc,tf0);v=resample(dailyv,tf0)
    sc=score(c[[x for x in c if x in [BENCH]+list(SECTORS.values())]],v[[x for x in v if x in SECTORS.values()]],look)
    if not sc.empty:sc["Sector"]=sc.Ticker.map({v:k for k,v in SECTORS.items()})
    stks=score(c[[x for x in c if x in [BENCH]+universe.Ticker.tolist()]],v[[x for x in v if x in universe.Ticker.tolist()]],look)
    if not stks.empty:stks=stks.merge(universe[["Ticker","Stock","Sector","SYMBOL"]],on="Ticker",how="left")
    return sc,stks
sec,stocks=make(tf);sd,xd=make("Daily");sw,xw=make("Weekly")
# Liquidity/price filters apply using latest available data.
last=dailyc.iloc[-1];avgvol=dailyv.tail(20).mean()
for frame in (stocks,xd,xw):
    if not frame.empty:
        frame["Last Price"]=frame.Ticker.map(last)
        frame["Avg Volume 20D"]=frame.Ticker.map(avgvol)
        frame["Avg Turnover ₹"]=frame["Last Price"]*frame["Avg Volume 20D"]
        frame["Sector"]=frame["Sector"].fillna("Unmapped")
        frame.drop(frame[(frame["Last Price"]<min_price)|(frame["Avg Volume 20D"]<min_turnover)].index,inplace=True)
tabs=st.tabs(["Sector Rotation","All Stocks RS","Top 20","Sector Top 5","Breakout + Volume","Methodology"])
with tabs[0]:
    st.subheader("Sector Rotation — "+tf)
    if not sec.empty:
        f=px.scatter(sec,x="RS Trend",y="RS Momentum",text="Sector",color="Quadrant",color_discrete_map={"Leading":"#16a34a","Improving":"#2563eb","Weakening":"#d97706","Lagging":"#dc2626"})
        f.add_hline(y=100,line_dash="dash");f.add_vline(x=100,line_dash="dash");f.update_traces(textposition="top center");f.update_layout(height=520)
        st.plotly_chart(f,use_container_width=True)
        # StockMojo-inspired colored 2x2 quadrant cards (mobile-friendly)
        qspec=[("Improving","#2563eb","#eaf2ff"),("Leading","#16a34a","#e8f7ee"),("Lagging","#dc2626","#ffeded"),("Weakening","#d97706","#fff4df")]
        for row in (qspec[:2],qspec[2:]):
            cols=st.columns(2)
            for col,(quadrant,color,bg) in zip(cols,row):
                members=sec.loc[sec["Quadrant"]==quadrant,"Sector"].dropna().astype(str).sort_values().tolist()
                names=" · ".join(members) if members else "No sectors in this quadrant"
                with col:
                    html=f"<div class='quad-card' style='background:{bg};color:#172033;border-left:5px solid {color}'><h4 style='color:{color}'>{quadrant}</h4><div class='count'>{len(members)}</div><div class='members'>{names}</div></div>"
                    st.markdown(html,unsafe_allow_html=True)
        st.subheader("Sector RS Ranking")
        st.dataframe(sec.sort_values("RS Trend",ascending=False),use_container_width=True,hide_index=True)
with tabs[1]:
    st.subheader("Full NSE Equity Universe — RS Ranking")
    if not stocks.empty:
        st.caption(f"Priced and scored: {len(stocks):,} • Failed ticker downloads: {len(failed):,} • Cached price history: 12 hours")
        q=st.multiselect("Quadrant",["Leading","Improving","Weakening","Lagging"],default=["Leading","Improving","Weakening","Lagging"])
        sectors=sorted(stocks.Sector.dropna().unique())
        sf=st.multiselect("Sector filter",sectors)
        out=stocks[stocks.Quadrant.isin(q)]
        if sf:out=out[out.Sector.isin(sf)]
        st.dataframe(out.sort_values("RS Trend",ascending=False),use_container_width=True,hide_index=True)
        st.download_button("Download ALL scored stocks CSV",out.to_csv(index=False).encode(),"nse_all_rs.csv","text/csv")
with tabs[2]:
    st.subheader("Top 20 — Daily + Weekly confirmation")
    if not xd.empty and not xw.empty:
        a=xd[["Ticker","RS Trend","RS Momentum","RS Rating"]].rename(columns={"RS Trend":"Daily RS","RS Momentum":"Daily Momentum","RS Rating":"Daily Rating"})
        b=xw[["Ticker","RS Trend","RS Momentum","RS Rating"]].rename(columns={"RS Trend":"Weekly RS","RS Momentum":"Weekly Momentum","RS Rating":"Weekly Rating"})
        z=a.merge(b,on="Ticker").merge(universe[["Ticker","Stock","Sector"]],on="Ticker",how="left")
        z["Both TF Strong"]=(z["Daily RS"]>=100)&(z["Daily Momentum"]>=100)&(z["Weekly RS"]>=100)&(z["Weekly Momentum"]>=100)
        z["Combined RS Score"]=((z["Daily Rating"]+z["Weekly Rating"])/2).round(1)
        z=z.sort_values(["Both TF Strong","Combined RS Score"],ascending=False).head(20)
        st.dataframe(z,use_container_width=True,hide_index=True)
        st.download_button("Download Top 20 CSV",z.to_csv(index=False).encode(),"nse_top20_rs.csv","text/csv")
with tabs[3]:
    st.subheader("Top 5 in each Leading Sector")
    if not sec.empty and not stocks.empty:
        leading=sec.loc[sec.Quadrant=="Leading","Sector"].tolist()
        for s in leading:
            st.markdown("**"+s+"**")
            p=stocks[stocks.Sector==s].sort_values("RS Trend",ascending=False).head(5)
            st.dataframe(p[["Stock","Ticker","RS Trend","RS Momentum","RS Rating"]],use_container_width=True,hide_index=True)
        st.caption("Only mapped sector constituents are shown. NSE's general equity master does not provide complete index membership/sector mapping.")
with tabs[4]:
    st.subheader("20-bar breakout + volume")
    if not stocks.empty:
        b=stocks[stocks["Breakout + Volume"]].sort_values("RS Rating",ascending=False)
        st.caption("Close above previous 20 bars high and volume at least 1.5× prior 20-bar average.")
        st.dataframe(b,use_container_width=True,hide_index=True)
with tabs[5]:
    st.markdown("""- Main universe: NSE main-board securities with series EQ, fetched from NSE's official securities-available-for-trading register; ETF and mutual-fund names are filtered out.\n- SME stocks are excluded.\n- RS Trend = stock / NIFTY 50 relative-price ratio rebased to 100 at lookback start.\n- RS Momentum = relative ratio change over about one-quarter of the lookback.\n- RS Rating = percentile within the successfully downloaded and filtered scan, not an official NSE rating.\n- Dual-timeframe strong = Daily and Weekly RS Trend and Momentum all ≥100.\n- Sector mapping is complete only for the symbols explicitly mapped in this app; unmapped stocks remain Unmapped.""")
    st.warning("The NSE equity register gives securities and symbols, not complete sector/index membership. Full-universe prices are sourced from Yahoo Finance, may be delayed/missing/rate-limited, and are not exchange-certified. Some newly listed, suspended, illiquid or unsupported symbols may fail. Not investment advice.")
st.caption("NSE RS Scanner Pro V4 • Universe date: "+date.today().isoformat()+" • Data refresh slot: "+refresh_slot)
