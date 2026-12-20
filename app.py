
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime

# ==========================================
# IDRIS INVESTMENT
# ==========================================

st.set_page_config(
    page_title="IDRIS Investment",
    page_icon="📈",
    layout="wide"
)

# ==========================================
# AVTOMATIK YANGILANISH
# ==========================================

try:
    from streamlit_autorefresh import st_autorefresh
    st_autorefresh(
        interval=15 * 60 * 1000,
        key="idris_refresh"
    )
except ImportError:
    pass

# ==========================================
# DIZAYN
# ==========================================

st.markdown("""
<style>
.stApp {
    background-color: #071321;
    color: #FFFFFF;
}
[data-testid="stSidebar"] {
    background-color: #10243A;
}
[data-testid="stSidebar"] * {
    color: #FFFFFF !important;
}
h1, h2, h3, h4, p, label {
    color: #FFFFFF;
}
[data-testid="stMetric"] {
    background: #142B45;
    border: 1px solid #315477;
    border-radius: 12px;
    padding: 15px;
}
[data-testid="stMetricLabel"] {
    color: #D8E8FA !important;
}
[data-testid="stMetricValue"] {
    color: #FFFFFF !important;
}
[data-testid="stMetricDelta"] {
    font-weight: bold;
}
.stCaption {
    color: #C5D7ED !important;
}
div.stButton > button {
    background-color: #00D69A;
    color: #061321;
    border-radius: 8px;
    font-weight: bold;
    border: none;
}
a {
    color: #55B9FF !important;
}
hr {
    border-color: #45617D;
}
</style>
""", unsafe_allow_html=True)


# ==========================================
# YORDAMCHI FUNKSIYALAR
# ==========================================

def pul_format(value):
    try:
        if value is None or pd.isna(value):
            return "Ma'lumot yo'q"

        value = float(value)

        if abs(value) >= 1_000_000_000:
            return f"${value / 1e9:.2f} mlrd"

        if abs(value) >= 1_000_000:
            return f"${value / 1e6:.2f} mln"

        if abs(value) >= 1_000:
            return f"${value / 1e3:.2f} ming"

        return f"${value:,.2f}"

    except (ValueError, TypeError):
        return "Ma'lumot yo'q"


def son_format(value):
    try:
        if value is None or pd.isna(value):
            return "Ma'lumot yo'q"
        return f"{float(value):,.0f}"
    except (ValueError, TypeError):
        return "Ma'lumot yo'q"


def qiymat(info, key, default="Ma'lumot yo'q"):
    value = info.get(key, default)
    if value is None:
        return default
    return value


# ==========================================
# YANGILIK TARJIMASI
# ==========================================

@st.cache_data(ttl=86400, show_spinner=False)
def uzbekcha_tarjima(matn):

    if not matn:
        return ""

    try:
        from deep_translator import GoogleTranslator

        result = GoogleTranslator(
            source="auto",
            target="uz"
        ).translate(str(matn))

        return result if result else str(matn)

    except Exception:
        return str(matn)


# ==========================================
# YAHOO FINANCE MA'LUMOTLARI
# ==========================================

@st.cache_data(ttl=900, show_spinner=False)
def aksiya_tarixi(ticker):

    stock = yf.Ticker(ticker)

    return stock.history(
        period="1mo",
        interval="1h",
        auto_adjust=True
    )


@st.cache_data(ttl=900, show_spinner=False)
def kompaniya_malumoti(ticker):

    stock = yf.Ticker(ticker)

    try:
        data = stock.info
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


@st.cache_data(ttl=900, show_spinner=False)
def investorlar_malumoti(ticker):

    stock = yf.Ticker(ticker)

    try:
        data = stock.institutional_holders

        if data is not None and not data.empty:
            return data

    except Exception:
        pass

    return pd.DataFrame()


@st.cache_data(ttl=900, show_spinner=False)
def fondlar_malumoti(ticker):

    stock = yf.Ticker(ticker)

    try:
        data = stock.mutualfund_holders

        if data is not None and not data.empty:
            return data

    except Exception:
        pass

    return pd.DataFrame()


