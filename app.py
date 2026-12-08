import streamlit as st
import pandas as pd
import numpy as np
import yfinance as yf
import plotly.express as px
from datetime import date, timedelta

st.set_page_config(page_title="NSE RS Scanner Pro", page_icon="📈", layout="wide")
st.title("📈 NSE RS Scanner Pro")
st.caption("Sector Rotation + Individual Stock Relative Strength | Daily & Weekly")

SECTORS = {
    "NIFTY AUTO": "^CNXAUTO", "NIFTY BANK": "^NSEBANK",
    "NIFTY FINANCIAL SERVICES": "^CNXFINANCE", "NIFTY FMCG": "^CNXFMCG",
    "NIFTY IT": "^CNXIT", "NIFTY MEDIA": "^CNXMEDIA",
    "NIFTY METAL": "^CNXMETAL", "NIFTY PHARMA": "^CNXPHARMA",
    "NIFTY REALTY": "^CNXREALTY", "NIFTY PSU BANK": "^CNXPSUBANK",
    "NIFTY ENERGY": "^CNXENERGY", "NIFTY INFRA": "^CNXINFRA",
    "NIFTY COMMODITIES": "^CNXCOMMODITIES",
    "NIFTY CONSUMER DURABLES": "^CNXCONSUMER",
    "NIFTY OIL & GAS": "^CNXOILGAS",
}
BENCHMARK = "^NSEI"

SAMPLE = pd.DataFrame([
    ("RELIANCE.NS","RELIANCE","NIFTY ENERGY"),("ONGC.NS","ONGC","NIFTY ENERGY"),
    ("IOC.NS","IOC","NIFTY ENERGY"),("NTPC.NS","NTPC","NIFTY ENERGY"),
    ("POWERGRID.NS","POWER GRID","NIFTY ENERGY"),("TATAPOWER.NS","TATA POWER","NIFTY ENERGY"),
    ("COALINDIA.NS","COAL INDIA","NIFTY ENERGY"),("BPCL.NS","BPCL","NIFTY ENERGY"),
    ("HDFCBANK.NS","HDFC BANK","NIFTY BANK"),("ICICIBANK.NS","ICICI BANK","NIFTY BANK"),
    ("SBIN.NS","SBI","NIFTY BANK"),("AXISBANK.NS","AXIS BANK","NIFTY BANK"),
    ("KOTAKBANK.NS","KOTAK BANK","NIFTY BANK"),("INDUSINDBK.NS","INDUSIND BANK","NIFTY BANK"),
    ("BAJFINANCE.NS","BAJAJ FINANCE","NIFTY FINANCIAL SERVICES"),
    ("BAJAJFINSV.NS","BAJAJ FINSERV","NIFTY FINANCIAL SERVICES"),
    ("SHRIRAMFIN.NS","SHRIRAM FINANCE","NIFTY FINANCIAL SERVICES"),
    ("INFY.NS","INFOSYS","NIFTY IT"),("TCS.NS","TCS","NIFTY IT"),
    ("HCLTECH.NS","HCL TECHNOLOGIES","NIFTY IT"),("WIPRO.NS","WIPRO","NIFTY IT"),
    ("TECHM.NS","TECH MAHINDRA","NIFTY IT"),("LTIM.NS","LTIMINDTREE","NIFTY IT"),
    ("ITC.NS","ITC","NIFTY FMCG"),("HINDUNILVR.NS","HINDUSTAN UNILEVER","NIFTY FMCG"),
    ("NESTLEIND.NS","NESTLE INDIA","NIFTY FMCG"),("BRITANNIA.NS","BRITANNIA","NIFTY FMCG"),
    ("DABUR.NS","DABUR","NIFTY FMCG"),("TATACONSUM.NS","TATA CONSUMER","NIFTY FMCG"),
    ("SUNPHARMA.NS","SUN PHARMA","NIFTY PHARMA"),("DRREDDY.NS","DR REDDYS","NIFTY PHARMA"),
    ("CIPLA.NS","CIPLA","NIFTY PHARMA"),("DIVISLAB.NS","DIVIS LAB","NIFTY PHARMA"),
    ("APOLLOHOSP.NS","APOLLO HOSPITALS","NIFTY PHARMA"),
    ("TATASTEEL.NS","TATA STEEL","NIFTY METAL"),("HINDALCO.NS","HINDALCO","NIFTY METAL"),
    ("JSWSTEEL.NS","JSW STEEL","NIFTY METAL"),("VEDL.NS","VEDANTA","NIFTY METAL"),
    ("ULTRACEMCO.NS","ULTRATECH CEMENT","NIFTY INFRA"),
    ("LT.NS","LARSEN & TOUBRO","NIFTY INFRA"),("ADANIPORTS.NS","ADANI PORTS","NIFTY INFRA"),
    ("MARUTI.NS","MARUTI SUZUKI","NIFTY AUTO"),("M&M.NS","MAHINDRA & MAHINDRA","NIFTY AUTO"),
    ("TATAMOTORS.NS","TATA MOTORS","NIFTY AUTO"),("EICHERMOT.NS","EICHER MOTORS","NIFTY AUTO"),
    ("BAJAJ-AUTO.NS","BAJAJ AUTO","NIFTY AUTO"),
    ("DLF.NS","DLF","NIFTY REALTY"),("GODREJPROP.NS","GODREJ PROPERTIES","NIFTY REALTY"),
    ("CANBK.NS","CANARA BANK","NIFTY PSU BANK"),("BANKBARODA.NS","BANK OF BARODA","NIFTY PSU BANK"),
    ("PNB.NS","PUNJAB NATIONAL BANK","NIFTY PSU BANK"),
], columns=["Ticker","Stock","Sector"])

