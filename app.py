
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

# Avtomatik yangilanish: 15 daqiqa
try:
    from streamlit_autorefresh import st_autorefresh
    st_autorefresh(interval=15 * 60 * 1000, key="idris_refresh")
except ImportError:
    pass


# ==========================================
# DIZAYN - YORQIN VA RAVSHAN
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

h1, h2, h3, h4, h5, p, label, span, li {
    color: #FFFFFF;
}

.stMarkdown, .stCaption {
    color: #E8F1FF !important;
}

[data-testid="stMetricLabel"] {
    color: #C5D7ED !important;
    font-size: 15px !important;
}

[data-testid="stMetricValue"] {
    color: #FFFFFF !important;
    font-weight: bold;
}

.metric-card {
    background: #142B45;
    border: 1px solid #315477;
    border-radius: 12px;
    padding: 18px;
    margin-bottom: 12px;
}

.metric-label {
    color: #D2E3F8;
    font-size: 15px;
}

.metric-value {
    color: #FFFFFF;
    font-size: 26px;
    font-weight: bold;
}

.green {
    color: #00F0A0 !important;
}

.red {
    color: #FF657D !important;
}

.small-note {
    color: #C5D7ED;
    font-size: 13px;
}

div.stButton > button {
    background-color: #00D69A;
    color: #061321;
    border: none;
    border-radius: 8px;
    font-weight: bold;
}

div.stButton > button:hover {
    background-color: #00F0B0;
    color: #061321;
}

input, textarea {
    color: #FFFFFF !important;
}

[data-baseweb="input"] {
    background-color: #18324F !important;
}

[data-testid="stDataFrame"] {
    border: 1px solid #315477;
}