@st.cache_data(ttl=900, show_spinner=False)
def yangiliklar(ticker):

    stock = yf.Ticker(ticker)

    try:
        data = stock.news
        return data if data else []

    except Exception:
        return []


@st.cache_data(ttl=900, show_spinner=False)
def daromad_kalendari(ticker):

    stock = yf.Ticker(ticker)

    try:
        return stock.calendar

    except Exception:
        return None


# ==========================================
# 4 SOATLIK SHAMLAR
# ==========================================

def tort_soatlik_grafik(data):

    if data is None or data.empty:
        return pd.DataFrame()

    df = data.copy()

    columns = [
        "Open", "High", "Low", "Close", "Volume"
    ]

    df = df.dropna(subset=columns)

    try:
        result = df.resample(
            "4h",
            origin="start_day",
            offset="9h30min"
        ).agg({
            "Open": "first",
            "High": "max",
            "Low": "min",
            "Close": "last",
            "Volume": "sum"
        })

        result = result.dropna(
            subset=["Open", "High", "Low", "Close"]
        )

        return result

    except Exception:
        return pd.DataFrame()


# ==========================================
# 1 SOATLIK PUL OQIMI
# ==========================================

def pul_oqimi_hisobla(data):

    if data is None or data.empty:
        return pd.DataFrame()

    df = data.copy()

    required = [
        "Open", "High", "Low", "Close", "Volume"
    ]

    df = df.dropna(subset=required)

    candle_range = (
        df["High"] - df["Low"]
    ).replace(0, np.nan)

    clv = (
        (df["Close"] - df["Low"])
        - (df["High"] - df["Close"])
    ) / candle_range

    clv = clv.fillna(0).clip(-1, 1)

    df["Taxminiy oqim"] = (
        clv * df["Volume"] * df["Close"]
    )

    df["Xarid bosimi"] = (
        df["Taxminiy oqim"].clip(lower=0)
    )

    df["Sotuv bosimi"] = (
        -df["Taxminiy oqim"]
    ).clip(lower=0)

    df["Sof oqim"] = (
        df["Xarid bosimi"] - df["Sotuv bosimi"]
    )

    return df


# ==========================================
# O'XSHASH KOMPANIYALAR
# ==========================================

OXS_HASH = {
    "NVDA": ["AMD", "AVGO", "QCOM", "MRVL", "INTC"],
    "AMD": ["NVDA", "INTC", "QCOM", "MRVL", "AVGO"],
    "AVGO": ["MRVL", "QCOM", "NVDA", "AMD", "INTC"],
    "MRVL": ["AVGO", "AMD", "QCOM", "NVDA", "INTC"],
    "INTC": ["AMD", "NVDA", "QCOM", "AVGO", "MRVL"],
    "QCOM": ["AVGO", "MRVL", "AMD", "NVDA", "INTC"],
    "SMCI": ["DELL", "HPE", "CSCO", "ANET"],
    "PLUG": ["FCEL", "BE", "BLDP", "ENPH"],
    "LLY": ["NVO", "PFE", "MRK", "ABBV", "AMGN"],
    "NVO": ["LLY", "PFE", "MRK", "ABBV", "AMGN"],
    "SNDK": ["WDC", "STX", "MU", "PSTG"],
    "ORCL": ["MSFT", "SAP", "CRM", "IBM", "NOW"],
    "ARM": ["NVDA", "AMD", "QCOM", "AVGO", "MRVL"],
    "SNOW": ["MDB", "DDOG", "ESTC", "CRM", "NOW"],
    "CDNS": ["SNPS", "ANSS", "ADSK", "PTC", "ROP"]
}


# ==========================================
# SAYT SARLAVHASI
# ==========================================

st.title("📈 IDRIS INVESTMENT")

st.caption(
    "AQSH aksiyalari | 4H grafik | 1H pul oqimi | "
    "Investorlar | Katalizatorlar"
)

st.divider()


