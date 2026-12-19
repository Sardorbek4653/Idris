
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime

# =====================================================
# IDRIS INVESTMENT
# NASDAQ + NYSE
# =====================================================

st.set_page_config(
    page_title="IDRIS Investment",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =====================================================
# 1. DIZAYN
# =====================================================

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
h1,h2,h3,h4 {
    color: #edf5ff !important;
}
p,label,span {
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
.stButton button,
.stFormSubmitButton button {
    background: #16c784;
    color: #06131c;
    border: none;
    border-radius: 8px;
    font-weight: bold;
}
.stButton button:hover,
.stFormSubmitButton button:hover {
    background: #21e6a1;
    color: #06131c;
}
hr {
    border-color: #1b354d;
}
</style>
""", unsafe_allow_html=True)

# =====================================================
# 2. SARLAVHA
# =====================================================

st.markdown("""
<div style="padding:10px 0">
<h1 style="font-size:45px;letter-spacing:5px;margin-bottom:0">
IDRIS <span style="color:#16c784">INVESTMENT</span>
</h1>
<p style="color:#8299b1;font-size:13px;letter-spacing:2px">
INSTITUTIONAL FLOW • YIRIK INVESTORLAR • KATALIZATORLAR
</p>
</div>
""", unsafe_allow_html=True)

st.divider()

# =====================================================
# 3. TARJIMALAR
# =====================================================

SEKTORLAR = {
    "Technology": "Texnologiya",
    "Healthcare": "Sog‘liqni saqlash",
    "Financial Services": "Moliyaviy xizmatlar",
    "Consumer Cyclical": "Iste'mol tovarlari",
    "Consumer Defensive": "Kundalik iste'mol tovarlari",
    "Communication Services": "Aloqa xizmatlari",
    "Industrials": "Sanoat",
    "Energy": "Energetika",
    "Basic Materials": "Xomashyo",
    "Real Estate": "Ko‘chmas mulk",
    "Utilities": "Kommunal xizmatlar"
}

BIRJALAR = {
    "NMS": "NASDAQ",
    "NGM": "NASDAQ",
    "NCM": "NASDAQ",
    "NYQ": "NYSE"
}

def sektor_tarjima(value):
    return SEKTORLAR.get(value, value or "Noma'lum")

def birja_tarjima(value):
    return BIRJALAR.get(value, value or "Noma'lum")

def pul_format(value):
    try:
        value = float(value)
        if not np.isfinite(value):
            return "Mavjud emas"
    except (ValueError, TypeError):
        return "Mavjud emas"

    if abs(value) >= 1e12:
        return f"${value/1e12:.2f}T"
    if abs(value) >= 1e9:
        return f"${value/1e9:.2f}B"
    if abs(value) >= 1e6:
        return f"${value/1e6:.2f}M"
    if abs(value) >= 1e3:
        return f"${value/1e3:.2f}K"
    return f"${value:,.2f}"

def foiz_format(value):
    try:
        return f"{float(value):+.2f}%"
    except (ValueError, TypeError):
        return "Mavjud emas"

def sana_format(value):
    try:
        return pd.to_datetime(value).strftime("%Y-%m-%d")
    except Exception:
        return "Noma'lum"

# =====================================================
# 4. O'XSHASH KOMPANIYALAR
# =====================================================

OXS_HASH = {
    "NVDA": ["AMD", "AVGO", "MRVL", "QCOM", "ARM"],
    "AMD": ["NVDA", "INTC", "AVGO", "MRVL", "QCOM"]
}


# =====================================================
# 4. O'XSHASH KOMPANIYALAR
# =====================================================

OXS_HASH = {
    "NVDA": ["AMD", "AVGO", "MRVL", "QCOM", "ARM"],
    "AMD": ["NVDA", "INTC", "AVGO", "MRVL", "QCOM"],
    "AVGO": ["NVDA", "AMD", "MRVL", "QCOM", "ARM"],
    "MRVL": ["NVDA", "AMD", "AVGO", "QCOM", "INTC"],
    "QCOM": ["NVDA", "AMD", "AVGO", "MRVL", "ARM"],
    "INTC": ["AMD", "NVDA", "QCOM", "AVGO", "MRVL"],
    "LLY": ["NVO", "ABBV", "MRK", "JNJ", "AMGN"],
    "NVO": ["LLY", "ABBV", "MRK", "JNJ", "AMGN"],
    "SMCI": ["DELL", "HPE", "ANET", "NVDA"],
    "SNDK": ["MU", "WDC", "STX", "PSTG"],
    "PLUG": ["FCEL", "BE", "BLDP", "CHPT"]
}

# =====================================================
# 5. MA'LUMOTLARNI OLISH
# =====================================================

@st.cache_data(ttl=900, show_spinner=False)
def aksiya_tarixi(ticker, period, interval):
    return yf.Ticker(ticker).history(
        period=period,
        interval=interval,
        auto_adjust=True
    )

@st.cache_data(ttl=1800, show_spinner=False)
def kompaniya_info(ticker):
    return yf.Ticker(ticker).info

@st.cache_data(ttl=3600, show_spinner=False)
def investorlar(ticker):
    stock = yf.Ticker(ticker)
    result = {}

    for key, attribute in [
        ("institutsional", "institutional_holders"),
        ("fondlar", "mutualfund_holders"),
        ("asosiy", "major_holders")
    ]:
        try:
            result[key] = getattr(stock, attribute)
        except Exception:
            result[key] = None

    return result

@st.cache_data(ttl=1800, show_spinner=False)
def kompaniya_yangiliklari(ticker):
    try:
        return yf.Ticker(ticker).news
    except Exception:
        return []

@st.cache_data(ttl=1800, show_spinner=False)
def daromad_kalendari(ticker):
    try:
        return yf.Ticker(ticker).calendar
    except Exception:
        return None

# =====================================================
# 6. PUL OQIMI HISOBLASH
# =====================================================

def pul_oqimi_hisobla(df):
    data = df.copy()

    farq = (
        data["High"] - data["Low"]
    ).replace(0, np.nan)

    clv = (
        (data["Close"] - data["Low"]) -
        (data["High"] - data["Close"])
    ) / farq

    clv = clv.fillna(0).clip(-1, 1)

    data["Kirim"] = (
        data["Volume"] *
        ((clv + 1) / 2) *
        data["Close"]
    )

    data["Chiqim"] = (
        data["Volume"] *
        ((1 - clv) / 2) *
        data["Close"]
    )

    data["SofOqim"] = (
        data["Kirim"] - data["Chiqim"]
    )

    data["JamlanganOqim"] = (
        data["SofOqim"].cumsum()
    )

    return data

# =====================================================
# 7. SIDEBAR
# =====================================================

with st.sidebar:
    st.markdown("## IDRIS BOSHQARUVI")

    davr = st.selectbox(
        "TAHLIL DAVRI",
        ["1mo", "3mo", "6mo", "1y"],
        index=1,
        format_func=lambda x: {
            "1mo": "1 oy",
            "3mo": "3 oy",
            "6mo": "6 oy",
            "1y": "1 yil"
        }[x]
    )

    interval = st.selectbox(
        "GRAFIK ORALIG‘I",
        ["1d", "1wk"],
        format_func=lambda x: {
            "1d": "Kunlik",
            "1wk": "Haftalik"
        }[x]
    )

    st.divider()
    st.success("NASDAQ + NYSE")
    st.caption("IDRIS INVESTMENT")

# =====================================================
# 8. AKSIYA QIDIRISH
# =====================================================

with st.form("qidiruv_formasi"):
    ticker = st.text_input(
        "AKSIYA TIKERINI KIRITING",
        value="NVDA",
        placeholder="Masalan: NVDA, AMD, MRVL, LLY"
    ).strip().upper()

    qidirish = st.form_submit_button(
        "AKSIYANI TAHLIL QILISH",
        use_container_width=True
    )

if qidirish:
    st.session_state["ticker"] = ticker

symbol = st.session_state.get("ticker", "")

# =====================================================
# 9. ASOSIY TAHLIL
# =====================================================

if symbol:

    try:
        with st.spinner("Ma'lumotlar yuklanmoqda..."):
            info = kompaniya_info(symbol)
            hist = aksiya_tarixi(symbol, davr, interval)

        if hist is None or hist.empty:
            st.error("Aksiya topilmadi. Tiker nomini tekshiring.")
            st.stop()

        exchange = info.get("exchange", "")
        allowed = ["NMS", "NGM", "NCM", "NYQ"]

        if exchange not in allowed:
            st.error(
                "Bu aksiya NASDAQ yoki NYSE birjasida ekanligi "
                "tasdiqlanmadi."
            )
            st.stop()

        company = (
            info.get("longName")
            or info.get("shortName")
            or symbol
        )

        price = float(hist["Close"].iloc[-1])
        previous = (
            float(hist["Close"].iloc[-2])
            if len(hist) > 1 else price
        )

        change = (
            (price / previous - 1) * 100
            if previous else 0
        )

        cap = info.get("marketCap")
        sector = sektor_tarjima(info.get("sector"))
        industry = info.get("industry", "Noma'lum")

        # =================================================
        # 10. KOMPANIYA HAQIDA
        # =================================================

        st.markdown("## 📊 KOMPANIYA HAQIDA")
        st.markdown(f"### {company} ({symbol})")

        a, b, c, d = st.columns(4)

        a.metric(
            "AKSIYA NARXI",
            f"${price:,.2f}",
            foiz_format(change)
        )

        b.metric(
            "BOZOR KAPITALIZATSIYASI",
            pul_format(cap)
        )

        c.metric("SEKTOR", sector)
        d.metric("BIRJA", birja_tarjima(exchange))

        st.caption(f"Faoliyat yo‘nalishi: {industry}")

        st.divider()

        # =================================================
        # 11. PUL KIRIMI VA CHIQIMI
        # =================================================

        st.markdown("## 💰 PUL KIRIMI VA CHIQIMI")

        flow = pul_oqimi_hisobla(hist)

        buy = flow["Kirim"].sum()
        sell = flow["Chiqim"].sum()
        net = buy - sell

        a, b, c = st.columns(3)

        a.metric(
            "TAXMINIY PUL KIRIMI",
            pul_format(buy)
        )

        b.metric(
            "TAXMINIY PUL CHIQIMI",
            pul_format(sell)
        )

        c.metric(
            "SOF PUL OQIMI",
            pul_format(net),
            "Kirim ustun" if net > 0 else "Chiqim ustun"
        )

        st.caption(
            "Hisob-kitob narx va savdo hajmiga asoslangan taxminiy "
            "xarid-sotuv bosimini ko‘rsatadi. Bu haqiqiy pul "
            "o‘tkazmalarining aniq hisobi emas."
        )

        fig = go.Figure()

        fig.add_trace(go.Bar(
            x=flow.index,
            y=flow["Kirim"],
            name="Pul kirimi"
        ))

        fig.add_trace(go.Bar(
            x=flow.index,
            y=-flow["Chiqim"],
            name="Pul chiqimi"
        ))

        fig.update_layout(
            template="plotly_dark",
            barmode="relative",
            title="Kunlik taxminiy pul kirimi va chiqimi",
            height=420
        )

        st.plotly_chart(fig, use_container_width=True)

        fig2 = go.Figure()

        fig2.add_trace(go.Scatter(
            x=flow.index,
            y=flow["JamlanganOqim"],
            mode="lines",
            name="Jamlangan sof oqim",
            line=dict(color="#16c784", width=3)
        ))

        fig2.update_layout(
            template="plotly_dark",
            title="Jamlangan sof pul oqimi",
            height=350
        )

        st.plotly_chart(fig2, use_container_width=True)

        st.markdown("### SO‘NGGI PUL OQIMI")

        table = flow.tail(15).copy()

        table = table.rename(columns={
            "Close": "Yopilish narxi",
            "Volume": "Savdo hajmi",
            "Kirim": "Pul kirimi",
            "Chiqim": "Pul chiqimi",
            "SofOqim": "Sof oqim"
        })

        st.dataframe(
            table[[
                "Yopilish narxi",
                "Savdo hajmi",
                "Pul kirimi",
                "Pul chiqimi",
                "Sof oqim"
            ]].sort_index(ascending=False),
            use_container_width=True
        )

        st.divider()

        # =================================================
        # 12. YIRIK INVESTORLAR
        # =================================================

        st.markdown("## 🏦 YIRIK FONDLAR VA INVESTORLAR")

        with st.spinner("Investorlar ma'lumotlari yuklanmoqda..."):
            holders = investorlar(symbol)

        major = holders.get("asosiy")
        institutional = holders.get("institutsional")
        funds = holders.get("fondlar")

        if major is not None and not major.empty:
            st.markdown("### Egalik tarkibi")
            st.dataframe(major, use_container_width=True)

        if institutional is not None and not institutional.empty:

            st.markdown("### Institutsional investorlar")

            st.dataframe(
                institutional,
                use_container_width=True
            )

            if "Shares" in institutional.columns:
                try:
                    chart_data = institutional.copy()

                    chart_data["Shares"] = pd.to_numeric(
                        chart_data["Shares"],
                        errors="coerce"
                    )

                    chart_data = chart_data.dropna(
                        subset=["Shares"]
                    )

                    chart_data = chart_data.sort_values(
                        "Shares"
                    ).tail(15)

                    fig3 = go.Figure(go.Bar(
                        x=chart_data["Shares"],
                        y=chart_data["Holder"].astype(str),
                        orientation="h",
                        marker_color="#16c784"
                    ))

                    fig3.update_layout(
                        template="plotly_dark",
                        title="Yirik institutsional investorlar",
                        height=500
                    )

                    st.plotly_chart(
                        fig3,
                        use_container_width=True
                    )

                except Exception:
                    pass

        else:
            st.warning(
                "Institutsional investorlar ma'lumoti topilmadi."
            )

        if funds is not None and not funds.empty:
            st.markdown("### Investitsiya fondlari")
            st.dataframe(funds, use_container_width=True)

        st.info(
            "Bu ma'lumotlar e'lon qilingan hisobotlarga asoslanadi. "
            "13F hisobotlari odatda chorak tugaganidan keyin "
            "45 kungacha kechikishi mumkin. Bank nomi har doim "
            "aksiyaning haqiqiy egasi degani emas."
        )

        st.divider()

        # =================================================
        # 13. KATALIZATORLAR
        # =================================================

        st.markdown("## 🚀 KUTILAYOTGAN KATALIZATORLAR")

        calendar = daromad_kalendari(symbol)
        found_earnings = []

        if isinstance(calendar, dict):

            dates = calendar.get("Earnings Date", [])

            if not isinstance(dates, (list, tuple, np.ndarray)):
                dates = [dates]

            for date in dates:
                try:
                    dt = pd.Timestamp(date)

                    if dt.tzinfo is not None:
                        dt = dt.tz_localize(None)

                    if dt.date() >= datetime.now().date():
                        found_earnings.append(dt)

                except Exception:
                    continue

        elif isinstance(calendar, pd.DataFrame):

            if "Earnings Date" in calendar.index:

                for date in calendar.loc["Earnings Date"].dropna():
                    try:
                        dt = pd.Timestamp(date)

                        if dt.tzinfo is not None:
                            dt = dt.tz_localize(None)

                        if dt.date() >= datetime.now().date():
                            found_earnings.append(dt)

                    except Exception:
                        continue

        if found_earnings:

            for date in sorted(set(found_earnings)):
                st.success(
                    f"📅 Kutilayotgan moliyaviy hisobot: "
                    f"{date.strftime('%Y-%m-%d')}"
                )

        else:
            st.warning(
                "Kelgusi moliyaviy hisobot sanasi topilmadi."
            )

        st.markdown("### SO‘NGGI KOMPANIYA YANGILIKLARI")

        news = kompaniya_yangiliklari(symbol)

        if news:

            for item in news[:12]:

                content = item.get("content", item)

                title = content.get(
                    "title",
                    "Yangilik sarlavhasi mavjud emas"
                )

                publisher = content.get("provider", {})

                if isinstance(publisher, dict):
                    publisher = publisher.get("displayName", "")

                link = content.get("canonicalUrl", {})

                if isinstance(link, dict):
                    link = link.get("url", "")

                if not link:
                    link = content.get("clickThroughUrl", {})

                    if isinstance(link, dict):
                        link = link.get("url", "")

                date = content.get("pubDate", "")

                st.markdown(f"**{title}**")

                if publisher:
                    st.caption(
                        f"Manba: {publisher} | Sana: {sana_format(date)}"
                    )

                if link:
                    st.markdown(f"[Asl xabarni ochish]({link})")

                st.markdown("---")

        else:
            st.info("Hozircha yangiliklar topilmadi.")

        st.warning(
            "FDA qarorlari, klinik sinovlar, yangi shartnomalar "
            "va boshqa maxsus katalizatorlar ushbu bepul ma'lumot "
            "manbasida to‘liq bo‘lmasligi mumkin. Rasmiy manbalarda "
            "tekshirish zarur."
        )

        st.divider()

        # =================================================
        # 14. O'XSHASH KOMPANIYALAR
        # =================================================

        st.markdown("## 🔗 O‘XSHASH KOMPANIYALAR")

        peers = OXS_HASH.get(symbol, [])

        if peers:

            peer_rows = []

            with st.spinner("O‘xshash kompaniyalar yuklanmoqda..."):

                for peer in peers:
                    try:
                        pinfo = kompaniya_info(peer)
                        phist = aksiya_tarixi(peer, "1mo", "1d")

                        if phist is None or phist.empty:
                            continue

                        pexchange = pinfo.get("exchange", "")

                        if pexchange not in allowed:
                            continue

                        pprice = float(phist["Close"].iloc[-1])

                        pprevious = (
                            float(phist["Close"].iloc[-2])
                            if len(phist) > 1 else pprice
                        )

                        pchange = (
                            (pprice / pprevious - 1) * 100
                            if pprevious else 0
                        )

                        peer_rows.append({
                            "Tiker": peer,
                            "Kompaniya": pinfo.get("shortName", peer),
                            "Birja": birja_tarjima(pexchange),
                            "Narx": f"${pprice:,.2f}",
                            "O‘zgarish %": foiz_format(pchange),
                            "Kapitalizatsiya": pul_format(
                                pinfo.get("marketCap")
                            )
                        })

                    except Exception:
                        continue

            if peer_rows:
                st.dataframe(
                    pd.DataFrame(peer_rows),
                    use_container_width=True
                )
            else:
                st.info("O‘xshash kompaniyalar ma'lumoti topilmadi.")

        else:
            st.info(
                "Bu tiker uchun o‘xshash kompaniyalar ro‘yxati "
                "hali qo‘shilmagan."
            )

        st.divider()

        # =================================================
        # 15. NARX GRAFIGI
        # =================================================

        st.markdown("## 📈 AKSIYA NARXI GRAFIGI")

        fig4 = go.Figure()

        fig4.add_trace(go.Candlestick(
            x=hist.index,
            open=hist["Open"],
            high=hist["High"],
            low=hist["Low"],
            close=hist["Close"],
            name=symbol
        ))

        fig4.update_layout(
            template="plotly_dark",
            height=550,
            title=f"{symbol} — shamlar grafigi",
            xaxis_rangeslider_visible=False
        )

        st.plotly_chart(
            fig4,
            use_container_width=True
        )

        st.divider()

        st.markdown("""
        <div style="text-align:center;padding:20px">
        <h3 style="letter-spacing:4px;color:#16c784">
        IDRIS INVESTMENT
        </h3>
        <p style="color:#8299b1">
        Professional fond bozori tahlili platformasi
        </p>
        </div>
        """, unsafe_allow_html=True)

    except Exception as error:

        st.error("Tahlil vaqtida xatolik yuz berdi.")
        st.code(str(error))

        st.info(
            "Tiker nomi, internet aloqasi yoki ma'lumot "
            "manbasini tekshiring."
        )

else:

    st.info(
        "Boshlash uchun aksiya tikeri kiriting. "
        "Masalan: NVDA, AMD, MRVL, LLY."
    )
    
