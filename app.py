import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta

st.set_page_config(page_title="Idris | Investment Intelligence", page_icon="📈", layout="wide")

# ---------- Visual style ----------
st.markdown("""
<style>
.stApp {background: radial-gradient(circle at 85% 0%, #102c2a 0%, #07111f 38%, #050b15 100%); color:#e8eef7;}
[data-testid="stSidebar"] {background:linear-gradient(180deg,#071321,#081b25); border-right:1px solid #183b43;}
h1,h2,h3 {color:#f3f7fb;}
div[data-testid="stMetric"] {background:linear-gradient(145deg,#102b31,#0b1928); border:1px solid #1c4c45; padding:14px; border-radius:14px;}
div[data-testid="stMetric"] label {color:#9bb3bc;}
div[data-testid="stMetric"] [data-testid="stMetricValue"] {color:#39e58c;}
.stButton>button {background:linear-gradient(90deg,#00b85c,#38e58c); color:#03140d; border:0; border-radius:10px; font-weight:700;}
div[data-testid="stAlert"] {border-radius:12px;}
.small-muted {color:#91a5b5;font-size:0.85rem;}
.panel {background:rgba(12,28,43,.88);border:1px solid #1d3949;border-radius:15px;padding:16px;}
</style>
""", unsafe_allow_html=True)

st.sidebar.markdown("# 📈 Idris")
st.sidebar.caption("Smarter Analysis. Better Decisions.")
page = st.sidebar.radio("NAVIGATION", ["Overview", "DCF Analysis", "Technical Analysis", "About"])
st.sidebar.markdown("---")
st.sidebar.caption("Data: Yahoo Finance via yfinance")
st.sidebar.caption("For research and education only.")

st.title("IDRIS  |  INVESTMENT INTELLIGENCE")
st.caption("Fundamental valuation • Market capitalization • Technical analysis")

with st.sidebar:
    ticker_input = st.text_input("Stock ticker", value="NVDA").strip().upper()
    period = st.selectbox("Chart period", ["1y", "2y", "5y", "10y"], index=0)
    run = st.button("ANALYZE STOCK", use_container_width=True)

if "analyze" not in st.session_state:
    st.session_state.analyze = True
if run:
    st.session_state.analyze = True

ticker_symbol = ticker_input if ticker_input else "NVDA"

@st.cache_data(ttl=900, show_spinner=False)
def load_stock(symbol, chart_period):
    t = yf.Ticker(symbol)
    hist = t.history(period=chart_period, auto_adjust=True)
    info = t.get_info()
    cashflow = t.cashflow
    financials = t.financials
    return hist, info, cashflow, financials

def num(value, default=np.nan):
    try:
        x = float(value)
        return x if np.isfinite(x) else default
    except Exception:
        return default

def fmt_money(x):
    if not np.isfinite(x): return "N/A"
    a = abs(x)
    if a >= 1e12: return f"${x/1e12:,.2f}T"
    if a >= 1e9: return f"${x/1e9:,.2f}B"
    if a >= 1e6: return f"${x/1e6:,.2f}M"
    return f"${x:,.2f}"

def get_row(df, candidates):
    if df is None or df.empty: return None
    for idx in df.index:
        label = str(idx).lower()
        if any(c in label for c in candidates):
            vals = pd.to_numeric(df.loc[idx], errors="coerce").dropna()
            if len(vals): return vals.sort_index(ascending=False)
    return None

def dcf_value(start_fcf, growth, wacc, terminal_growth, years, shares, cash, debt):
    if not all(np.isfinite(x) for x in [start_fcf, growth, wacc, terminal_growth, shares, cash, debt]):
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
    equity_value = pv + pv_terminal + cash - debt
    return equity_value / shares