# ==========================================
# SIDEBAR
# ==========================================

with st.sidebar:

    st.title("⚙️ Sozlamalar")

    ticker = st.text_input(
        "Aksiya tickerini kiriting",
        value="NVDA"
    ).strip().upper()

    st.divider()

    st.subheader("📊 Platforma sozlamalari")

    st.write("Birjalar: NASDAQ / NYSE")
    st.write("Narx grafigi: 4 soat")
    st.write("Pul oqimi: 1 soat")
    st.write("Yangilanish: 15 daqiqa")

    if st.button(
        "🔄 Ma'lumotlarni yangilash",
        use_container_width=True
    ):
        st.cache_data.clear()
        st.rerun()

    st.divider()

    st.caption("IDRIS Investment Platform")


# ==========================================
# TICKER TEKSHIRISH
# ==========================================

if not ticker:
    st.info("Aksiya tickerini kiriting.")
    st.stop()

if not ticker.replace(".", "").replace("-", "").isalnum():
    st.error("Ticker noto'g'ri.")
    st.stop()


# ==========================================
# MA'LUMOTLARNI YUKLASH
# ==========================================

with st.spinner(f"{ticker} ma'lumotlari yuklanmoqda..."):

    try:
        history_1h = aksiya_tarixi(ticker)
        info = kompaniya_malumoti(ticker)

    except Exception as e:
        st.error(f"Xatolik: {e}")
        st.stop()


if history_1h is None or history_1h.empty:
    st.error("Aksiya bo'yicha ma'lumot topilmadi.")
    st.stop()


history_4h = tort_soatlik_grafik(history_1h)

if history_4h.empty:
    st.error("4 soatlik grafik yaratilmadi.")
    st.stop()


# ==========================================
# KOMPANIYA MA'LUMOTI
# ==========================================

company_name = qiymat(
    info,
    "longName",
    ticker
)

current_price = float(
    history_1h["Close"].iloc[-1]
)

if len(history_1h) > 1:
    previous_price = float(
        history_1h["Close"].iloc[-2]
    )
else:
    previous_price = current_price

price_change = current_price - previous_price

price_change_pct = (
    price_change / previous_price * 100
    if previous_price else 0
)

st.subheader(f"{company_name} ({ticker})")

col1, col2, col3 = st.columns(3)

with col1:
    st.metric(
        "Joriy aksiya narxi",
        f"${current_price:,.2f}",
        f"{price_change_pct:+.2f}%"
    )

with col2:
    st.metric(
        "Narx o'zgarishi",
        f"${price_change:+,.2f}"
    )

with col3:
    st.metric(
        "Market Cap",
        pul_format(info.get("marketCap"))
    )


col4, col5, col6 = st.columns(3)

with col4:
    st.metric(
        "Oxirgi 1H hajm",
        son_format(history_1h["Volume"].iloc[-1])
    )

with col5:
    st.metric(
        "O'rtacha kunlik hajm",
        son_format(info.get("averageVolume"))
    )

with col6:
    st.metric(
        "Sektor",
        qiymat(info, "sector")
    )


st.divider()


# ==========================================
# PUL OQIMI - 1 SOATLIK
# ==========================================

st.header("💰 Pul oqimi tahlili")

st.caption(
    "Faqat 1 soatlik shamlar asosida hisoblanadi."
)

flow = pul_oqimi_hisobla(history_1h)

if flow.empty:

    st.warning("Pul oqimi uchun ma'lumot yetarli emas.")