a {
    color: #55B9FF !important;
    font-weight: bold;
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
            return f"${value / 1_000_000_000:.2f} mlrd"

        elif abs(value) >= 1_000_000:
            return f"${value / 1_000_000:.2f} mln"

        elif abs(value) >= 1_000:
            return f"${value / 1_000:.2f} ming"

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


def foiz_format(value):
    try:
        if value is None or pd.isna(value):
            return "Ma'lumot yo'q"

        return f"{float(value) * 100:.2f}%"

    except (ValueError, TypeError):
        return "Ma'lumot yo'q"


def qiymat(info, key, default="Ma'lumot yo'q"):
    value = info.get(key, default)

    if value is None:
        return default

    return value


# ==========================================
# YANGILIKLARNI O'ZBEKCHAGA TARJIMA
# ==========================================

@st.cache_data(ttl=86400, show_spinner=False)
def uzbekcha_tarjima(matn):

    if not matn:
        return matn

    try:
        from deep_translator import GoogleTranslator

        tarjima = GoogleTranslator(
            source="auto",
            target="uz"
        ).translate(str(matn))

        return tarjima if tarjima else matn

    except Exception:
        return matn


# ==========================================
# AKSIYA MA'LUMOTLARI
# ==========================================

@st.cache_data(ttl=900, show_spinner=False)
def bir_soatlik_tarix(ticker):

    stock = yf.Ticker(ticker)

    data = stock.history(
        period="1mo",
        interval="1h",
        auto_adjust=True
    )

    return data


@st.cache_data(ttl=900, show_spinner=False)
def kompaniya_malumoti(ticker):

    stock = yf.Ticker(ticker)

    try:
        info = stock.info

        if isinstance(info, dict):
            return info

        return {}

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
# 4 SOATLIK GRAFIK YARATISH
# ==========================================

def tort_soatlik_grafik(data):

    if data is None or data.empty:
        return pd.DataFrame()

    df = data.copy()

    kerakli = [
        "Open", "High", "Low", "Close", "Volume"
    ]

    if not all(col in df.columns for col in kerakli):
        return pd.DataFrame()

    df = df.dropna(subset=kerakli)

    try:

        # AQSH birja vaqti bo'yicha 4H shamlar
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

    if not all(col in df.columns for col in required):
        return pd.DataFrame()

    df = df.dropna(subset=required)

    candle_range = df["High"] - df["Low"]

    candle_range = candle_range.replace(0, np.nan)

    clv = (
        (df["Close"] - df["Low"]) -
        (df["High"] - df["Close"])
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

st.caption(
    "AQSH aksiyalari | 4H grafik | 1H pul oqimi | Investorlar | Yangiliklar"
)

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
    st.write("Narx grafigi: 4 soat")
    st.write("Pul oqimi: 1 soat")
    st.write("Yangilanish: 15 daqiqa")

    st.markdown("---")

    if st.button(
        "🔄 Ma'lumotlarni yangilash",
        use_container_width=True
    ):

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

    st.error("Ticker noto'g'ri kiritildi.")
    st.stop()


# ==========================================
# MA'LUMOTLARNI YUKLASH
# ==========================================

with st.spinner(f"{ticker} ma'lumotlari yuklanmoqda..."):

    try:

        history_1h = bir_soatlik_tarix(ticker)

        info = kompaniya_malumoti(ticker)

    except Exception as e:

        st.error(f"Ma'lumot olishda xatolik: {e}")
        st.stop()


if history_1h is None or history_1h.empty:

    st.error(
        "1 soatlik ma'lumot topilmadi. "
        "Ticker to'g'riligini tekshiring."
    )

    st.stop()


# 4H grafik uchun ma'lumot

history_4h = tort_soatlik_grafik(history_1h)


if history_4h.empty:

    st.error("4 soatlik grafikni yaratib bo'lmadi.")
    st.stop()


# ==========================================
# KOMPANIYA MA'LUMOTI
# ==========================================

company_name = qiymat(
    info,
    "longName",
    ticker
)

# Joriy narx: oxirgi 1H shamdan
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


st.markdown(
    f"""
    <div class="metric-card">

        <div class="metric-label">
            Joriy narx — oxirgi mavjud 1H sham
        </div>

        <div class="metric-value">
            ${current_price:,.2f}
        </div>

        <div class="{'green' if price_change >= 0 else 'red'}">

            {'▲' if price_change >= 0 else '▼'}

            ${price_change:,.2f}
            ({price_change_pct:.2f}%)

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

volume = history_1h["Volume"].iloc[-1]

avg_volume = info.get("averageVolume")

with col1:

    st.metric(
        "Market Cap",
        pul_format(market_cap)
    )


with col2:

    st.metric(
        "Oxirgi 1H hajm",
        son_format(volume)
    )


with col3:

    st.metric(
        "O'rtacha kunlik hajm",
        son_format(avg_volume)
    )


with col4:

    st.metric(
        "Sektor",
        qiymat(info, "sector")
    )


st.markdown("---")


# ==========================================
# PUL OQIMI - FAQAT 1 SOATLIK
# ==========================================

st.header("💰 Pul oqimi tahlili")

st.caption(
    "Pul oqimi alohida 1 soatlik shamlar asosida hisoblanadi."
)

flow = pul_oqimi_hisobla(history_1h)


if flow.empty:

    st.warning(
        "Pul oqimini hisoblash uchun ma'lumot yetarli emas."
    )

else:

    total_buy = flow["Xarid bosimi"].sum()

    total_sell = flow["Sotuv bosimi"].sum()

    net_flow = total_buy - total_sell

    c1, c2, c3 = st.columns(3)

    with c1:

        st.markdown(
            f"""
            <div class="metric-card">

                <div class="metric-label">
                    Taxminiy xarid bosimi
                </div>

                <div class="metric-value green">
                    {pul_format(total_buy)}
                </div>

            </div>
            """,
            unsafe_allow_html=True
        )


    with c2:

        st.markdown(
            f"""
            <div class="metric-card">

                <div class="metric-label">
                    Taxminiy sotuv bosimi
                </div>

                <div class="metric-value red">
                    {pul_format(total_sell)}
                </div>

            </div>
            """,
            unsafe_allow_html=True
        )


    with c3:

        st.markdown(
            f"""
            <div class="metric-card">

                <div class="metric-label">
                    Taxminiy sof oqim
                </div>

                <div class="metric-value">
                    {pul_format(net_flow)}
                </div>

            </div>
            """,
            unsafe_allow_html=True
        )


    st.caption(
        "Hisob-kitob 1H sham narxi va hajmi asosidagi taxminiy "
        "xarid-sotuv bosimidir. Bu haqiqiy orderlar yoki "
        "institutsional pul tranzaksiyalarining bevosita o'lchovi emas."
    )


    # 1H xarid va sotuv grafigi

    flow_chart = go.Figure()

    flow_chart.add_trace(
        go.Bar(
            x=flow.index,
            y=flow["Xarid bosimi"],
            name="Xarid bosimi",
            marker_color="#00E5A0"
        )
    )

    flow_chart.add_trace(
        go.Bar(
            x=flow.index,
            y=flow["Sotuv bosimi"],
            name="Sotuv bosimi",
            marker_color="#FF526D"
        )
    )

    flow_chart.update_layout(

        title="1 SOATLIK XARID VA SOTUV BOSIMI",

        template="plotly_dark",

        barmode="group",

        height=430,

        xaxis_title="Vaqt",

        yaxis_title="Taxminiy dollar qiymati",

        font=dict(
            color="white",
            size=13
        ),

        paper_bgcolor="#071321",

        plot_bgcolor="#0D1E31"

    )

    st.plotly_chart(
        flow_chart,
        use_container_width=True
    )


    # Jamlangan oqim

    net_chart = go.Figure()

    net_chart.add_trace(

        go.Scatter(

            x=flow.index,

            y=flow["Sof oqim"].cumsum(),

            mode="lines",

            name="Jamlangan pul oqimi",

            line=dict(
                color="#00E5A0",
                width=3
            )

        )

    )

    net_chart.update_layout(

        title="1 SOATLIK JAMLANGAN TAXMINIY PUL OQIMI",

        template="plotly_dark",

        height=350,

        font=dict(color="white"),

        paper_bgcolor="#071321",

        plot_bgcolor="#0D1E31"

    )

    st.plotly_chart(
        net_chart,
        use_container_width=True
    )


# ==========================================
# INSTITUTSIONAL INVESTORLAR
# ==========================================

st.markdown("---")

st.header("🏦 Institutsional investorlar")

st.caption(
    "Ochiq hisobotlardan olingan ma'lumotlar. "
    "Ular investorlarning ayni vaqtda savdo qilayotganini bildirmaydi."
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
            "Institutsional investorlar jadvali mavjud emas."
        )


with tab2:

    if funds is not None and not funds.empty:

        st.dataframe(
            funds,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "Investitsiya fondlari haqida ma'lumot topilmadi."
        )


# ==========================================
# YANGILIKLAR VA KATALIZATORLAR
# ==========================================

st.markdown("---")

st.header("📰 Yangiliklar va katalizatorlar")

st.caption(
    "Yangiliklar o'zbek tiliga avtomatik tarjima qilinadi."
)

news = yangiliklar(ticker)

if news:

    for item in news[:10]:

        content = item.get("content", item)

        if not isinstance(content, dict):
            continue

        title = content.get(
            "title",
            "Yangilik"
        )

        publisher = content.get(
            "publisher",
            "Manba ko'rsatilmagan"
        )

        # Ba'zi Yahoo Finance javoblarida publisher obyekt bo'ladi

        if isinstance(publisher, dict):

            publisher = publisher.get(
                "displayName",
                "Manba ko'rsatilmagan"
            )


        # Yangilik havolasi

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


        # Sana

        pub_date = content.get(
            "pubDate",
            ""
        )


        # Tarjima

        uz_title = uzbekcha_tarjima(title)


        st.markdown(
            f"### {uz_title}"
        )

        st.caption(
            f"Manba: {publisher}"
        )

        if pub_date:

            st.caption(
                f"Chop etilgan vaqt: {pub_date}"
            )


        if link:

            st.markdown(
                f"[Asl yangilikni o'qish]({link})"
            )


        if uz_title != title:

            with st.expander("Asl inglizcha sarlavha"):

                st.write(title)


        st.markdown("---")


else:

    st.info(
        "Hozircha ushbu aksiya bo'yicha yangilik topilmadi."
    )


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

        st.info(
            "Daromad hisoboti sanasi mavjud emas."
        )


elif isinstance(calendar, dict):

    for key, value in calendar.items():

        st.write(
            f"**{key}:** {value}"
        )


elif calendar is not None:

    st.write(calendar)


else:

    st.info(
        "Daromad kalendari ma'lumoti topilmadi."
    )


st.caption(
    "FDA qarorlari, klinik sinovlar, shartnomalar va boshqa "
    "kelajakdagi katalizatorlar to'liq qamrab olinmaydi. "
    "Buning uchun alohida rasmiy manbalar kerak."
)


# ==========================================
# O'XSHASH KOMPANIYALAR
# ==========================================

st.markdown("---")

st.header("🔗 O'xshash kompaniyalar")

peers = OXS_HASH.get(ticker, [])

if peers:

    peer_cols = st.columns(len(peers))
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
    st.info("Bu ticker uchun o'xshash kompaniyalar ro'yxati mavjud emas.")
