
import streamlit as st
import streamlit.components.v1 as components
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

# Avtomatik yangilanish: 15 daqiqa
try:
    from streamlit_autorefresh import st_autorefresh
    st_autorefresh(interval=15 * 60 * 1000, key="idris_refresh")
except ImportError:
    st.warning(
        "Avtomatik yangilanish uchun requirements.txt fayliga "
        "streamlit-autorefresh qo‘shing."
    )

# ==========================================
# DIZAYN
# ==========================================

st.markdown("""
<style>
.stApp {
    background-color: #07111f;
    color: #e8eef7;
}
[data-testid="stSidebar"] {
    background-color: #0b1728;
}
h1, h2, h3 {
    color: #f0f5ff;
}
.metric-card {
    background: #101f32;
    border: 1px solid #1c3550;
    border-radius: 12px;
    padding: 18px;
    margin-bottom: 10px;
}
.metric-label {
    color: #8da6c1;
    font-size: 14px;
}
.metric-value {
    color: #ffffff;
    font-size: 25px;
    font-weight: bold;
}
.green {
    color: #00d69a;
}
.red {
    color: #ff647c;
}
.small-note {
    color: #91a4bb;
    font-size: 12px;
}
div.stButton > button {
    background-color: #00c995;
    color: #061321;
    border: none;
    border-radius: 8px;
    font-weight: bold;
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# YORDAMCHI FUNKSIYALAR
# ==========================================

def pul_format(value):
    try:
        value = float(value)
        if abs(value) >= 1_000_000_000:
            return f"${value / 1_000_000_000:.2f} mlrd"
        elif abs(value) >= 1_000_000:
            return f"${value / 1_000_000:.2f} mln"
        elif abs(value) >= 1_000:
            return f"${value / 1_000:.2f} ming"
        return f"${value:,.2f}"
    except (ValueError, TypeError):
        return "Ma'lumot yo‘q"


def son_format(value):
    try:
        return f"{float(value):,.0f}"
    except (ValueError, TypeError):
        return "Ma'lumot yo‘q"


def foiz_format(value):
    try:
        return f"{float(value) * 100:.2f}%"
    except (ValueError, TypeError):
        return "Ma'lumot yo‘q"


def qiymat(info, key, default="Ma'lumot yo‘q"):
    value = info.get(key, default)
    if value is None:
        return default
    return value


# ==========================================
# MA'LUMOTLARNI OLISH
# ==========================================

@st.cache_data(ttl=900, show_spinner=False)
def aksiya_tarixi(ticker):
    stock = yf.Ticker(ticker)
    data = stock.history(
        period="5d",
        interval="15m",
        auto_adjust=True
    )
    return data


@st.cache_data(ttl=900, show_spinner=False)
def kompaniya_malumoti(ticker):
    stock = yf.Ticker(ticker)
    try:
        info = stock.info
        if not isinstance(info, dict):
            return {}
        return info
    except Exception:
        return {}


@st.cache_data(ttl=900, show_spinner=False)
def investorlar_malumoti(ticker):
    stock = yf.Ticker(ticker)

    try:
        holders = stock.institutional_holders
        if holders is not None and not holders.empty:
            return holders
    except Exception:
        pass

    return pd.DataFrame()


@st.cache_data(ttl=900, show_spinner=False)
def fondlar_malumoti(ticker):
    stock = yf.Ticker(ticker)

    try:
        holders = stock.mutualfund_holders
        if holders is not None and not holders.empty:
            return holders
    except Exception:
        pass

    return pd.DataFrame()


@st.cache_data(ttl=900, show_spinner=False)
def yangiliklar(ticker):
    stock = yf.Ticker(ticker)

    try:
        news = stock.news
        return news if news else []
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
# PUL OQIMI HISOBLASH
# ==========================================

def pul_oqimi_hisobla(data):
    if data is None or data.empty:
        return pd.DataFrame()

    df = data.copy()

    required = ["Open", "High", "Low", "Close", "Volume"]
    if not all(col in df.columns for col in required):
        return pd.DataFrame()

    df = df.dropna(subset=required)

    # Sham ichidagi yopilish joyiga asoslangan taxminiy bosim
    candle_range = df["High"] - df["Low"]
    candle_range = candle_range.replace(0, np.nan)

    clv = (
        (df["Close"] - df["Low"]) -
        (df["High"] - df["Close"])
    ) / candle_range

    clv = clv.fillna(0).clip(-1, 1)

    df["Taxminiy oqim"] = clv * df["Volume"] * df["Close"]

    df["Xarid bosimi"] = df["Taxminiy oqim"].clip(lower=0)
    df["Sotuv bosimi"] = (-df["Taxminiy oqim"]).clip(lower=0)

    df["Sof oqim"] = df["Xarid bosimi"] - df["Sotuv bosimi"]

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
    "SMCI": ["DELL", "HPE", "DE", "CSCO", "ANET"],
    "PLUG": ["FCEL", "BE", "BLDP", "ENPH", "SEDG"],
    "LLY": ["NVO", "PFE", "MRK", "ABBV", "AMGN"],
    "NVO": ["LLY", "PFE", "MRK", "ABBV", "AMGN"],
    "SNDK": ["WDC", "STX", "MU", "PSTG", "NTAP"],
    "ORCL": ["MSFT", "SAP", "CRM", "IBM", "NOW"],
    "ARM": ["NVDA", "AMD", "QCOM", "AVGO", "MRVL"],
    "SNOW": ["MDB", "DDOG", "ESTC", "CRM", "NOW"],
    "CDNS": ["SNPS", "ANSS", "ADSK", "PTC", "ROP"]
}


# ==========================================
# SAYT SARLAVHASI
# ==========================================

st.title("📈 IDRIS INVESTMENT")
st.caption("AQSH aksiyalari • Pul oqimi • Investorlar • Katalizatorlar")

st.markdown("---")

# ==========================================
# SIDEBAR
# ==========================================

with st.sidebar:
    st.title("⚙️ Sozlamalar")

    ticker = st.text_input(
        "Aksiya tickerini kiriting",
        value="NVDA"
    ).strip().upper()

    st.markdown("---")
    st.markdown("### 📊 Ma'lumotlar")

    st.write("Birjalar: NASDAQ / NYSE")
    st.write("Grafik: 15 daqiqa")
    st.write("Yangilanish: 15 daqiqa")

    if st.button("🔄 Ma'lumotni yangilash", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.markdown("---")
    st.caption("IDRIS Investment Platform")


# ==========================================
# TICKER TEKSHIRISH
# ==========================================

if not ticker:
    st.info("Aksiya tickerini kiriting.")
    st.stop()

if not ticker.replace(".", "").replace("-", "").isalnum():
    st.error("Ticker noto‘g‘ri kiritildi.")
    st.stop()

with st.spinner(f"{ticker} ma'lumotlari yuklanmoqda..."):
    try:
        history = aksiya_tarixi(ticker)
        info = kompaniya_malumoti(ticker)
    except Exception as e:
        st.error(f"Ma'lumot olishda xatolik: {e}")
        st.stop()

if history is None or history.empty:
    st.error(
        "Bu ticker uchun 15 daqiqalik ma'lumot topilmadi. "
        "Ticker to‘g‘riligini tekshiring."
    )
    st.stop()


# ==========================================
# KOMPANIYA MA'LUMOTI
# ==========================================

company_name = qiymat(info, "longName", ticker)
current_price = float(history["Close"].iloc[-1])

if len(history) > 1:
    previous_price = float(history["Close"].iloc[-2])
else:
    previous_price = current_price

price_change = current_price - previous_price
price_change_pct = (
    price_change / previous_price * 100
    if previous_price else 0
)

st.subheader(f"{company_name} ({ticker})")

st.markdown(
    f"""
    <div class="metric-card">
        <div class="metric-label">Joriy narx — oxirgi mavjud 15 daqiqalik sham</div>
        <div class="metric-value">${current_price:,.2f}</div>
        <div class="{'green' if price_change >= 0 else 'red'}">
            {'▲' if price_change >= 0 else '▼'}
            ${price_change:,.2f} ({price_change_pct:.2f}%)
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

# ==========================================
# ASOSIY KO'RSATKICHLAR
# ==========================================

col1, col2, col3, col4 = st.columns(4)

market_cap = info.get("marketCap")
volume = history["Volume"].iloc[-1]
avg_volume = info.get("averageVolume")

with col1:
    st.metric("Market Cap", pul_format(market_cap))

with col2:
    st.metric("Oxirgi sham hajmi", son_format(volume))

with col3:
    st.metric("O‘rtacha kunlik hajm", son_format(avg_volume))

with col4:
    st.metric("Sektor", qiymat(info, "sector"))


st.markdown("---")


# ==========================================
# PUL OQIMI
# ==========================================

st.header("💰 Pul oqimi tahlili")

flow = pul_oqimi_hisobla(history)

if flow.empty:
    st.warning("Pul oqimi hisoblash uchun ma'lumot yetarli emas.")
else:
    total_buy = flow["Xarid bosimi"].sum()
    total_sell = flow["Sotuv bosimi"].sum()
    net_flow = total_buy - total_sell

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Taxminiy xarid bosimi</div>
                <div class="metric-value green">{pul_format(total_buy)}</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with c2:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Taxminiy sotuv bosimi</div>
                <div class="metric-value red">{pul_format(total_sell)}</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with c3:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Taxminiy sof oqim</div>
                <div class="metric-value">{pul_format(net_flow)}</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    st.caption(
        "Bu qiymatlar 15 daqiqalik sham narxi va hajmi asosida "
        "hisoblangan taxminiy bosimdir. Haqiqiy xaridor va sotuvchi "
        "pul tranzaksiyalari emas."
    )

    flow_chart = go.Figure()

    flow_chart.add_trace(go.Bar(
        x=flow.index,
        y=flow["Xarid bosimi"],
        name="Xarid bosimi",
        marker_color="#00d69a"
    ))

    flow_chart.add_trace(go.Bar(
        x=flow.index,
        y=flow["Sotuv bosimi"],
        name="Sotuv bosimi",
        marker_color="#ff647c"
    ))

    flow_chart.update_layout(
        title="15 daqiqalik taxminiy xarid va sotuv bosimi",
        template="plotly_dark",
        barmode="group",
        height=420,
        xaxis_title="Vaqt",
        yaxis_title="Taxminiy dollar qiymati"
    )

    st.plotly_chart(flow_chart, use_container_width=True)

    net_chart = go.Figure()

    net_chart.add_trace(go.Scatter(
        x=flow.index,
        y=flow["Sof oqim"].cumsum(),
        mode="lines",
        name="Jamlangan taxminiy oqim",
        line=dict(color="#00d69a", width=2)
    ))

    net_chart.update_layout(
        title="Jamlangan taxminiy pul oqimi",
        template="plotly_dark",
        height=320
    )

    st.plotly_chart(net_chart, use_container_width=True)


# ==========================================
# INSTITUTSIONAL INVESTORLAR
# ==========================================

st.markdown("---")
st.header("🏦 Institutsional investorlar")

st.caption(
    "Quyidagi ma'lumotlar ochiq hisobotlardan olinadi. "
    "Ular investorlarning ayni vaqtda sotib olayotgani yoki "
    "sotayotganini ko‘rsatmaydi."
)

with st.spinner("Investorlar ma'lumotlari yuklanmoqda..."):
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
        st.info(
            "Yahoo Finance ushbu ticker uchun institutsional "
            "investorlar jadvalini taqdim etmadi."
        )

with tab2:
    if funds is not None and not funds.empty:
        st.dataframe(
            funds,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("Fondlar bo‘yicha ma'lumot topilmadi.")


# ==========================================
# KOMPANIYA YANGILIKLARI
# ==========================================

st.markdown("---")
st.header("📰 Yangiliklar va katalizatorlar")

news = yangiliklar(ticker)

if news:
    for item in news[:10]:
        content = item.get("content", item)

        title = content.get("title", "Yangilik")
        publisher = content.get("publisher", "Manba ko‘rsatilmagan")

        link = content.get("link")

        if not link:
            canonical = content.get("canonicalUrl", {})
            if isinstance(canonical, dict):
                link = canonical.get("url")

        if not link:
            link = content.get("clickThroughUrl", {})
            if isinstance(link, dict):
                link = link.get("url")

        if not link:
            link = "#"

        st.markdown(f"**{title}**")
        st.caption(publisher)

        if link != "#":
            st.markdown(f"[Yangilikni o‘qish]({link})")

        st.markdown("---")
else:
    st.info("Hozircha yangilik topilmadi.")


# ==========================================
# DAROMAD HISOBOTI
# ==========================================

st.header("📅 Daromad hisoboti")

calendar = daromad_kalendari(ticker)

if isinstance(calendar, pd.DataFrame):
    if not calendar.empty:
        st.dataframe(calendar, use_container_width=True)
    else:
        st.info("Daromad hisoboti sanasi mavjud emas.")

elif isinstance(calendar, dict):
    for key, value in calendar.items():
        st.write(f"**{key}:** {value}")

elif calendar is not None:
    st.write(calendar)

else:
    st.info("Daromad kalendari ma'lumoti topilmadi.")

st.caption(
    "FDA qarorlari, klinik sinov natijalari, shartnomalar va "
    "kelajakdagi boshqa katalizatorlar uchun alohida rasmiy "
    "ma'lumot manbalari ulanishi kerak. Bu versiya ularni to‘liq "
    "kafolatlamaydi."
)


# ==========================================
# O'XSHASH KOMPANIYALAR
# ==========================================

st.markdown("---")
st.header("🔗 O‘xshash kompaniyalar")

peers = OXS_HASH.get(ticker, [])

if peers:
    peer_cols = st.columns(len(peers))

    for i, peer in enumerate(peers):
        with peer_cols[i]:
            st.markdown(
                f"""
                <div class="metric-card">
                    <div class="metric-value">{peer}</div>
                </div>
                """,
                unsafe_allow_html=True
            )
else:
    st.info(
        "Bu ticker uchun o‘xshash kompaniyalar ro‘yxati "
        "hali qo‘shilmagan."
    )


# ==========================================
# NARX GRAFIGI
# ==========================================

st.markdown("---")
st.header("📉 15 daqiqalik narx grafigi")

fig = go.Figure()

fig.add_trace(go.Candlestick(
    x=history.index,
    open=history["Open"],
    high=history["High"],
    low=history["Low"],
    close=history["Close"],
    name=ticker
))

fig.update_layout(
    template="plotly_dark",
    height=550,
    xaxis_title="Vaqt",
    yaxis_title="Aksiya narxi ($)",
    xaxis_rangeslider_visible=False
)

st.plotly_chart(fig, use_container_width=True)


# ==========================================
# YAKUNIY ESLATMA
# ==========================================

st.markdown("---")

st.caption(
    f"Oxirgi sahifa yangilanishi: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
)

st.caption(
    "IDRIS Investment | Ma'lumotlar Yahoo Finance orqali olinadi. "
    "Ma'lumotlar kechikishi yoki ayrim maydonlar mavjud bo‘lmasligi mumkin. "
    "Bu platforma investitsion maslahat bermaydi."
)