else:

    total_buy = flow["Xarid bosimi"].sum()
    total_sell = flow["Sotuv bosimi"].sum()
    net_flow = total_buy - total_sell

    c1, c2, c3 = st.columns(3)

    with c1:
        st.metric(
            "🟢 Taxminiy xarid bosimi",
            pul_format(total_buy)
        )

    with c2:
        st.metric(
            "🔴 Taxminiy sotuv bosimi",
            pul_format(total_sell)
        )

    with c3:
        st.metric(
            "💰 Taxminiy sof oqim",
            pul_format(net_flow)
        )

    st.caption(
        "Bu haqiqiy institutsional tranzaksiyalar emas. "
        "Narx va hajm asosida hisoblangan taxminiy bosim."
    )

    # Xarid va sotuv grafigi

    flow_chart = go.Figure()

    flow_chart.add_trace(go.Bar(
        x=flow.index,
        y=flow["Xarid bosimi"],
        name="Xarid bosimi",
        marker_color="#00E5A0"
    ))

    flow_chart.add_trace(go.Bar(
        x=flow.index,
        y=flow["Sotuv bosimi"],
        name="Sotuv bosimi",
        marker_color="#FF526D"
    ))

    flow_chart.update_layout(
        title="1 SOATLIK XARID VA SOTUV BOSIMI",
        template="plotly_dark",
        barmode="group",
        height=430,
        xaxis_title="Vaqt",
        yaxis_title="Taxminiy dollar qiymati",
        font=dict(color="white"),
        paper_bgcolor="#071321",
        plot_bgcolor="#10243A",
        hovermode="x unified"
    )

    st.plotly_chart(
        flow_chart,
        use_container_width=True
    )

    # Jamlangan pul oqimi

    net_chart = go.Figure()

    net_chart.add_trace(go.Scatter(
        x=flow.index,
        y=flow["Sof oqim"].cumsum(),
        mode="lines",
        name="Jamlangan oqim",
        line=dict(
            color="#00E5A0",
            width=3
        ),
        fill="tozeroy"
    ))

    net_chart.update_layout(
        title="1 SOATLIK JAMLANGAN PUL OQIMI",
        template="plotly_dark",
        height=350,
        font=dict(color="white"),
        paper_bgcolor="#071321",
        plot_bgcolor="#10243A"
    )

    st.plotly_chart(
        net_chart,
        use_container_width=True
    )


st.divider()


# ==========================================
# INSTITUTSIONAL INVESTORLAR
# ==========================================

st.header("🏦 Institutsional investorlar")

st.caption(
    "Ochiq hisobotlardan olingan ma'lumotlar. "
    "Jadval real vaqt savdolarini ko'rsatmaydi."
)

with st.spinner("Investorlar yuklanmoqda..."):

    holders = investorlar_malumoti(ticker)
    funds = fondlar_malumoti(ticker)

tab1, tab2 = st.tabs([
    "🏦 Institutsional investorlar",
    "📊 Investitsiya fondlari"
])

