
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import requests
from datetime import datetime, timedelta

# ==========================================
# IDRIS 2.0 - INSTITUTIONAL INTELLIGENCE
# ==========================================

st.set_page_config(
    page_title="IDRIS",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------- DESIGN ----------
st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg,#07111f,#0b1728);
    color: #e8f0fa;
}
section[data-testid="stSidebar"] {
    background: #091525;
    border-right: 1px solid #18334b;
}
h1,h2,h3 {
    color: #f0f6ff !important;
}
p, label, span {
    color: #c7d5e5;
}
div[data-testid="stMetric"] {
    background: #102238;
    border: 1px solid #1c4059;
    padding: 15px;
    border-radius: 12px;
}
div[data-testid="stMetricValue"] {
    color: #21e6a1;
}
.stButton button {
    background: #16c784;
    color: #06131c;
    border: none;
    border-radius: 8px;
    font-weight: bold;
}
.stButton button:hover {
    background: #21e6a1;
    color: #06131c;
}
hr {
    border-color: #1b354d;
}
</style>
""", unsafe_allow_html=True)

# ---------- HEADER ----------
st.markdown("""
<div style="padding:12px 0 4px 0">
<h1 style="font-size:42px;letter-spacing:4px;margin:0">
IDRIS <span style="color:#16c784">2.0</span>
</h1>
<p style="color:#8299b1">
INSTITUTIONAL FLOW • OWNERSHIP • CATALYST INTELLIGENCE
</p>
</div>
""", unsafe_allow_html=True)

st.divider()

# ---------- SETTINGS ----------
with st.sidebar:
    st.markdown("## ⚙️ IDRIS SETTINGS")
    period = st.selectbox(
        "Analysis period",
        ["1mo", "3mo", "6mo", "1y"],
        index=1
    )
    interval = st.selectbox(
        "Chart interval",
        ["1d", "1wk"],
        index=0
    )
    st.markdown("---")
    st.caption("Market coverage")
    st.success("NASDAQ + NYSE")
    st.caption("Data sources: Yahoo Finance, SEC-linked public filings and Finnhub (optional)")

# ---------- SEARCH ----------
col1, col2 = st.columns([4, 1])

with col1:
    ticker_input = st.text_input(
        "ENTER STOCK TICKER",
        value="NVDA",
        placeholder="Example: NVDA, AMD, MRVL, LLY"
    ).strip().upper()

with col2:
    st.write("")
    st.write("")
    analyze = st.button("ANALYZE STOCK", use_container_width=True)

# Peer suggestions
PEERS = {
    "NVDA": ["AMD", "AVGO", "MRVL", "QCOM", "ARM"],
    "AMD": ["NVDA", "INTC", "AVGO", "MRVL", "QCOM"],
    "AVGO": ["NVDA", "AMD", "MRVL", "QCOM", "ARM"],
    "MRVL": ["NVDA", "AMD", "AVGO", "QCOM", "INTC"],
    "QCOM": ["NVDA", "AMD", "AVGO", "MRVL", "ARM"],
    "INTC": ["AMD", "NVDA", "QCOM", "AVGO", "MRVL"],
    "LLY": ["NVO", "ABBV", "MRK", "JNJ", "AMGN"],
    "NVO": ["LLY", "ABBV", "MRK", "JNJ", "AMGN"],
    "PLUG": ["FCEL", "BE", "BLDP", "CHPT"],
    "SMCI": ["DELL", "HPE", "DE", "ANET"],
    "SNDK": ["MU", "WDC", "STX", "PSTG"]
}

# ---------- HELPERS ----------
@st.cache_data(ttl=900, show_spinner=False)
def get_history(symbol, period, interval):
    stock = yf.Ticker(symbol)
    return stock.history(period=period, interval=interval, auto_adjust=True)

@st.cache_data(ttl=3600, show_spinner=False)
def get_info(symbol):
    return yf.Ticker(symbol).info

@st.cache_data(ttl=3600, show_spinner=False)
def get_institutional(symbol):
    stock = yf.Ticker(symbol)
    result = {}
    try:
        result["institutional"] = stock.institutional_holders
    except Exception:
        result["institutional"] = None
    try:
        result["mutualfund"] = stock.mutualfund_holders
    except Exception:
        result["mutualfund"] = None
    try:
        result["major"] = stock.major_holders
    except Exception:
        result["major"] = None
    return result

@st.cache_data(ttl=1800, show_spinner=False)
def get_news(symbol):
    try:
        return yf.Ticker(symbol).news
    except Exception:
        return []

def money_flow(df):
    data = df.copy()
    high_low = (data["High"] - data["Low"]).replace(0, np.nan)

    # Close Location Value
    clv = (
        (data["Close"] - data["Low"]) -
        (data["High"] - data["Close"])
    ) / high_low

    clv = clv.fillna(0).clip(-1, 1)

    data["BuyFlow"] = (
        data["Volume"] * ((clv + 1) / 2) * data["Close"]
    )
    data["SellFlow"] = (
        data["Volume"] * ((1 - clv) / 2) * data["Close"]
    )
    data["NetFlow"] = data["BuyFlow"] - data["SellFlow"]
    data["CumulativeFlow"] = data["NetFlow"].cumsum()

    return data

def money_format(value):
    value = float(value)
    if abs(value) >= 1e9:
        return f"${value/1e9:.2f}B"
    if abs(value) >= 1e6:
        return f"${value/1e6:.2f}M"
    if abs(value) >= 1e3:
        return f"${value/1e3:.2f}K"
    return f"${value:,.0f}"

def format_date(value):
    try:
        return pd.to_datetime(value).strftime("%Y-%m-%d")
    except Exception:
        return "Not available"

def get_exchange(info):
    return str(
        info.get("exchange", "")
    ).upper()

def valid_exchange(info):
    exchange = get_exchange(info)
    allowed = ["NMS", "NGM", "NCM", "NYQ", "PCX"]
    return exchange in allowed

def get_earnings_calendar(symbol):
    try:
        calendar = yf.Ticker(symbol).calendar
        if isinstance(calendar, dict):
            dates = calendar.get("Earnings Date", [])
            if isinstance(dates, (list, tuple, np.ndarray)):
                return dates
            if dates is not None:
                return [dates]
        if isinstance(calendar, pd.DataFrame):
            if "Earnings Date" in calendar.index:
                return list(calendar.loc["Earnings Date"].dropna())
    except Exception:
        pass
    return []

def get_news_rows(news):
    rows = []
    for item in news or []:
        try:
            content = item.get("content", item)
            title = content.get("title", "News")
            publisher = content.get("provider", {}).get("displayName", "")
            link = content.get("canonicalUrl", {}).get("url", "")
            if not link:
                link = content.get("clickThroughUrl", {}).get("url", "")
            pubdate = content.get("pubDate")
            rows.append({
                "Date": format_date(pubdate) if pubdate else "Unknown",
                "Headline": title,
                "Source": publisher,
                "Link": link
            })
        except Exception:
            continue
    return rows

# ---------- ANALYSIS ----------
if analyze or "last_ticker" not in st.session_state:
    st.session_state.last_ticker = ticker_input

if analyze:
    st.session_state.last_ticker = ticker_input

symbol = st.session_state.last_ticker

if symbol:
    with st.spinner(f"Analyzing {symbol}..."):
        try:
            info = get_info(symbol)
            hist = get_history(symbol, period, interval)

            if hist is None or hist.empty:
                st.error("Stock data not found. Check the ticker.")
                st.stop()

            exchange = get_exchange(info)

            if not valid_exchange(info):
                st.warning(
                    f"Exchange detected: {exchange or 'Unknown'}. "
                    "This platform is intended for NASDAQ and NYSE stocks. "
                    "Please verify the listing."
                )

            name = info.get("longName") or info.get("shortName") or symbol
            price = info.get("currentPrice") or info.get("regularMarketPrice")
            if price is None:
                price = hist["Close"].iloc[-1]

            previous = hist["Close"].iloc[-2] if len(hist) > 1 else price
            change = (price / previous - 1) * 100 if previous else 0
            market_cap = info.get("marketCap")
            sector = info.get("sector", "Unknown")
            industry = info.get("industry", "Unknown")

            # ---------- COMPANY OVERVIEW ----------
            st.markdown("## 📊 COMPANY OVERVIEW")
            st.subheader(f"{name} ({symbol})")

            a, b, c, d, e = st.columns(5)
            a.metric("PRICE", f"${price:,.2f}", f"{change:+.2f}%")
            b.metric("MARKET CAP", money_format(market_cap or 0))
            c.metric("SECTOR", sector)
            d.metric("EXCHANGE", exchange or "Unknown")
            e.metric("INDUSTRY", industry)

            st.divider()

            # ---------- MONEY FLOW ----------
            st.markdown("## 💰 STOCK MONEY FLOW")
            flow = money_flow(hist)

            buy = flow["BuyFlow"].sum()
            sell = flow["SellFlow"].sum()
            net = buy - sell

            f1, f2, f3 = st.columns(3)
            f1.metric("ESTIMATED BUY FLOW", money_format(buy))
            f2.metric("ESTIMATED SELL FLOW", money_format(sell))
            f3.metric(
                "NET FLOW",
                money_format(net),
                "Inflow" if net >= 0 else "Outflow"
            )

            st.caption(
                "Estimate from price location within each candle × trading volume. "
                "This is not a direct record of actual buyer/seller identities or cash transfers."
            )

            fig_flow = go.Figure()
            fig_flow.add_trace(go.Bar(
                x=flow.index,
                y=flow["BuyFlow"],
                name="Estimated Buy Flow"
            ))
            fig_flow.add_trace(go.Bar(
                x=flow.index,
                y=-flow["SellFlow"],
                name="Estimated Sell Flow"
            ))
            fig_flow.update_layout(
                barmode="relative",
                template="plotly_dark",
                height=420,
                title="Estimated Daily Buy / Sell Dollar Pressure",
                xaxis_title="Date",
                yaxis_title="Estimated dollar flow"
            )
            st.plotly_chart(fig_flow, use_container_width=True)

            fig_cum = go.Figure()
            fig_cum.add_trace(go.Scatter(
                x=flow.index,
                y=flow["CumulativeFlow"],
                mode="lines",
                name="Cumulative Net Flow",
                line=dict(color="#16c784", width=3)
            ))
            fig_cum.update_layout(
                template="plotly_dark",
                height=320,
                title="Cumulative Estimated Net Flow"
            )
            st.plotly_chart(fig_cum, use_container_width=True)

            st.markdown("### Recent flow data")
            st.dataframe(
                flow[["Close", "Volume", "BuyFlow", "SellFlow", "NetFlow"]]
                .tail(15)
                .sort_index(ascending=False)
                .style.format({
                    "Close": "${:,.2f}",
                    "Volume": "{:,.0f}",
                    "BuyFlow": "${:,.0f}",
                    "SellFlow": "${:,.0f}",
                    "NetFlow": "${:,.0f}"
                }),
                use_container_width=True
            )

            st.divider()

            # ---------- INSTITUTIONAL OWNERSHIP ----------
            st.markdown("## 🏦 INSTITUTIONAL OWNERSHIP")
            holders = get_institutional(symbol)

            inst = holders.get("institutional")
            funds = holders.get("mutualfund")
            major = holders.get("major")

            if major is not None and not major.empty:
                st.markdown("### Ownership structure")
                st.dataframe(major, use_container_width=True)

            if inst is not None and not inst.empty:
                st.markdown("### Hedge funds and institutional investors")
                st.dataframe(inst, use_container_width=True)

                if "Shares" in inst.columns:
                    try:
                        top = inst.copy()
                        top["Shares"] = pd.to_numeric(
                            top["Shares"], errors="coerce"
                        )
                        top = top.dropna(subset=["Shares"])
                        top = top.sort_values("Shares", ascending=True).tail(15)

                        fig_inst = go.Figure(go.Bar(
                            x=top["Shares"],
                            y=top["Holder"].astype(str),
                            orientation="h",
                            marker_color="#16c784"
                        ))
                        fig_inst.update_layout(
                            template="plotly_dark",
                            height=500,
                            title="Largest reported institutional holders",
                            xaxis_title="Reported shares"
                        )
                        st.plotly_chart(fig_inst, use_container_width=True)
                    except Exception:
                        pass
            else:
                st.info(
                    "Institutional holder data is not currently available "
                    "from the selected public data feed."
                )

            if funds is not None and not funds.empty:
                st.markdown("### Mutual funds")
                st.dataframe(funds, use_container_width=True)

            st.caption(
                "Institutional ownership is based on reported holdings, "
                "often delayed and updated quarterly. A bank may be a custodian "
                "rather than the beneficial owner. 13F data does not show "
                "every short position or all real-time transactions."
            )

            st.divider()

            # ---------- CATALYSTS ----------
            st.markdown("## 🚀 UPCOMING CATALYSTS")

            earnings = get_earnings_calendar(symbol)
            now = pd.Timestamp.now(tz="UTC").tz_localize(None)
            upcoming = []

            for date in earnings:
                try:
                    dt = pd.Timestamp(date)
                    if dt.tzinfo is not None:
                        dt = dt.tz_localize(None)
                    if dt >= now.normalize():
                        upcoming.append(dt)
                except Exception:
                    continue

            if upcoming:
                for date in sorted(set(upcoming)):
                    st.success(
                        f"📅 Expected earnings date: {date.strftime('%Y-%m-%d')}"
                    )
            else:
                st.info(
                    "No confirmed upcoming earnings date found in the current feed."
                )

            st.markdown("### Latest company news")
            news = get_news(symbol)
            news_rows = get_news_rows(news)

            if news_rows:
                for item in news_rows[:12]:
                    st.markdown(
                        f"**{item['Date']} — {item['Headline']}**"
                    )
                    if item["Source"]:
                        st.caption(item["Source"])
                    if item["Link"]:
                        st.markdown(f"[Open original news]({item['Link']})")
                    st.markdown("---")
            else:
                st.info("No news available from the current feed.")

            st.warning(
                "FDA decisions, clinical trial readouts, contract awards and "
                "other future events are not guaranteed to appear in this free "
                "feed. Verify dates using official company, FDA and "
                "ClinicalTrials.gov announcements before trading."
            )

            st.divider()

            # ---------- SIMILAR COMPANIES ----------
            st.markdown("## 🔗 SIMILAR COMPANIES")

            peers = PEERS.get(symbol, [])

            if peers:
                peer_rows = []
                for peer in peers:
                    try:
                        pinfo = get_info(peer)
                        phist = get_history(peer, "1mo", "1d")
                        if phist is None or phist.empty:
                            continue
                        pprice = (
                            pinfo.get("currentPrice")
                            or pinfo.get("regularMarketPrice")
                            or phist["Close"].iloc[-1]
                        )
                        pprev = phist["Close"].iloc[-2]
                        pchange = (pprice / pprev - 1) * 100 if pprev else 0

                        peer_rows.append({
                            "Ticker": peer,
                            "Company": pinfo.get("shortName", peer),
                            "Exchange": get_exchange(pinfo),
                            "Price": pprice,
                            "Change %": pchange,
                            "Market Cap": pinfo.get("marketCap")
                        })
                    except Exception:
                        continue

                if peer_rows:
                    peer_df = pd.DataFrame(peer_rows)
                    st.dataframe(
                        peer_df.style.format({
                            "Price": "${:,.2f}",
                            "Change %": "{:+.2f}%",
                            "Market Cap": lambda x: money_format(x or 0)
                        }),
                        use_container_width=True
                    )
                else:
                    st.info("Peer data is currently unavailable.")
            else:
                st.info(
                    "No predefined peer group for this ticker yet. "
                    "A custom peer list can be added in a future update."
                )

            st.divider()

            # ---------- PRICE CHART ----------
            st.markdown("## 📈 PRICE CHART")

            fig_price = go.Figure()
            fig_price.add_trace(go.Candlestick(
                x=hist.index,
                open=hist["Open"],
                high=hist["High"],
                low=hist["Low"],
                close=hist["Close"],
                name=symbol
            ))
            fig_price.update_layout(
                template="plotly_dark",
                height=550,
                title=f"{symbol} Price History",
                xaxis_rangeslider_visible=False
            )
            st.plotly_chart(fig_price, use_container_width=True)

            st.caption(
                "IDRIS is an analytical information tool, not investment advice. "
                "Data availability and timing depend on third-party providers."
            )

        except Exception as error:
            st.error("Analysis could not be completed.")
            st.code(str(error))
            st.info(
                "Check the ticker, internet connection and data provider availability."
            )

else:
    st.info("Enter a NASDAQ or NYSE ticker and click ANALYZE STOCK.")
    
