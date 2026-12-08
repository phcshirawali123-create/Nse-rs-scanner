import streamlit as st, pandas as pd, numpy as np, yfinance as yf, plotly.express as px
from datetime import date
st.set_page_config(page_title="NSE RS Scanner Pro V2",page_icon="📈",layout="wide")
st.title("📈 NSE RS Scanner Pro V2")
st.caption("Sector Rotation • Top 20 Stocks • Sector Top 5 • Daily + Weekly Confirmation")
SECTORS={"NIFTY AUTO":"^CNXAUTO","NIFTY BANK":"^NSEBANK","NIFTY FINANCIAL SERVICES":"^CNXFINANCE","NIFTY FMCG":"^CNXFMCG","NIFTY IT":"^CNXIT","NIFTY MEDIA":"^CNXMEDIA","NIFTY METAL":"^CNXMETAL","NIFTY PHARMA":"^CNXPHARMA","NIFTY REALTY":"^CNXREALTY","NIFTY PSU BANK":"^CNXPSUBANK","NIFTY ENERGY":"^CNXENERGY","NIFTY INFRA":"^CNXINFRA","NIFTY COMMODITIES":"^CNXCOMMODITIES","NIFTY CONSUMER DURABLES":"^CNXCONSUMER","NIFTY OIL & GAS":"^CNXOILGAS"}
BENCH="^NSEI"
rows=[
("RELIANCE.NS","RELIANCE","NIFTY ENERGY"),("ONGC.NS","ONGC","NIFTY ENERGY"),("IOC.NS","IOC","NIFTY ENERGY"),("NTPC.NS","NTPC","NIFTY ENERGY"),("POWERGRID.NS","POWER GRID","NIFTY ENERGY"),("COALINDIA.NS","COAL INDIA","NIFTY ENERGY"),("BPCL.NS","BPCL","NIFTY ENERGY"),
("HDFCBANK.NS","HDFC BANK","NIFTY BANK"),("ICICIBANK.NS","ICICI BANK","NIFTY BANK"),("SBIN.NS","SBI","NIFTY BANK"),("AXISBANK.NS","AXIS BANK","NIFTY BANK"),("KOTAKBANK.NS","KOTAK BANK","NIFTY BANK"),("INDUSINDBK.NS","INDUSIND BANK","NIFTY BANK"),
("BAJFINANCE.NS","BAJAJ FINANCE","NIFTY FINANCIAL SERVICES"),("BAJAJFINSV.NS","BAJAJ FINSERV","NIFTY FINANCIAL SERVICES"),("SHRIRAMFIN.NS","SHRIRAM FINANCE","NIFTY FINANCIAL SERVICES"),
("INFY.NS","INFOSYS","NIFTY IT"),("TCS.NS","TCS","NIFTY IT"),("HCLTECH.NS","HCL TECHNOLOGIES","NIFTY IT"),("WIPRO.NS","WIPRO","NIFTY IT"),("TECHM.NS","TECH MAHINDRA","NIFTY IT"),("LTIM.NS","LTIMINDTREE","NIFTY IT"),
("ITC.NS","ITC","NIFTY FMCG"),("HINDUNILVR.NS","HINDUSTAN UNILEVER","NIFTY FMCG"),("NESTLEIND.NS","NESTLE INDIA","NIFTY FMCG"),("BRITANNIA.NS","BRITANNIA","NIFTY FMCG"),("DABUR.NS","DABUR","NIFTY FMCG"),("TATACONSUM.NS","TATA CONSUMER","NIFTY FMCG"),
("SUNPHARMA.NS","SUN PHARMA","NIFTY PHARMA"),("DRREDDY.NS","DR REDDYS","NIFTY PHARMA"),("CIPLA.NS","CIPLA","NIFTY PHARMA"),("DIVISLAB.NS","DIVIS LAB","NIFTY PHARMA"),("APOLLOHOSP.NS","APOLLO HOSPITALS","NIFTY PHARMA"),
("TATASTEEL.NS","TATA STEEL","NIFTY METAL"),("HINDALCO.NS","HINDALCO","NIFTY METAL"),("JSWSTEEL.NS","JSW STEEL","NIFTY METAL"),("VEDL.NS","VEDANTA","NIFTY METAL"),
("ULTRACEMCO.NS","ULTRATECH CEMENT","NIFTY INFRA"),("LT.NS","LARSEN & TOUBRO","NIFTY INFRA"),("ADANIPORTS.NS","ADANI PORTS","NIFTY INFRA"),
("MARUTI.NS","MARUTI SUZUKI","NIFTY AUTO"),("M&M.NS","MAHINDRA & MAHINDRA","NIFTY AUTO"),("TATAMOTORS.NS","TATA MOTORS","NIFTY AUTO"),("EICHERMOT.NS","EICHER MOTORS","NIFTY AUTO"),("BAJAJ-AUTO.NS","BAJAJ AUTO","NIFTY AUTO"),
("DLF.NS","DLF","NIFTY REALTY"),("GODREJPROP.NS","GODREJ PROPERTIES","NIFTY REALTY"),("CANBK.NS","CANARA BANK","NIFTY PSU BANK"),("BANKBARODA.NS","BANK OF BARODA","NIFTY PSU BANK"),("PNB.NS","PUNJAB NATIONAL BANK","NIFTY PSU BANK")]
DEFAULT=pd.DataFrame(rows,columns=["Ticker","Stock","Sector"])
@st.cache_data(ttl=900,show_spinner=False)
def getdata(tickers,period):
    x=yf.download(list(dict.fromkeys(tickers)),period=period,auto_adjust=True,progress=False,threads=True)
    if x.empty:return pd.DataFrame(),pd.DataFrame()
    if isinstance(x.columns,pd.MultiIndex): c=x["Close"];v=x["Volume"]
    else:c=x[["Close"]].rename(columns={"Close":tickers[0]});v=x[["Volume"]].rename(columns={"Volume":tickers[0]})
    return c.dropna(how="all"),v.fillna(0)
