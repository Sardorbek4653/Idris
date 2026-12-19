
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timezone

# =====================================================
# IDRIS 2.1 | INSTITUTIONAL INVESTMENT INTELLIGENCE
# NASDAQ + NYSE
# =====================================================

st.set_page_config(
    page_title="IDRIS Investment",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------------- DESIGN ----------------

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
div[data-testid="stDataFrame"] {
    border: 1px solid #1c4059;
    border-radius: 10px;
}
hr {
    border-color: #1b354d;
}
</style>
""", unsafe_allow_html=True)


# ---------------- HEADER ----------------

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


# ---------------- TARJIMALAR ----------------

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

def pul_format(value):
    if value is None:
        return "Mavjud emas"

    try:
        value = float(value)
    except (ValueError, TypeError):
        return "Mavjud emas"

    if not np.isfinite(value):
        return "Mavjud emas"

    if abs(value) >= 1e12:
        return f"${value/1e12:.2f}T"
    elif abs(value) >= 1e9:
        return f"${value/1e9:.2f}B"
    elif abs(value) >= 1e6:
        return f"${value/1e6:.2f}M"
    elif abs(value) >= 1e3:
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


def sektor_tarjima(value):
    return SEKTORLAR.get(value, value or "Noma'lum")


def birja_tarjima(value):
    return BIRJALAR.get(value, value or "Noma'lum")


# ---------------- MA'LUMOTLAR ----------------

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

    try:
        result["institutsional"] = stock.institutional_holders
    except Exception:
        result["institutsional"] = None

    try:
        result["fondlar"] = stock.mutualfund_holders
    except Exception:
        result["fondlar"] = None

    try:
        result["asosiy"] = stock.major_holders
    except Exception:
        result["asosiy"] = None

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


# ---------------- PUL OQIMI ----------------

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


# ---------------- O'XSHASH KOMPANIYALAR ----------------

OXS HASH = {}