def classify_pattern(df):
    if len(df) < 60: return "Yetarli tarixiy ma’lumot yo‘q"
    x = df.tail(90).copy()
    highs = x["High"].rolling(5, center=True).max()
    lows = x["Low"].rolling(5, center=True).min()
    hi_idx = np.where(x["High"].values == highs.values)[0]
    lo_idx = np.where(x["Low"].values == lows.values)[0]
    hi_vals = x["High"].iloc[hi_idx[-4:]] if len(hi_idx) else pd.Series(dtype=float)
    lo_vals = x["Low"].iloc[lo_idx[-4:]] if len(lo_idx) else pd.Series(dtype=float)
    if len(hi_vals) >= 2 and len(lo_vals) >= 2:
        h_change = (hi_vals.iloc[-1] / hi_vals.iloc[0] - 1) if hi_vals.iloc[0] else 0
        l_change = (lo_vals.iloc[-1] / lo_vals.iloc[0] - 1) if lo_vals.iloc[0] else 0
        if abs(h_change) < .035 and l_change > .04: return "Ascending Triangle ehtimoli"
        if abs(l_change) < .035 and h_change < -.04: return "Descending Triangle ehtimoli"
        if h_change > .04 and l_change > .04: return "Rising Channel ehtimoli"
        if h_change < -.04 and l_change < -.04: return "Falling Channel ehtimoli"
    return "Aniq klassik pattern tasdiqlanmadi"

