import streamlit as st, pandas as pd, numpy as np, yfinance as yf, plotly.express as px, requests, io, time
from datetime import date, datetime
from zoneinfo import ZoneInfo
st.set_page_config(page_title="NSE RS Scanner V3",page_icon="📈",layout="wide")
st.title("📈 NSE RS Scanner Pro V3 — Full NSE Equity Universe")
st.caption("Main-board EQ universe auto-refresh • Daily + Weekly RS • Sector mapping • Filters")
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
def load_universe(include_sme=False):
    s=requests.Session();s.headers.update(HEAD)
    s.get("https://www.nseindia.com",timeout=15)
    def read(url):
        r=s.get(url,timeout=30);r.raise_for_status()
        return pd.read_csv(io.BytesIO(r.content))
    main=read(NSE_MAIN)
    main.columns=[str(c).strip().upper() for c in main.columns]
    main=main[main["SERIES"].astype(str).str.upper().eq("EQ")].copy()
    main["BOARD"]="MAIN"
    if include_sme:
        try:
            sme=read(NSE_SME);sme.columns=[str(c).strip().upper() for c in sme.columns]
            sme["BOARD"]="SME";main=pd.concat([main,sme],ignore_index=True)
        except Exception: pass
    main["Ticker"]=main["SYMBOL"].astype(str).str.strip()+".NS"
    main["Stock"]=main.get("NAME OF COMPANY",main["SYMBOL"]).astype(str).str.strip()
    main["Sector"]=main["SYMBOL"].map(SECTOR_MAP).fillna("Unmapped")
    return main[["SYMBOL","Ticker","Stock","Sector","BOARD"]].drop_duplicates("Ticker").reset_index(drop=True)
@st.cache_data(ttl=21600,show_spinner=False)
def fetch_prices(tickers,period,refresh_slot):
    closes=[];volumes=[];failed=[]
    for i in range(0,len(tickers),45):
        chunk=tickers[i:i+45]
        try:
            raw=yf.download(chunk,period=period,auto_adjust=True,progress=False,threads=False,group_by="column")
            if raw.empty: failed.extend(chunk);continue
            if isinstance(raw.columns,pd.MultiIndex):
                c=raw["Close"];v=raw["Volume"]
            else:
                c=raw[["Close"]].rename(columns={"Close":chunk[0]});v=raw[["Volume"]].rename(columns={"Volume":chunk[0]})
            closes.append(c);volumes.append(v)
        except Exception: failed.extend(chunk)
        time.sleep(.15)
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
    period=st.selectbox("Price history",["1y","2y","3y","5y"],index=2)
    look=st.selectbox("RS lookback bars",[20,40,60,90,120],index=2)
    include_sme=st.checkbox("Include SME stocks (experimental)",False)
    min_price=st.number_input("Minimum last price (₹)",min_value=0.0,value=0.0,step=5.0)
    min_turnover=st.number_input("Minimum average daily volume (shares)",min_value=0,value=0,step=10000)
    st.caption("Full NSE main-board EQ list. SME is optional. Very large scans may take several minutes or hit Yahoo Finance limits.")
    ist_now=datetime.now(ZoneInfo("Asia/Kolkata"))
    after_close=ist_now.hour>16 or (ist_now.hour==16 and ist_now.minute>=15)
    refresh_slot=ist_now.strftime("%Y-%m-%d")+ ("-post-close" if after_close else "-pre-close")
    st.caption("Daily data refresh window: after 4:15 PM IST on the first app visit/reload. Weekly values update from the latest available weekly close.")
    if st.button("🔄 Refresh all data now",use_container_width=True):
        fetch_prices.clear()
        load_universe.clear()
        st.rerun()
try:
    with st.spinner("Loading current NSE equity universe…"): universe=load_universe(include_sme)
except Exception as e:
    st.error("Could not retrieve the official NSE equity list. Try again later, or upload a CSV with SYMBOL and NAME OF COMPANY columns.")
    upload=st.file_uploader("Upload NSE equity list CSV",type=["csv"])
    if upload:
        u=pd.read_csv(upload);u.columns=[str(c).strip().upper() for c in u.columns]
        if "SYMBOL" in u:
            universe=pd.DataFrame({"SYMBOL":u.SYMBOL.astype(str),"Ticker":u.SYMBOL.astype(str)+".NS","Stock":u.get("NAME OF COMPANY",u.SYMBOL).astype(str),"Sector":u.SYMBOL.map(SECTOR_MAP).fillna("Unmapped"),"BOARD":"MAIN"})
        else:st.stop()
    else:st.stop()
st.info(f"Universe loaded: {len(universe):,} securities • NSE list source • Data provider: Yahoo Finance")
tickers=[BENCH]+list(SECTORS.values())+universe.Ticker.tolist()
with st.spinner(f"Downloading price history for {len(universe):,} stocks in batches…"):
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
        # StockMojo-style four-quadrant summary panels
        quadrant_order=["Improving","Leading","Lagging","Weakening"]
        quadrant_cols=st.columns(4)
        for col, quadrant in zip(quadrant_cols, quadrant_order):
            members=sec.loc[sec["Quadrant"]==quadrant,"Sector"].dropna().astype(str).sort_values().tolist()
            with col:
                st.markdown(f"**{quadrant} · {len(members)}**")
                if members:
                    for member in members:
                        st.markdown(f"- {member}")
                else:
                    st.caption("—")
        st.dataframe(sec.sort_values("RS Trend",ascending=False),use_container_width=True,hide_index=True)
with tabs[1]:
    st.subheader("Full NSE Equity Universe — RS Ranking")
    if not stocks.empty:
        st.caption(f"Priced and scored: {len(stocks):,} • Failed ticker downloads: {len(failed):,}")
        q=st.multiselect("Quadrant",["Leading","Improving","Weakening","Lagging"],default=["Leading","Improving"])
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
    st.markdown("""- Main universe: NSE main-board securities with series EQ, fetched from NSE's official securities-available-for-trading register.\n- SME inclusion is optional and experimental.\n- RS Trend = stock / NIFTY 50 relative-price ratio rebased to 100 at lookback start.\n- RS Momentum = relative ratio change over about one-quarter of the lookback.\n- RS Rating = percentile within the successfully downloaded and filtered scan, not an official NSE rating.\n- Dual-timeframe strong = Daily and Weekly RS Trend and Momentum all ≥100.\n- Sector mapping is complete only for the symbols explicitly mapped in this app; unmapped stocks remain Unmapped.""")
    st.warning("The NSE equity register gives securities and symbols, not complete sector/index membership. Full-universe prices are sourced from Yahoo Finance, may be delayed/missing/rate-limited, and are not exchange-certified. Some newly listed, suspended, illiquid or unsupported symbols may fail. Not investment advice.")
st.caption("NSE RS Scanner V3 • Universe date: "+date.today().isoformat()+" • Data refresh slot: "+refresh_slot)