@st.cache_data(ttl=900, show_spinner=False)
def get_prices(tickers, period="3y"):
    raw = yf.download(list(dict.fromkeys(tickers)), period=period, auto_adjust=True,
                      progress=False, threads=True)
    if raw.empty: return pd.DataFrame()
    close = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]].rename(columns={"Close": tickers[0]})
    if isinstance(close, pd.Series): close = close.to_frame()
    return close.dropna(how="all")

def to_timeframe(df, tf):
    if tf == "Weekly":
        return df.resample("W-FRI").last().dropna(how="all")
    return df

def calc_rs(prices, benchmark, lookback):
    if benchmark not in prices or prices[benchmark].dropna().empty: return pd.DataFrame()
    b = prices[benchmark].dropna()
    out=[]
    for ticker in prices.columns:
        if ticker == benchmark: continue
        pair = pd.concat([prices[ticker], b], axis=1, keys=["asset","bench"]).dropna()
        if len(pair) < lookback + 5: continue
        ratio = pair.asset / pair.bench
        rs_base = ratio / ratio.iloc[-lookback] * 100
        rs_now = float(rs_base.iloc[-1])
        # Momentum is the change in RS ratio over a shorter interval, rebased around 100.
        mom_period=max(3, lookback//4)
        mom = float(ratio.iloc[-1] / ratio.iloc[-1-mom_period] * 100)
        out.append({"Ticker":ticker,"RS Trend":rs_now,"RS Momentum":mom,
                    "RS Change":rs_now-100})
    return pd.DataFrame(out)

def classify(df):
    if df.empty: return df
    # 100 is the neutral axis on both dimensions.
    conditions=[
        (df["RS Trend"]>=100)&(df["RS Momentum"]>=100),
        (df["RS Trend"]<100)&(df["RS Momentum"]>=100),
        (df["RS Trend"]>=100)&(df["RS Momentum"]<100),
    ]
    df["Quadrant"]=np.select(conditions,["Leading","Improving","Weakening"],default="Lagging")
    df["RS Rank"]=df["RS Trend"].rank(ascending=False,method="min").astype(int)
    return df

with st.sidebar:
    st.header("Scanner Settings")
    timeframe=st.radio("Timeframe",["Daily","Weekly"],horizontal=True)
    period=st.selectbox("Historical data",["1y","2y","3y","5y"],index=2)
    lookback=st.selectbox("RS lookback bars", [20,40,60,90,120],index=2,
                          help="Weekly mode counts weekly candles; Daily mode counts daily candles.")
    st.caption("Benchmark: NIFTY 50 (^NSEI)")
    uploaded=st.file_uploader("Upload your stock universe CSV (optional)",type=["csv"])

universe=SAMPLE.copy()
if uploaded:
    try:
        candidate=pd.read_csv(uploaded)
        required={"Ticker","Stock","Sector"}
        if not required.issubset(candidate.columns):
            st.sidebar.error("CSV must contain columns: Ticker, Stock, Sector")
        else: universe=candidate.dropna(subset=["Ticker","Stock","Sector"]).copy()
    except Exception as e: st.sidebar.error(f"CSV read error: {e}")

tab1,tab2,tab3=st.tabs(["Sector Rotation","Stock Scanner","Methodology"])
with st.spinner("Downloading market data from Yahoo Finance…"):
    sector_tickers=list(SECTORS.values())
    tickers=[BENCHMARK]+sector_tickers+universe["Ticker"].astype(str).tolist()
    prices=get_prices(tickers,period)
    prices=to_timeframe(prices,timeframe)

if prices.empty or BENCHMARK not in prices:
    st.error("Market data could not be loaded. Check internet access / Yahoo Finance availability, then retry. Data is delayed/third-party and not exchange-certified.")
else:
    sectors_df=calc_rs(prices[[c for c in prices.columns if c in [BENCHMARK]+sector_tickers]],BENCHMARK,lookback)
    if not sectors_df.empty:
        reverse={v:k for k,v in SECTORS.items()}
        sectors_df["Sector"]=sectors_df["Ticker"].map(reverse)
        sectors_df=classify(sectors_df).sort_values("RS Trend",ascending=False)
    stocks_df=calc_rs(prices[[c for c in prices.columns if c in [BENCHMARK]+universe["Ticker"].tolist()]],BENCHMARK,lookback)
    if not stocks_df.empty:
        stocks_df=stocks_df.merge(universe.drop_duplicates("Ticker"),on="Ticker",how="left")
        stocks_df=classify(stocks_df)
        sector_strength=sectors_df.set_index("Sector")["RS Trend"].to_dict() if not sectors_df.empty else {}
        stocks_df["Sector RS"]=stocks_df["Sector"].map(sector_strength)
        stocks_df=stocks_df.sort_values(["RS Trend","RS Momentum"],ascending=False)

    with tab1:
        st.subheader(f"Sector Rotation — {timeframe}")
        if not sectors_df.empty:
            fig=px.scatter(sectors_df,x="RS Trend",y="RS Momentum",text="Sector",color="Quadrant",
                color_discrete_map={"Leading":"#16a34a","Improving":"#2563eb","Weakening":"#d97706","Lagging":"#dc2626"},
                hover_data=["RS Rank","RS Change"],size_max=16)
            fig.add_hline(y=100,line_dash="dash",line_color="gray")
            fig.add_vline(x=100,line_dash="dash",line_color="gray")
            fig.update_traces(textposition="top center",marker=dict(size=13))
            fig.update_layout(height=600,xaxis_title="RS Trend (100 = benchmark neutral)",
                              yaxis_title="RS Momentum (100 = neutral)",legend_title="Quadrant")
            st.plotly_chart(fig,use_container_width=True)
            cols=st.columns(4)
            for col,q in zip(cols,["Leading","Improving","Weakening","Lagging"]):
                subset=sectors_df[sectors_df.Quadrant==q]
                col.metric(q,len(subset))
                col.write(", ".join(subset.Sector.tolist()) if len(subset) else "—")
            st.dataframe(sectors_df[["RS Rank","Sector","RS Trend","RS Momentum","Quadrant"]],use_container_width=True,hide_index=True)
        else: st.warning("Insufficient sector price history for this lookback.")
    with tab2:
        st.subheader(f"Individual Stock RS Scanner — {timeframe}")
        if not stocks_df.empty:
            c1,c2=st.columns(2)
            qfilter=c1.multiselect("Quadrant",["Leading","Improving","Weakening","Lagging"],default=["Leading","Improving"])
            sectors_filter=c2.multiselect("Sector",sorted(stocks_df.Sector.dropna().unique()))
            view=stocks_df[stocks_df.Quadrant.isin(qfilter)]
            if sectors_filter: view=view[view.Sector.isin(sectors_filter)]
            st.dataframe(view[["RS Rank","Stock","Ticker","Sector","RS Trend","RS Momentum","Sector RS","Quadrant"]]
                         .sort_values("RS Rank"),use_container_width=True,hide_index=True)
            st.download_button("Download stock scan CSV",view.to_csv(index=False).encode("utf-8"),
                               "nse_rs_stock_scan.csv","text/csv")
            st.caption("Sector RS is shown for context; stock ranking is based on its own RS Trend vs NIFTY 50.")
        else: st.warning("No stock data available. Try a longer history or upload a valid CSV universe.")
    with tab3:
        st.subheader("How the scanner works")
        st.markdown("""
- **Benchmark:** NIFTY 50.
- **RS ratio:** instrument close ÷ NIFTY 50 close.
- **RS Trend:** current RS ratio rebased to 100 at the selected lookback start. Above 100 means outperformance over that window.
- **RS Momentum:** RS ratio change over approximately one-quarter of the selected lookback, rebased to 100. Above 100 means RS is rising over that shorter interval.
- **Quadrants:** Leading = Trend ≥ 100 and Momentum ≥ 100; Improving = Trend < 100 and Momentum ≥ 100; Weakening = Trend ≥ 100 and Momentum < 100; Lagging = both below 100.
- **Daily/Weekly:** Weekly prices use Friday weekly closes; lookback is measured in bars, not calendar days.
- **Refresh:** cached data is refreshed every 15 minutes.
        """)
        st.warning("This is a research scanner, not a buy/sell signal. Yahoo Finance coverage and ticker availability can vary; validate prices and constituents with NSE/your broker before acting.")
st.caption(f"Built for NSE research • As of app data refresh • {date.today().isoformat()}")