try:
    with st.spinner(f"{ticker_symbol} ma’lumotlari yuklanmoqda..."):
        hist, info, cashflow, financials = load_stock(ticker_symbol, period)

    if hist.empty:
        st.error("Ticker topilmadi yoki tarixiy narx ma’lumoti mavjud emas. Masalan: AAPL, MSFT, NVDA.")
        st.stop()

    price = num(hist["Close"].dropna().iloc[-1])
    prev_price = num(hist["Close"].dropna().iloc[-2]) if len(hist) > 1 else np.nan
    day_change = (price / prev_price - 1) * 100 if np.isfinite(prev_price) and prev_price else np.nan
    shares = num(info.get("sharesOutstanding"))
    market_cap = num(info.get("marketCap"), price * shares if np.isfinite(shares) else np.nan)
    cash = num(info.get("totalCash"), 0.0)
    debt = num(info.get("totalDebt"), 0.0)
    company = info.get("longName") or info.get("shortName") or ticker_symbol
    sector = info.get("sector", "N/A")
    currency = info.get("currency", "USD")
    target = num(info.get("targetMeanPrice"))
    recommendation = info.get("recommendationKey", "N/A")
    revenue_growth = num(info.get("revenueGrowth"))
    analyst_growth = num(info.get("earningsGrowth"))
    trailing_pe = num(info.get("trailingPE"))
    beta = num(info.get("beta"))

    st.markdown(f"## {company}  `{ticker_symbol}`")
    st.markdown(f"<span class='small-muted'>{sector} · {info.get('industry','Industry not listed')} · Currency: {currency}</span>", unsafe_allow_html=True)
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Current price", f"{currency} {price:,.2f}", f"{day_change:+.2f}%" if np.isfinite(day_change) else None)
    c2.metric("Market capitalization", fmt_money(market_cap))
    c3.metric("Analyst mean target", f"{currency} {target:,.2f}" if np.isfinite(target) else "N/A")
    c4.metric("Analyst recommendation", str(recommendation).replace("_"," ").title())

    # Market cap historical approximation and next-year scenario
    st.markdown("### Market capitalization")
    mc1,mc2,mc3 = st.columns(3)
    hist_close = hist["Close"].dropna()
    one_year_ago_price = num(hist_close.iloc[0]) if len(hist_close) else np.nan
    one_year_return = (price / one_year_ago_price - 1) * 100 if np.isfinite(one_year_ago_price) and one_year_ago_price else np.nan
    old_mc = market_cap * one_year_ago_price / price if np.isfinite(market_cap) and price else np.nan
    mc1.metric("Taxminiy 1 yil oldingi market cap", fmt_money(old_mc))
    mc2.metric("1 yillik market cap o‘zgarishi", f"{one_year_return:+.2f}%" if np.isfinite(one_year_return) else "N/A")
    if np.isfinite(market_cap) and np.isfinite(target) and price > 0:
        next_mc_target = market_cap * target / price
        mc3.metric("Target asosidagi 12 oylik ssenariy", fmt_money(next_mc_target), f"{(target/price-1)*100:+.1f}%")
    else:
        mc3.metric("12 oylik ssenariy", "N/A", "Analyst target mavjud emas")

    st.caption("Eslatma: 1 yil oldingi market cap tarixiy aksiyalar soni bilan emas, bugungi shares outstanding o‘zgarmagan deb taxmin qilib hisoblanadi. 12 oylik qiymat kompaniyaning rasmiy va’dasi emas; analitik target narxiga asoslangan taxminiy ssenariy.")
    if page in ["Overview", "DCF Analysis"]:
        st.markdown("### DCF valuation — ikki model")
        with st.expander("DCF taxminlarini o‘zgartirish", expanded=True):
            a,b,c,d = st.columns(4)
            wacc_pct = a.slider("WACC (%)", 5.0, 20.0, 9.0, 0.5)
            growth_pct = b.slider("FCF yillik o‘sishi (%)", -10.0, 40.0, 12.0, 1.0)
            terminal_pct = c.slider("Terminal growth (%)", 0.0, 5.0, 2.5, 0.25)
            years = d.selectbox("Prognoz muddati", [5,7,10], index=2)
            e,f = st.columns(2)
            revenue_growth_assumption = e.slider("Revenue yillik o‘sishi (%)", -10.0, 40.0, float(np.clip((revenue_growth*100 if np.isfinite(revenue_growth) else 10),-10,40)), 1.0)
            fcf_margin_assumption = f.slider("Kelajakdagi FCF margin (%)", -10.0, 50.0, 18.0, 1.0)

        fcf_row = get_row(cashflow, ["free cash flow"])
        if fcf_row is None:
            op_cf = get_row(cashflow, ["operating cash flow", "total cash from operating"])
            capex = get_row(cashflow, ["capital expenditure", "capital expenditures"])
            if op_cf is not None and capex is not None:
                base_fcf = num(op_cf.iloc[0]) + num(capex.iloc[0])
            else: base_fcf = np.nan
        else: base_fcf = num(fcf_row.iloc[0])
        revenue_row = get_row(financials, ["total revenue", "operating revenue"])
        revenue = num(revenue_row.iloc[0]) if revenue_row is not None else np.nan
        if not np.isfinite(base_fcf) and np.isfinite(revenue):
            base_fcf = revenue * (fcf_margin_assumption/100)
        revenue_based_fcf = revenue * (fcf_margin_assumption/100) if np.isfinite(revenue) else np.nan
        wacc = wacc_pct/100
        terminal = terminal_pct/100
        fcf_growth = growth_pct/100
        rev_growth = revenue_growth_assumption/100
        rev_dcf = dcf_value(revenue_based_fcf, rev_growth, wacc, terminal, years, shares, cash, debt)
        fcf_dcf = dcf_value(base_fcf, fcf_growth, wacc, terminal, years, shares, cash, debt)
        d1,d2,d3 = st.columns(3)
        d1.metric("Revenue-based DCF", f"{currency} {rev_dcf:,.2f}" if np.isfinite(rev_dcf) else "N/A")
        d2.metric("FCF-based DCF", f"{currency} {fcf_dcf:,.2f}" if np.isfinite(fcf_dcf) else "N/A")
        avg_dcf = np.nanmean([rev_dcf, fcf_dcf]) if np.isfinite(rev_dcf) or np.isfinite(fcf_dcf) else np.nan
        upside = (avg_dcf/price-1)*100 if np.isfinite(avg_dcf) and price else np.nan
        d3.metric("Ikki model o‘rtachasi", f"{currency} {avg_dcf:,.2f}" if np.isfinite(avg_dcf) else "N/A", f"{upside:+.1f}%" if np.isfinite(upside) else None)
        if np.isfinite(avg_dcf):
            st.progress(float(np.clip((upside+50)/150,0,1)))
            if upside > 15: st.success("Model taxminlariga ko‘ra aksiya ichki qiymatdan past savdolanishi mumkin.")
            elif upside < -15: st.warning("Model taxminlariga ko‘ra aksiya qimmat baholangan bo‘lishi mumkin.")
            else: st.info("Model taxminlariga ko‘ra aksiya qiymati hozirgi narxga yaqin.")
        st.caption("DCF natijasi taxminlarga juda sezgir. Bu avtomatik hisob-kitob investitsiya tavsiyasi emas; moliyaviy hisobotlar va taxminlarni tekshiring.")

    if page in ["Overview", "Technical Analysis"]:
        st.markdown("### Technical analysis")
        ta = hist.copy()
        ta["EMA20"] = ta["Close"].ewm(span=20, adjust=False).mean()
        ta["EMA50"] = ta["Close"].ewm(span=50, adjust=False).mean()
        ta["EMA200"] = ta["Close"].ewm(span=200, adjust=False).mean()
        delta = ta["Close"].diff()
        gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
        loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
        rs = gain / loss.replace(0,np.nan)
        ta["RSI"] = 100 - (100/(1+rs))
        ema12 = ta["Close"].ewm(span=12, adjust=False).mean()
        ema26 = ta["Close"].ewm(span=26, adjust=False).mean()
        ta["MACD"] = ema12-ema26
        ta["Signal"] = ta["MACD"].ewm(span=9, adjust=False).mean()
        last = ta.iloc[-1]
        trend = "Bullish" if last["EMA20"] > last["EMA50"] > last["EMA200"] else ("Bearish" if last["EMA20"] < last["EMA50"] < last["EMA200"] else "Mixed / sideways")
        pattern = classify_pattern(ta)
        rsi_value = num(last["RSI"])
        t1,t2,t3,t4 = st.columns(4)
        t1.metric("Trend", trend)
        t2.metric("RSI (14)", f"{rsi_value:.1f}" if np.isfinite(rsi_value) else "N/A")
        t3.metric("MACD", "Bullish" if last["MACD"] > last["Signal"] else "Bearish")
        t4.metric("Detected chart pattern", pattern)
        fig = go.Figure(data=[go.Candlestick(x=ta.index, open=ta["Open"], high=ta["High"], low=ta["Low"], close=ta["Close"], name="Price")])
        fig.add_trace(go.Scatter(x=ta.index,y=ta["EMA20"],name="EMA 20",line=dict(color="#29e887",width=1.5)))
        fig.add_trace(go.Scatter(x=ta.index,y=ta["EMA50"],name="EMA 50",line=dict(color="#f5a623",width=1.5)))
        fig.add_trace(go.Scatter(x=ta.index,y=ta["EMA200"],name="EMA 200",line=dict(color="#a78bfa",width=1.5)))
        fig.update_layout(template="plotly_dark",paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(5,15,25,.7)",height=520,xaxis_rangeslider_visible=False,margin=dict(l=10,r=10,t=30,b=10),legend=dict(orientation="h"))
        st.plotly_chart(fig,use_container_width=True)
        st.markdown(f"**Pattern izohi:** {pattern}. Bu avtomatik taxminiy aniqlash; pattern tasdiqlangan signal emas.")
        if rsi_value >= 70: st.warning("RSI 70 dan yuqori: narx qisqa muddatda haddan tashqari xarid qilingan bo‘lishi mumkin.")
        elif rsi_value <= 30: st.info("RSI 30 dan past: narx qisqa muddatda haddan tashqari sotilgan bo‘lishi mumkin.")
        else: st.write("RSI 30–70 oralig‘ida.")

    if page == "About":
        st.markdown("### Idris haqida")
        st.write("Idris aksiyalarni DCF, market capitalization va texnik indikatorlar orqali o‘rganish uchun yaratilgan tahlil panelidir.")
        st.warning("Yahoo Finance ma’lumotlari kechikishi, yetishmasligi yoki o‘zgarishi mumkin. DCF va pattern natijalari taxminiy; bu moliyaviy maslahat emas.")

except Exception as err:
    st.error(f"Ma’lumotlarni olish yoki hisoblashda xatolik: {err}")
    st.info("Ticker to‘g‘ri yozilganini tekshiring. Masalan: AAPL, MSFT, NVDA, AMD. Birozdan keyin qayta urinib ko‘ring.")
      