def tfdata(x,tf):return x.resample("W-FRI").last().dropna(how="all") if tf=="Weekly" else x
def calc(c,v,look):
    if BENCH not in c:return pd.DataFrame()
    out=[]
    for t in c.columns:
        if t==BENCH:continue
        p=pd.concat([c[t].rename("a"),c[BENCH].rename("b")],axis=1).dropna()
        if len(p)<max(look+2,25):continue
        r=p.a/p.b; mom=max(3,look//4); asset=c[t].dropna()
        prev20=asset.iloc[-21:-1]
        vol=v[t].dropna() if t in v else pd.Series(dtype=float)
        vr=float(vol.iloc[-1]/vol.iloc[-21:-1].mean()) if len(vol)>=22 and vol.iloc[-21:-1].mean()>0 else np.nan
        out.append({"Ticker":t,"RS Trend":float(r.iloc[-1]/r.iloc[max(0,len(r)-1-look)]*100),"RS Momentum":float(r.iloc[-1]/r.iloc[max(0,len(r)-1-mom)]*100),"20-bar Breakout":bool(len(prev20)>0 and asset.iloc[-1]>prev20.max()),"Volume vs 20-bar Avg":vr})
    d=pd.DataFrame(out)
    if d.empty:return d
    d["RS Rating"]=(d["RS Trend"].rank(pct=True)*100).round(1)
    d["RS Rank"]=d["RS Trend"].rank(ascending=False,method="min").astype(int)
    d["Quadrant"]=np.select([(d["RS Trend"]>=100)&(d["RS Momentum"]>=100),(d["RS Trend"]<100)&(d["RS Momentum"]>=100),(d["RS Trend"]>=100)&(d["RS Momentum"]<100)],["Leading","Improving","Weakening"],default="Lagging")
    d["Breakout + Volume"]=d["20-bar Breakout"]&(d["Volume vs 20-bar Avg"]>=1.5)
    return d
with st.sidebar:
    tf=st.radio("Main timeframe",["Daily","Weekly"],horizontal=True)
    period=st.selectbox("History",["1y","2y","3y","5y"],index=2)
    look=st.selectbox("RS lookback bars",[20,40,60,90,120],index=2)
    up=st.file_uploader("Upload broader NSE universe CSV",type=["csv"])
    st.caption("CSV columns: Ticker, Stock, Sector")
univ=DEFAULT.copy()
if up:
    try:
        q=pd.read_csv(up)
        if {"Ticker","Stock","Sector"}.issubset(q.columns):univ=q.dropna(subset=["Ticker","Stock","Sector"]).drop_duplicates("Ticker")
        else:st.error("CSV needs Ticker, Stock, Sector columns.")
    except Exception as e:st.error(str(e))
tickers=[BENCH]+list(SECTORS.values())+univ.Ticker.astype(str).tolist()
with st.spinner("Fetching market data…"): dailyc,dailyv=getdata(tickers,period)
if dailyc.empty or BENCH not in dailyc:st.error("Data unavailable. Refresh and retry; Yahoo Finance is a third-party data source.");st.stop()
def build(which):
    c=tfdata(dailyc,which);v=tfdata(dailyv,which)
    sc=calc(c[[x for x in c if x in [BENCH]+list(SECTORS.values())]],v[[x for x in v if x in SECTORS.values()]],look)
    if not sc.empty:sc["Sector"]=sc.Ticker.map({v:k for k,v in SECTORS.items()})
    st=calc(c[[x for x in c if x in [BENCH]+univ.Ticker.tolist()]],v[[x for x in v if x in univ.Ticker.tolist()]],look)
    if not st.empty:st=st.merge(univ,on="Ticker",how="left")
    return sc,st
sec,stk=build(tf);sd,xd=build("Daily");sw,xw=build("Weekly")
t=st.tabs(["Sector Rotation","Top 20 Stocks","Sector Top 5","Breakout Scanner","Methodology"])
with t[0]:
    st.subheader("Sector Rotation — "+tf)
    if not sec.empty:
        f=px.scatter(sec,x="RS Trend",y="RS Momentum",text="Sector",color="Quadrant",color_discrete_map={"Leading":"#16a34a","Improving":"#2563eb","Weakening":"#d97706","Lagging":"#dc2626"})
        f.add_hline(y=100,line_dash="dash");f.add_vline(x=100,line_dash="dash");f.update_traces(textposition="top center");f.update_layout(height=520)
        st.plotly_chart(f,use_container_width=True)
        st.dataframe(sec[["Sector","RS Trend","RS Momentum","RS Rating","Quadrant"]].sort_values("RS Trend",ascending=False),use_container_width=True,hide_index=True)
with t[1]:
    st.subheader("Top 20 Strongest Stocks — Daily + Weekly")
    if not xd.empty and not xw.empty:
        a=xd[["Ticker","RS Trend","RS Momentum","RS Rating"]].rename(columns={"RS Trend":"Daily RS","RS Momentum":"Daily Momentum","RS Rating":"Daily Rating"})
        b=xw[["Ticker","RS Trend","RS Momentum","RS Rating"]].rename(columns={"RS Trend":"Weekly RS","RS Momentum":"Weekly Momentum","RS Rating":"Weekly Rating"})
        z=a.merge(b,on="Ticker").merge(univ,on="Ticker")
        z["Both TF Strong"]=(z["Daily RS"]>=100)&(z["Daily Momentum"]>=100)&(z["Weekly RS"]>=100)&(z["Weekly Momentum"]>=100)
        z["Combined RS Score"]=((z["Daily Rating"]+z["Weekly Rating"])/2).round(1)
        z=z.sort_values(["Both TF Strong","Combined RS Score"],ascending=False).head(20)
        st.metric("Stocks strong on both timeframes",int(((a.merge(b,on="Ticker")["Daily RS"]>=100)&(a.merge(b,on="Ticker")["Daily Momentum"]>=100)&(a.merge(b,on="Ticker")["Weekly RS"]>=100)&(a.merge(b,on="Ticker")["Weekly Momentum"]>=100)).sum()))
        st.dataframe(z[["Stock","Ticker","Sector","Daily RS","Weekly RS","Daily Rating","Weekly Rating","Combined RS Score","Both TF Strong"]],use_container_width=True,hide_index=True)
        st.download_button("Download Top 20 CSV",z.to_csv(index=False).encode(),"top20_rs_stocks.csv","text/csv")
    else:st.info("Insufficient daily/weekly history.")
with t[2]:
    st.subheader("Top 5 Stocks in Each Leading Sector")
    if not sec.empty and not stk.empty:
        for s in sec.loc[sec.Quadrant=="Leading","Sector"]:
            st.markdown("**"+s+"**")
            part=stk[stk.Sector==s].sort_values("RS Trend",ascending=False).head(5)
            if part.empty:st.caption("No matching constituents in uploaded universe.")
            else:st.dataframe(part[["Stock","Ticker","RS Trend","RS Momentum","RS Rating"]],use_container_width=True,hide_index=True)
    else:st.info("Sector/stock data unavailable.")
with t[3]:
    st.subheader("20-bar Breakout + Volume")
    if not stk.empty:
        br=stk[stk["Breakout + Volume"]].sort_values("RS Rating",ascending=False)
        st.caption("Close above previous 20 bars' high AND volume ≥ 1.5× previous 20-bar average.")
        st.dataframe(br[["Stock","Ticker","Sector","RS Rating","RS Trend","Volume vs 20-bar Avg"]],use_container_width=True,hide_index=True)
        if br.empty:st.info("No matching stocks in current universe/timeframe.")
with t[4]:
    st.markdown("""- RS Trend = stock/benchmark ratio rebased to 100 at lookback start.\n- RS Momentum = relative ratio change over about one-quarter of lookback.\n- RS Rating = percentile rank within scanned universe (not an official rating).\n- Dual timeframe strong = Daily and Weekly RS Trend and Momentum all ≥100.\n- Breakout + Volume = close above prior 20 bars high and volume ≥1.5× prior 20-bar average.""")
    st.warning("Bundled universe is a limited sample, not all NSE stocks. Upload a maintained NSE universe CSV for broader coverage. Data is from Yahoo Finance, not exchange-certified or guaranteed live. Scanner signals are research filters, not buy/sell advice.")
st.caption("NSE RS Scanner Pro V2 • Yahoo Finance data • "+date.today().isoformat())
