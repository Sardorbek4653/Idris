import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timezone

# ============================================================
# IDRIS | INVESTMENT INTELLIGENCE V2
# ============================================================
st.set_page_config(
    page_title="Idris | Investment Intelligence",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
.stApp {background:radial-gradient(circle at 85% 0%,#102c2a 0%,#07111f 38%,#050b15 100%);color:#e8eef7;}
[data-testid="stSidebar"] {background:linear-gradient(180deg,#071321,#081b25);border-right:1px solid #183b43;}
h1,h2,h3 {color:#f3f7fb;}
div[data-testid="stMetric"] {background:linear-gradient(145deg,#102b31,#0b1928);border:1px solid #1c4c45;padding:13px;border-radius:14px;}
div[data-testid="stMetric"] label {color:#9bb3bc;}
div[data-testid="stMetric"] [data-testid="stMetricValue"] {color:#39e58c;}
.stButton>button {background:linear-gradient(90deg,#00b85c,#38e58c);color:#03140d;border:0;border-radius:10px;font-weight:700;}
.small-muted {color:#91a5b5;font-size:.85rem;}
</style>
""", unsafe_allow_html=True)

# ---------------------- Helpers ----------------------
def safe_num(value, default=np.nan):
    try:
        if value is None:
            return default
        x = float(value)
        return x if np.isfinite(x) else default
    except Exception:
        return default

def fmt_money(x, currency="$"):
    if not np.isfinite(x):
        return "N/A"
    a = abs(x)
    if a >= 1e12:
        return f"{currency}{x/1e12:,.2f}T"
    if a >= 1e9:
        return f"{currency}{x/1e9:,.2f}B"
    if a >= 1e6:
        return f"{currency}{x/1e6:,.2f}M"
    return f"{currency}{x:,.2f}"

def fmt_pct(x, digits=1):
    return f"{x:+.{digits}f}%" if np.isfinite(x) else "N/A"

def first_num(mapping, keys, default=np.nan):
    if not isinstance(mapping, dict):
        return default
    for key in keys:
        value = safe_num(mapping.get(key))
        if np.isfinite(value):
            return value
    return default

def get_row(frame, candidates):
    if frame is None or not isinstance(frame, pd.DataFrame) or frame.empty:
        return None
    for idx in frame.index:
        label = str(idx).lower()
        if any(c in label for c in candidates):
            vals = pd.to_numeric(frame.loc[idx], errors="coerce").dropna()
            if not vals.empty:
                return vals.sort_index(ascending=False)
    return None

def latest_row_value(frame, candidates):
    row = get_row(frame, candidates)
    return safe_num(row.iloc[0]) if row is not None and len(row) else np.nan

def dcf_per_share(start_fcf, growth, wacc, terminal_growth, years, shares, cash, debt):
    vals = [start_fcf, growth, wacc, terminal_growth, shares, cash, debt]
    if not all(np.isfinite(v) for v in vals):
        return np.nan
    if shares <= 0 or wacc <= terminal_growth or wacc <= 0:
        return np.nan
    pv = 0.0
    fcf = start_fcf
    for yr in range(1, years + 1):
        fcf *= (1 + growth)
        pv += fcf / ((1 + wacc) ** yr)
    terminal = fcf * (1 + terminal_growth) / (wacc - terminal_growth)
    pv_terminal = terminal / ((1 + wacc) ** years)
    return (pv + pv_terminal + cash - debt) / shares

def safe_frame(value):
    return value if isinstance(value, pd.DataFrame) else pd.DataFrame()

@st.cache_data(ttl=900, show_spinner=False)
def fetch_stock(symbol, period):
    ticker = yf.Ticker(symbol)
    hist = ticker.history(period=period, auto_adjust=True)
    one_year = ticker.history(period="1y", auto_adjust=True)
    try:
        info = ticker.get_info() or {}
    except Exception:
        try:
            info = ticker.info or {}
        except Exception:
            info = {}
    try:
        fast = dict(ticker.fast_info)
    except Exception:
        fast = {}
    frames = {}
    for key in ["cashflow", "financials", "balance_sheet", "quarterly_financials",
                "quarterly_cashflow", "recommendations", "recommendations_summary",
                "insider_transactions", "insider_purchases", "institutional_holders",
                "major_holders", "calendar", "earnings_dates", "sustainability"]:
        try:
            frames[key] = getattr(ticker, key)
        except Exception:
            frames[key] = pd.DataFrame()
    try:
        targets = ticker.analyst_price_targets or {}
    except Exception:
        targets = {}
    return hist, one_year, info, fast, frames, targets

def add_indicators(data):
    d = data.copy()
    close = d["Close"]
    d["EMA20"] = close.ewm(span=20, adjust=False).mean()
    d["EMA50"] = close.ewm(span=50, adjust=False).mean()
    d["EMA200"] = close.ewm(span=200, adjust=False).mean()
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    d["RSI"] = 100 - 100/(1+rs)
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    d["MACD"] = ema12 - ema26
    d["MACD_Signal"] = d["MACD"].ewm(span=9, adjust=False).mean()
    d["MACD_Hist"] = d["MACD"] - d["MACD_Signal"]
    d["BB_Mid"] = close.rolling(20).mean()
    std = close.rolling(20).std()
    d["BB_Upper"] = d["BB_Mid"] + 2*std
    d["BB_Lower"] = d["BB_Mid"] - 2*std
    tr = pd.concat([
        d["High"]-d["Low"],
        (d["High"]-d["Close"].shift()).abs(),
        (d["Low"]-d["Close"].shift()).abs()
    ], axis=1).max(axis=1)
    d["ATR14"] = tr.rolling(14).mean()
    low14 = d["Low"].rolling(14).min()
    high14 = d["High"].rolling(14).max()
    d["Stoch_K"] = 100*(d["Close"]-low14)/(high14-low14).replace(0,np.nan)
    d["Stoch_D"] = d["Stoch_K"].rolling(3).mean()
    d["Volume_Avg20"] = d["Volume"].rolling(20).mean()
    return d

def pattern_hint(data):
    if len(data) < 60:
        return "Pattern aniqlash uchun tarix yetarli emas"
    x = data.tail(90)
    highs = x["High"].rolling(5, center=True).max()
    lows = x["Low"].rolling(5, center=True).min()
    hi = x.loc[x["High"].eq(highs), "High"].tail(4)
    lo = x.loc[x["Low"].eq(lows), "Low"].tail(4)
    if len(hi) >= 2 and len(lo) >= 2:
        hc = hi.iloc[-1]/hi.iloc[0]-1 if hi.iloc[0] else 0
        lc = lo.iloc[-1]/lo.iloc[0]-1 if lo.iloc[0] else 0
        if abs(hc) < .035 and lc > .04: return "Ascending Triangle ehtimoli"
        if abs(lc) < .035 and hc < -.04: return "Descending Triangle ehtimoli"
        if hc > .04 and lc > .04: return "Rising Channel ehtimoli"
        if hc < -.04 and lc < -.04: return "Falling Channel ehtimoli"
    return "Aniq klassik pattern topilmadi"

def calc_risk(data, beta):
    close = data["Close"].dropna()
    returns = close.pct_change().dropna()
    vol = returns.std()*np.sqrt(252)*100 if len(returns) > 10 else np.nan
    peak = close.cummax()
    drawdown = ((close/peak)-1)*100
    max_dd = drawdown.min() if len(drawdown) else np.nan
    var95 = np.percentile(returns, 5)*100 if len(returns) > 30 else np.nan
    score = 50
    if np.isfinite(vol):
        score += 1.0*(vol-30)
    if np.isfinite(max_dd):
        score += 0.35*abs(max_dd)
    if np.isfinite(beta):
        score += 8*(beta-1)
    score = float(np.clip(score, 0, 100))
    label = "Past" if score < 35 else "O‘rta" if score < 65 else "Yuqori"
    return vol, max_dd, var95, score, label

# ---------------------- Sidebar ----------------------
st.sidebar.markdown("# 📈 Idris")
st.sidebar.caption("Smarter Analysis. Better Decisions.")
pages = [
    "Overview", "DCF Valuation", "Growth Forecast", "Competitors",
    "Insider & Institutional", "Technical Analysis", "Catalyst Calendar",
    "Risk Analysis", "About"
]
page = st.sidebar.radio("NAVIGATION", pages)
st.sidebar.markdown("---")
ticker_input = st.sidebar.text_input("Stock ticker", value="ALAB").strip().upper()
chart_period = st.sidebar.selectbox("Chart period", ["1y", "2y", "5y", "10y"], index=1)
analyze = st.sidebar.button("ANALYZE STOCK", use_container_width=True)
st.sidebar.caption("Yahoo Finance orqali. Ma’lumotlar kechikishi yoki ayrim maydonlar bo‘sh bo‘lishi mumkin.")
st.title("IDRIS  |  INVESTMENT INTELLIGENCE")
st.caption("Fundamental valuation • Growth • Ownership • Catalysts • Technical & Risk")

ticker_symbol = ticker_input or "ALAB"

# ---------------------- Load ----------------------
try:
    with st.spinner(f"{ticker_symbol} ma’lumotlari yuklanmoqda..."):
        hist, hist_1y, info, fast, frames, targets = fetch_stock(ticker_symbol, chart_period)

    if hist is None or hist.empty or hist["Close"].dropna().empty:
        st.error("Ticker topilmadi yoki narx tarixi mavjud emas. Masalan: AAPL, MSFT, NVDA, ALAB.")
        st.stop()

    close = hist["Close"].dropna()
    price = safe_num(close.iloc[-1])
    prev = safe_num(close.iloc[-2]) if len(close) > 1 else np.nan
    day_change = (price/prev-1)*100 if np.isfinite(prev) and prev else np.nan
    currency = info.get("currency") or fast.get("currency") or "USD"
    cs = "$" if currency == "USD" else currency + " "
    company = info.get("longName") or info.get("shortName") or ticker_symbol
    sector = info.get("sector") or "N/A"
    industry = info.get("industry") or "N/A"

    shares = first_num(info, ["sharesOutstanding", "impliedSharesOutstanding"])
    if not np.isfinite(shares): shares = first_num(fast, ["shares"])
    market_cap = first_num(info, ["marketCap"])
    if not np.isfinite(market_cap): market_cap = first_num(fast, ["market_cap"])
    if not np.isfinite(market_cap) and np.isfinite(shares): market_cap = price*shares
    if not np.isfinite(shares) and np.isfinite(market_cap) and price > 0: shares = market_cap/price

    cash = first_num(info, ["totalCash"])
    debt = first_num(info, ["totalDebt"])
    cash = cash if np.isfinite(cash) else 0.0
    debt = debt if np.isfinite(debt) else 0.0
    target = first_num(info, ["targetMeanPrice"])
    if not np.isfinite(target): target = first_num(targets, ["mean", "median"])
    beta = safe_num(info.get("beta"))
    revenue_growth = safe_num(info.get("revenueGrowth"))
    earnings_growth = safe_num(info.get("earningsGrowth"))
    recommendation = info.get("recommendationKey") or "N/A"

    st.markdown(f"## {company}  `{ticker_symbol}`")
    st.markdown(f"<span class='small-muted'>{sector} · {industry} · Currency: {currency}</span>", unsafe_allow_html=True)
    m1,m2,m3,m4 = st.columns(4)
    m1.metric("Current price", f"{cs}{price:,.2f}", fmt_pct(day_change))
    m2.metric("Market capitalization", fmt_money(market_cap, cs))
    m3.metric("Analyst mean target", f"{cs}{target:,.2f}" if np.isfinite(target) else "N/A")
    m4.metric("Analyst recommendation", str(recommendation).replace("_"," ").title())

    # Shared financial data
    cashflow = safe_frame(frames.get("cashflow"))
    financials = safe_frame(frames.get("financials"))
    balance = safe_frame(frames.get("balance_sheet"))
    revenue = latest_row_value(financials, ["total revenue", "operating revenue"])
    fcf = latest_row_value(cashflow, ["free cash flow"])
    if not np.isfinite(fcf):
        opcf = latest_row_value(cashflow, ["operating cash flow", "total cash from operating"])
        capex = latest_row_value(cashflow, ["capital expenditure", "capital expenditures"])
        if np.isfinite(opcf) and np.isfinite(capex):
            fcf = opcf + capex
    if not np.isfinite(cash):
        cash = latest_row_value(balance, ["cash and cash equivalents", "cash cash equivalents"])
    if not np.isfinite(debt):
        debt = latest_row_value(balance, ["total debt", "long term debt"])
    if not np.isfinite(cash): cash = 0.0
    if not np.isfinite(debt): debt = 0.0

    # ---------------------- Overview ----------------------
    if page == "Overview":
        st.subheader("Company snapshot")
        a,b,c,d = st.columns(4)
        a.metric("Revenue growth (reported)", fmt_pct(revenue_growth*100) if np.isfinite(revenue_growth) else "N/A")
        b.metric("Earnings growth (reported)", fmt_pct(earnings_growth*100) if np.isfinite(earnings_growth) else "N/A")
        c.metric("Trailing P/E", f"{safe_num(info.get('trailingPE')):.2f}" if np.isfinite(safe_num(info.get('trailingPE'))) else "N/A")
        d.metric("Beta", f"{beta:.2f}" if np.isfinite(beta) else "N/A")

        hist_close_1y = hist_1y["Close"].dropna() if hist_1y is not None and not hist_1y.empty else pd.Series(dtype=float)
        old_price = safe_num(hist_close_1y.iloc[0]) if len(hist_close_1y) else np.nan
        one_year_return = (price/old_price-1)*100 if np.isfinite(old_price) and old_price else np.nan
        old_cap = market_cap*old_price/price if np.isfinite(market_cap) and price else np.nan
        st.subheader("Market capitalization & 1-year performance")
        x1,x2,x3 = st.columns(3)
        x1.metric("Approx. market cap 1Y ago", fmt_money(old_cap, cs))
        x2.metric("Share-price return 1Y", fmt_pct(one_year_return))
        x3.metric("12M analyst-target scenario", fmt_money(market_cap*target/price, cs) if np.isfinite(market_cap) and np.isfinite(target) and price else "N/A")
        st.caption("Tarixiy market cap bugungi aksiyalar soni o‘zgarmagan deb taxmin qiladi. Target asosidagi qiymat rasmiy kompaniya prognozi emas.")
        st.subheader("Key indicators")
        technical = add_indicators(hist)
        latest = technical.iloc[-1]
        trend = "Bullish" if latest.EMA20 > latest.EMA50 > latest.EMA200 else "Bearish" if latest.EMA20 < latest.EMA50 < latest.EMA200 else "Mixed"
        q1,q2,q3 = st.columns(3)
        q1.metric("EMA trend", trend)
        q2.metric("RSI (14)", f"{latest.RSI:.1f}" if np.isfinite(latest.RSI) else "N/A")
        q3.metric("Chart pattern (heuristic)", pattern_hint(technical))
        st.info("Batafsil DCF, raqobatchilar, insiderlar, katalizatorlar va risk bo‘limlari chap menyuda.")

    # ---------------------- DCF scenarios ----------------------
    if page == "DCF Valuation":
        st.subheader("DCF Valuation — Bear / Base / Bull")
        st.caption("Uchala natija ham foydalanuvchi taxminlariga bog‘liq. Bu avtomatik investitsiya tavsiyasi emas.")
        with st.expander("Model taxminlari", expanded=True):
            c1,c2,c3,c4 = st.columns(4)
            years = c1.selectbox("Forecast years", [5,7,10], index=2)
            margin = c2.slider("FCF margin of revenue (%)", -10.0, 50.0, 18.0, 1.0)
            base_growth = c3.slider("Base FCF growth (%)", -10.0, 40.0, 12.0, 1.0)
            base_wacc = c4.slider("Base WACC (%)", 5.0, 20.0, 9.0, .5)
            t1,t2,t3 = st.columns(3)
            terminal_g = t1.slider("Terminal growth (%)", 0.0, 5.0, 2.5, .25)
            bear_growth_adj = t2.slider("Bear growth adjustment (pp)", -30.0, 0.0, -10.0, 1.0)
            bull_growth_adj = t3.slider("Bull growth adjustment (pp)", 0.0, 30.0, 10.0, 1.0)
        base_fcf = fcf if np.isfinite(fcf) else (revenue*margin/100 if np.isfinite(revenue) else np.nan)
        if not np.isfinite(shares) or shares <= 0:
            st.error("DCF uchun shares outstanding ma’lumoti topilmadi.")
        else:
            scenarios = [
                ("Bear", base_growth+bear_growth_adj, base_wacc+2.0),
                ("Base", base_growth, base_wacc),
                ("Bull", base_growth+bull_growth_adj, max(5.0,base_wacc-1.0))
            ]
            results = []
            for name,g,w in scenarios:
                value = dcf_per_share(base_fcf,g/100,w/100,terminal_g/100,years,shares,cash,debt)
                results.append({"Scenario":name,"FCF growth %":g,"WACC %":w,"Fair value":value,
                                "Upside %":(value/price-1)*100 if np.isfinite(value) and price else np.nan})
            df_scen = pd.DataFrame(results)
            st.dataframe(df_scen.style.format({"FCF growth %":"{:.1f}%","WACC %":"{:.1f}%","Fair value":f"{cs}{{:,.2f}}","Upside %":"{:+.1f}%"}), use_container_width=True, hide_index=True)
            valid = [r["Fair value"] for r in results if np.isfinite(r["Fair value"])]
            if valid:
                avg = float(np.mean(valid))
                st.metric("Average scenario value", f"{cs}{avg:,.2f}", fmt_pct((avg/price-1)*100))
            if not np.isfinite(fcf):
                st.warning("Reported FCF topilmadi: DCF bazasi revenue × siz tanlagan FCF margin orqali taxmin qilindi.")
            st.caption(f"Model bazasi: {fmt_money(base_fcf,cs)}. Cash/debt ma’lumoti bo‘lmasa, equity bridge uchun 0 qabul qilinadi; natijani hisobot bilan tekshiring.")

    # ---------------------- Growth forecast ----------------------
    if page == "Growth Forecast":
        st.subheader("Growth Forecast — 1 to 3 years")
        st.caption("Analitik EPS/revenue estimates mavjud bo‘lsa ko‘rsatiladi; aks holda foydalanuvchi taxminlari bilan ssenariy tuziladi.")
        est_rev_growth = safe_num(info.get("revenueGrowth"))
        est_eps_growth = safe_num(info.get("earningsGrowth"))
        g1,g2,g3 = st.columns(3)
        g1.metric("Latest reported revenue growth", fmt_pct(est_rev_growth*100) if np.isfinite(est_rev_growth) else "N/A")
        g2.metric("Latest reported earnings growth", fmt_pct(est_eps_growth*100) if np.isfinite(est_eps_growth) else "N/A")
        g3.metric("Analyst target upside", fmt_pct((target/price-1)*100) if np.isfinite(target) and price else "N/A")
        st.markdown("#### Your own growth assumptions")
        default_growth = float(np.clip(est_rev_growth*100 if np.isfinite(est_rev_growth) else 10,-50,100))
        annual_growth = st.slider("Annual revenue growth assumption (%)", -50.0, 100.0, default_growth, 1.0)
        start_revenue = revenue
        if np.isfinite(start_revenue):
            rows=[]
            for yr in [1,2,3]:
                projected = start_revenue*((1+annual_growth/100)**yr)
                rows.append({"Year":f"Year {yr}","Projected revenue":projected,"Growth assumption":annual_growth})
            forecast_df=pd.DataFrame(rows)
            st.dataframe(forecast_df.style.format({"Projected revenue":lambda x:fmt_money(x,cs),"Growth assumption":"{:.1f}%"}),use_container_width=True,hide_index=True)
            fig=go.Figure()
            fig.add_trace(go.Bar(x=forecast_df["Year"],y=forecast_df["Projected revenue"],name="Revenue scenario"))
            fig.update_layout(template="plotly_dark",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(5,15,25,.7)",height=350)
            st.plotly_chart(fig,use_container_width=True)
        else:
            st.warning("Revenue ma’lumoti olinmadi. Forecast jadvali uchun moliyaviy hisobot ma’lumoti kerak.")
        try:
            growth_est = yf.Ticker(ticker_symbol).growth_estimates
            if isinstance(growth_est,pd.DataFrame) and not growth_est.empty:
                st.markdown("#### Yahoo Finance growth estimates")
                st.dataframe(growth_est,use_container_width=True)
        except Exception:
            pass

    # ---------------------- Competitors ----------------------
    if page == "Competitors":
        st.subheader("Competitor Comparison")
        st.write("Raqobatchi tickerlarini vergul bilan kiriting. Masalan, ALAB uchun: MRVL, AVGO, CRDO. Bu ro‘yxat namunadir — haqiqiy raqobatni o‘zingiz tekshiring.")
        peer_text=st.text_input("Peer tickers",value="MRVL, AVGO, CRDO")
        peers=[x.strip().upper() for x in peer_text.split(",") if x.strip()]
        peers=[x for x in peers if x!=ticker_symbol][:8]
        rows=[]
        for symbol in [ticker_symbol]+peers:
            try:
                p=yf.Ticker(symbol)
                inf=p.get_info() or {}
                fi=dict(p.fast_info)
                px=first_num(inf,["currentPrice","regularMarketPrice"])
                if not np.isfinite(px): px=first_num(fi,["last_price","lastPrice"])
                cap=first_num(inf,["marketCap"])
                if not np.isfinite(cap): cap=first_num(fi,["market_cap"])
                rows.append({"Ticker":symbol,"Company":inf.get("shortName") or inf.get("longName") or symbol,
                    "Market Cap":cap,"Revenue Growth":safe_num(inf.get("revenueGrowth"))*100,
                    "P/E":safe_num(inf.get("trailingPE")),"EV/EBITDA":safe_num(inf.get("enterpriseToEbitda")),
                    "Profit Margin":safe_num(inf.get("profitMargins"))*100,"Beta":safe_num(inf.get("beta"))})
            except Exception as ex:
                rows.append({"Ticker":symbol,"Company":"Data unavailable","Market Cap":np.nan,"Revenue Growth":np.nan,"P/E":np.nan,"EV/EBITDA":np.nan,"Profit Margin":np.nan,"Beta":np.nan})
        comp=pd.DataFrame(rows)
        st.dataframe(comp.style.format({"Market Cap":lambda x:fmt_money(x,cs),"Revenue Growth":"{:+.1f}%","P/E":"{:.2f}","EV/EBITDA":"{:.2f}","Profit Margin":"{:+.1f}%","Beta":"{:.2f}"}),use_container_width=True,hide_index=True)
        st.caption("Peer tanlovi foydalanuvchi tomonidan kiritiladi. Ma’lumotlar Yahoo Finance'dan olinadi va bir xil hisobot davriga to‘g‘ri kelmasligi mumkin.")

    # ---------------------- Insider & institutional ----------------------
    if page == "Insider & Institutional":
        st.subheader("Insider & Institutional Activity")
        left,right=st.columns(2)
        insider=safe_frame(frames.get("insider_transactions"))
        with left:
            st.markdown("#### Insider transactions")
            if not insider.empty:
                st.dataframe(insider,use_container_width=True)
            else:
                st.info("Yahoo Finance hozir insider transaction jadvalini bermadi.")
            purchases=safe_frame(frames.get("insider_purchases"))
            if not purchases.empty:
                st.markdown("#### Insider purchases summary")
                st.dataframe(purchases,use_container_width=True)
        with right:
            holders=safe_frame(frames.get("institutional_holders"))
            st.markdown("#### Institutional holders")
            if not holders.empty:
                st.dataframe(holders,use_container_width=True)
            else:
                st.info("Institutional holder ma’lumoti mavjud emas.")
            major=safe_frame(frames.get("major_holders"))
            if not major.empty:
                st.markdown("#### Major holders")
                st.dataframe(major,use_container_width=True)
        st.caption("13F hisobotlari kechikib e’lon qilinadi; fond egaligi joriy kundagi real pozitsiyani anglatmaydi. Insider jadvali ham to‘liq bo‘lmasligi mumkin.")

    # ---------------------- Advanced technical ----------------------
    if page == "Technical Analysis":
        st.subheader("Advanced Technical Analysis")
        ta=add_indicators(hist)
        last=ta.iloc[-1]
        trend="Bullish" if last.EMA20>last.EMA50>last.EMA200 else "Bearish" if last.EMA20<last.EMA50<last.EMA200 else "Mixed / sideways"
        support=ta["Low"].tail(60).min()
        resistance=ta["High"].tail(60).max()
        volume_ratio=last["Volume"]/last["Volume_Avg20"] if safe_num(last["Volume_Avg20"])>0 else np.nan
        pattern=pattern_hint(ta)
        a,b,c,d,e=st.columns(5)
        a.metric("EMA trend",trend)
        b.metric("RSI 14",f"{last.RSI:.1f}" if np.isfinite(last.RSI) else "N/A")
        c.metric("MACD", "Bullish" if last.MACD>last.MACD_Signal else "Bearish")
        d.metric("ATR 14",f"{cs}{last.ATR14:.2f}" if np.isfinite(last.ATR14) else "N/A")
        e.metric("Volume / 20D avg",f"{volume_ratio:.2f}x" if np.isfinite(volume_ratio) else "N/A")
        s1,s2,s3=st.columns(3)
        s1.metric("60-session support (simple)",f"{cs}{support:.2f}")
        s2.metric("60-session resistance (simple)",f"{cs}{resistance:.2f}")
        s3.metric("Pattern heuristic",pattern)
        chart=go.Figure()
        chart.add_trace(go.Candlestick(x=ta.index,open=ta.Open,high=ta.High,low=ta.Low,close=ta.Close,name="Price"))
        for col,color in [("EMA20","#29e887"),("EMA50","#f5a623"),("EMA200","#a78bfa")]:
            chart.add_trace(go.Scatter(x=ta.index,y=ta[col],name=col,line=dict(color=color,width=1.4)))
        chart.add_trace(go.Scatter(x=ta.index,y=ta.BB_Upper,name="Bollinger upper",line=dict(color="#64748b",dash="dot")))
        chart.add_trace(go.Scatter(x=ta.index,y=ta.BB_Lower,name="Bollinger lower",line=dict(color="#64748b",dash="dot"),fill="tonexty",fillcolor="rgba(100,116,139,.08)"))
        chart.update_layout(template="plotly_dark",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(5,15,25,.7)",height=560,xaxis_rangeslider_visible=False,legend=dict(orientation="h"))
        st.plotly_chart(chart,use_container_width=True)
        rsi_fig=go.Figure()
        rsi_fig.add_trace(go.Scatter(x=ta.index,y=ta.RSI,name="RSI 14"))
        rsi_fig.add_hline(y=70,line_dash="dash"); rsi_fig.add_hline(y=30,line_dash="dash")
        rsi_fig.update_layout(template="plotly_dark",height=250,paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(rsi_fig,use_container_width=True)
        macd_fig=go.Figure()
        macd_fig.add_trace(go.Scatter(x=ta.index,y=ta.MACD,name="MACD"))
        macd_fig.add_trace(go.Scatter(x=ta.index,y=ta.MACD_Signal,name="Signal"))
        macd_fig.update_layout(template="plotly_dark",height=250,paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(macd_fig,use_container_width=True)
        if last.RSI>=70: st.warning("RSI 70 dan yuqori: overbought ehtimoli.")
        elif last.RSI<=30: st.info("RSI 30 dan past: oversold ehtimoli.")
        st.caption("Support/resistance 60 sessiya high/low asosidagi sodda darajalar. Pattern algoritmik taxmin, tasdiqlangan signal emas.")

    # ---------------------- Catalysts ----------------------
    if page == "Catalyst Calendar":
        st.subheader("Catalyst Calendar")
        st.caption("Yahoo Finance taqdim etgan kalendar va earnings ma’lumotlari. Barcha korporativ voqealar mavjud bo‘lmasligi mumkin.")
        cal=safe_frame(frames.get("calendar"))
        earnings=safe_frame(frames.get("earnings_dates"))
        if not cal.empty:
            st.markdown("#### Company calendar")
            st.dataframe(cal,use_container_width=True)
        else:
            st.info("Kompaniya kalendari hozir Yahoo Finance'dan olinmadi.")
        if not earnings.empty:
            st.markdown("#### Earnings dates")
            st.dataframe(earnings,use_container_width=True)
        else:
            st.info("Earnings sanalari mavjud emas.")
        st.markdown("#### Important catalyst checklist")
        st.write("Quyidagilarni kompaniyaning Investor Relations sayti va SEC hujjatlari orqali tekshiring:")
        st.markdown("- Quarterly earnings va guidance\n- Yangi mahsulot / texnologiya taqdimoti\n- Yirik mijoz yoki hamkorlik shartnomalari\n- Regulyator qarorlari va FDA (tegishli kompaniyalarda)\n- Kapital jalb qilish, qarz va aksiyalar chiqarilishi")
        st.warning("Bu ro‘yxat umumiy tekshiruv ro‘yxati, ticker uchun tasdiqlangan kelajak voqealari emas.")

    # ---------------------- Risk analysis ----------------------
    if page == "Risk Analysis":
        st.subheader("Risk Analysis")
        vol,max_dd,var95,risk_score,risk_label=calc_risk(hist,beta)
        debt_to_cash=debt/cash if cash>0 else np.nan
        net_debt=debt-cash if np.isfinite(debt) and np.isfinite(cash) else np.nan
        r1,r2,r3,r4=st.columns(4)
        r1.metric("Annualized volatility",fmt_pct(vol))
        r2.metric("Maximum drawdown",fmt_pct(max_dd))
        r3.metric("Daily VaR 95% (historical)",fmt_pct(var95))
        r4.metric("Model risk score",f"{risk_score:.0f}/100",risk_label)
        r5,r6,r7=st.columns(3)
        r5.metric("Beta",f"{beta:.2f}" if np.isfinite(beta) else "N/A")
        r6.metric("Net debt",fmt_money(net_debt,cs))
        r7.metric("Debt / cash",f"{debt_to_cash:.2f}x" if np.isfinite(debt_to_cash) else "N/A")
        st.progress(risk_score/100)
        st.markdown("#### Risk factors to review")
        factors=[]
        if np.isfinite(vol) and vol>50: factors.append("Yuqori tarixiy volatilitet.")
        if np.isfinite(max_dd) and max_dd<-30: factors.append("Tarixiy maksimal pasayish 30% dan katta.")
        if np.isfinite(beta) and beta>1.5: factors.append("Beta 1.5 dan yuqori — bozorga nisbatan sezgirlik yuqori.")
        if np.isfinite(net_debt) and net_debt>0: factors.append("Net debt musbat: qarz naqd puldan yuqori.")
        if not factors: factors.append("Oddiy avtomatik chegaralar bo‘yicha alohida ogohlantirish topilmadi; bu xavf yo‘q degani emas.")
        for factor in factors: st.write("• "+factor)
        st.caption("Risk score — Idris'ning soddalashtirilgan indikativ modeli, standart kredit reytingi yoki kelajak zarar ehtimoli emas. VaR tarixiy kunlik daromadlarga asoslangan.")

    if page == "About":
        st.subheader("Idris haqida")
        st.write("Idris aksiyalarni fundamental baholash, o‘sish ssenariylari, raqobatchilar, egalik tuzilmasi, katalizatorlar va texnik/risk ko‘rsatkichlari orqali o‘rganish uchun yaratilgan.")
        st.warning("Ma’lumotlar Yahoo Finance orqali olinadi; ayrim maydonlar bo‘sh, kechikkan yoki noto‘g‘ri tasniflangan bo‘lishi mumkin. Modellar taxminiy va investitsiya maslahati emas.")

except Exception as err:
    st.error(f"Ma’lumotlarni olish yoki hisoblashda xatolik: {err}")
    st.info("Ticker yozilishini tekshiring va birozdan keyin qayta urinib ko‘ring. Misollar: AAPL, MSFT, NVDA, ALAB.")
    