with tab1:

    if holders is not None and not holders.empty:

        st.dataframe(
            holders,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("Investorlar ma'lumoti topilmadi.")

with tab2:

    if funds is not None and not funds.empty:

        st.dataframe(
            funds,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("Fondlar ma'lumoti topilmadi.")


st.divider()


# ==========================================
# YANGILIKLAR VA KATALIZATORLAR
# ==========================================

st.header("📰 Yangiliklar va katalizatorlar")

st.caption(
    "Inglizcha sarlavhalar o'zbek tiliga avtomatik tarjima qilinadi."
)

news = yangiliklar(ticker)

if news:

    for item in news[:10]:

        content = item.get("content", item)

        if not isinstance(content, dict):
            continue

        title = content.get("title", "Yangilik")

        publisher = content.get(
            "publisher",
            "Manba ko'rsatilmagan"
        )

        if isinstance(publisher, dict):
            publisher = publisher.get(
                "displayName",
                "Manba ko'rsatilmagan"
            )

        link = content.get("link")

        if not link:

            canonical = content.get(
                "canonicalUrl",
                {}
            )

            if isinstance(canonical, dict):
                link = canonical.get("url")

        if not link:

            click_url = content.get(
                "clickThroughUrl",
                {}
            )

            if isinstance(click_url, dict):
                link = click_url.get("url")

        # Tarjima

        with st.spinner("Yangilik tarjima qilinmoqda..."):
            translated_title = uzbekcha_tarjima(title)

        st.subheader(translated_title)

        st.caption(f"Manba: {publisher}")

        if link and str(link).startswith("http"):
            st.markdown(
                f"[Asl yangilikni o'qish]({link})"
            )

        if translated_title != title:

            with st.expander("Asl inglizcha sarlavha"):
                st.write(title)

        st.divider()

else:
    st.info("Hozircha yangilik topilmadi.")


# ==========================================
# DAROMAD HISOBOTI
# ==========================================

st.header("📅 Daromad hisoboti")

calendar = daromad_kalendari(ticker)

if isinstance(calendar, pd.DataFrame):

    if not calendar.empty:

        st.dataframe(
            calendar,
            use_container_width=True
        )

    else:
        st.info("Daromad hisoboti mavjud emas.")

elif isinstance(calendar, dict):

    for key, value in calendar.items():
        st.write(f"**{key}:** {value}")

elif calendar is not None:

    st.write(calendar)

else:
    st.info("Daromad kalendari topilmadi.")

st.caption(
    "FDA qarorlari, klinik sinovlar, shartnomalar va "
    "boshqa katalizatorlar uchun alohida rasmiy manbalar kerak."
)


st.divider()


# ==========================================
# O'XSHASH KOMPANIYALAR
# ==========================================

st.header("🔗 O'xshash kompaniyalar")

peers = OXS_HASH.get(ticker, [])

if peers:

    peer_cols = st.columns(len(peers))

    for i, peer in enumerate(peers):

        with peer_cols[i]:

            st.metric(
                "O'xshash kompaniya",
                peer
            )

else:

    st.info(
        "Bu ticker uchun o'xshash kompaniyalar ro'yxati mavjud emas."
    )


st.divider()


# ==========================================
# 4 SOATLIK NARX GRAFIGI
# ==========================================

st.header("📉 4 SOATLIK NARX GRAFIGI")

st.caption(
    "1 soatlik ma'lumotlardan 4 soatlik shamlar yig'ilgan. "
    "EMA20 va EMA50 ham 4H grafikda hisoblanadi."
)

history_4h["EMA20"] = (
    history_4h["Close"].ewm(
        span=20,
        adjust=False
    ).mean()
)

history_4h["EMA50"] = (
    history_4h["Close"].ewm(
        span=50,
        adjust=False
    ).mean()
)

fig = go.Figure()

fig.add_trace(go.Candlestick(
    x=history_4h.index,
    open=history_4h["Open"],
    high=history_4h["High"],
    low=history_4h["Low"],
    close=history_4h["Close"],
    name=f"{ticker} 4H",
    increasing_line_color="#00E5A0",
    decreasing_line_color="#FF526D"
))

fig.add_trace(go.Scatter(
    x=history_4h.index,
    y=history_4h["EMA20"],
    mode="lines",
    name="EMA 20",
    line=dict(
        color="#FFD166",
        width=2
    )
))

fig.add_trace(go.Scatter(
    x=history_4h.index,
    y=history_4h["EMA50"],
    mode="lines",
    name="EMA 50",
    line=dict(
        color="#55B9FF",
        width=2
    )
))

fig.update_layout(
    template="plotly_dark",
    height=600,
    xaxis_title="Vaqt",
    yaxis_title="Aksiya narxi ($)",
    xaxis_rangeslider_visible=False,
    hovermode="x unified",
    font=dict(
        color="white",
        size=13
    ),
    paper_bgcolor="#071321",
    plot_bgcolor="#10243A",
    legend=dict(
        orientation="h",
        y=1.08
    )
)

st.plotly_chart(
    fig,
    use_container_width=True
)


# ==========================================
# YAKUNIY ESLATMA
# ==========================================

st.divider()

st.caption(
    "IDRIS INVESTMENT | Yahoo Finance ma'lumotlari"
)

st.caption(
    f"Oxirgi yangilanish: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
)

st.caption(
    "4H narx grafigi | 1H pul oqimi | "
    "15 daqiqalik avtomatik yangilanish. "
    "Ma'lumotlar kechikishi mumkin. "
    "Bu platforma investitsion maslahat bermaydi."
)
