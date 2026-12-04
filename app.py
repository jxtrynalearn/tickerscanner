import json
from html import escape
from datetime import date, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Ticker Scanner", page_icon="📈", layout="wide")

# TradingView-inspired dark terminal styling
st.markdown("""
<style>
:root { --tv-bg:#131722; --tv-panel:#1e222d; --tv-border:#2a2e39; --tv-text:#d1d4dc; --tv-muted:#787b86; --tv-green:#089981; --tv-red:#f23645; }
.stApp { background:var(--tv-bg); color:var(--tv-text); }
[data-testid="stHeader"] { background:rgba(19,23,34,.96); }
.block-container { padding-top:4.5rem; padding-bottom:2rem; max-width:1600px; }
h1,h2,h3,h4 { color:#f0f3fa !important; letter-spacing:-.02em; }
p, label, .stMarkdown { color:var(--tv-text); }
[data-testid="stMetric"] { background:var(--tv-panel); border:1px solid var(--tv-border); padding:13px 15px; border-radius:7px; }
[data-testid="stMetricLabel"] { color:var(--tv-muted) !important; font-size:.78rem; }
[data-testid="stMetricValue"] { color:#f0f3fa !important; font-size:1.35rem; }
[data-testid="stMetricDelta"] { font-size:.82rem; }
[data-testid="stTabs"] [role="tablist"] { gap:8px; border-bottom:1px solid var(--tv-border); }
[data-testid="stTabs"] button[role="tab"] { color:var(--tv-muted); padding:10px 15px; }
[data-testid="stTabs"] button[aria-selected="true"] { color:#f0f3fa; border-bottom:2px solid #2962ff; }
[data-testid="stDataFrame"] { border:1px solid var(--tv-border); border-radius:7px; overflow:hidden; }
.stTextInput input, .stNumberInput input, [data-baseweb="select"] > div { background:#1e222d !important; color:#d1d4dc !important; border-color:#363a45 !important; }
.stButton button { background:#2962ff; color:white; border:0; border-radius:5px; font-weight:600; width: 100%; }
.stButton button:hover { background:#1e53e5; color:white; border:0; }
.tv-topbar { display:flex; justify-content:space-between; align-items:center; gap:16px; padding:12px 16px; margin-bottom:12px; background:#1e222d; border:1px solid #2a2e39; border-radius:7px; }
.tv-brand { font-size:1.02rem; font-weight:750; color:#f0f3fa; letter-spacing:.02em; }
.tv-tag { color:#787b86; font-size:.76rem; }
.tv-symbol { font-size:1.55rem; font-weight:700; color:#f0f3fa; margin:0; }
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=900, show_spinner=False)
def fetch_ticker_data(ticker: str, period: str, interval: str):
    stock = yf.Ticker(ticker)
    # Yahoo does not consistently provide native 4-hour candles; aggregate hourly bars.
    fetch_interval = "1h" if interval == "4h" else interval
    history = stock.history(period=period, interval=fetch_interval, auto_adjust=False)
    if history is not None and not history.empty and interval == "4h":
        history = history.resample("4h").agg({
            "Open": "first", "High": "max", "Low": "min",
            "Close": "last", "Volume": "sum",
        }).dropna(subset=["Open", "High", "Low", "Close"])
    info = {}
    try:
        info = stock.info or {}
    except Exception:
        pass
    try:
        income = stock.quarterly_income_stmt
    except Exception:
        income = pd.DataFrame()
    try:
        balance = stock.quarterly_balance_sheet
    except Exception:
        balance = pd.DataFrame()
    try:
        cashflow = stock.quarterly_cashflow
    except Exception:
        cashflow = pd.DataFrame()
    try:
        annual_income = stock.income_stmt
    except Exception:
        annual_income = pd.DataFrame()
    return history, info, income, balance, cashflow, annual_income


def fmt_num(value, currency="$", decimals=2):
    if value is None:
        return "N/A"
    try:
        if pd.isna(value) or not np.isfinite(float(value)):
            return "N/A"
        return f"{currency}{float(value):,.{decimals}f}"
    except (TypeError, ValueError):
        return "N/A"


def fmt_large(value, currency="$"):
    try:
        if value is None or pd.isna(value) or not np.isfinite(float(value)):
            return "N/A"
        value = float(value)
        if abs(value) >= 1e12:
            return f"{currency}{value/1e12:,.2f}T"
        if abs(value) >= 1e9:
            return f"{currency}{value/1e9:,.2f}B"
        if abs(value) >= 1e6:
            return f"{currency}{value/1e6:,.2f}M"
        return f"{currency}{value:,.0f}"
    except (TypeError, ValueError):
        return "N/A"


def first_present(info, *keys):
    for key in keys:
        value = info.get(key)
        if value is not None:
            try:
                if not pd.isna(value):
                    return value
            except (TypeError, ValueError):
                return value
    return None


def safe_ratio(numerator, denominator):
    try:
        n, d = float(numerator), float(denominator)
        if not np.isfinite(n) or not np.isfinite(d) or d == 0:
            return None
        return n / d
    except (TypeError, ValueError):
        return None


def display_statement(frame, title):
    st.subheader(title)
    if frame is None or frame.empty:
        st.info("No statement data returned for this ticker.")
        return
    df = frame.copy()
    df.columns = [pd.to_datetime(c).strftime("%Y-%m-%d") if not isinstance(c, str) else c for c in df.columns]
    display_df = df.copy()
    for col in display_df.columns:
        display_df[col] = display_df[col].map(format_statement_value)
    st.dataframe(display_df, use_container_width=True, height=380)


def format_statement_value(value, label=None):
    try:
        if value is None or pd.isna(value):
            return "—"
        number = float(value)
        if not np.isfinite(number):
            return "—"
        if label == "Diluted EPS":
            return f"{number:,.2f}"
        if number.is_integer():
            return f"{number:,.0f}"
        return f"{number:,.2f}"
    except (TypeError, ValueError):
        return str(value)


def statement_value(frame, possible_names):
    if frame is None or frame.empty:
        return None
    lookup = {str(index).strip().lower(): index for index in frame.index}
    for name in possible_names:
        original = lookup.get(name.lower())
        if original is not None:
            values = pd.to_numeric(frame.loc[original], errors="coerce").dropna()
            if not values.empty:
                return float(values.iloc[0])
    return None


def quarterly_series(frame, possible_names, periods=5):
    if frame is None or frame.empty:
        return pd.Series(dtype=float)
    lookup = {str(index).strip().lower(): index for index in frame.index}
    for name in possible_names:
        original = lookup.get(name.lower())
        if original is not None:
            values = pd.to_numeric(frame.loc[original], errors="coerce")
            pairs = []
            for col, value in values.items():
                if pd.isna(value):
                    continue
                try:
                    period = pd.to_datetime(col).strftime("%Y-%m-%d")
                except (TypeError, ValueError):
                    period = str(col)
                pairs.append((period, float(value)))
            if pairs:
                result = pd.Series({period: value for period, value in pairs}, dtype=float)
                return result.sort_index(ascending=False).head(periods)
    return pd.Series(dtype=float)


def build_value_investor_table(q_income, q_balance, q_cashflow):
    specs = [
        ("Revenue", q_income, ["Total Revenue", "Operating Revenue", "Revenue"], "money"),
        ("Gross profit", q_income, ["Gross Profit"], "money"),
        ("Operating income", q_income, ["Operating Income", "Operating Income or Loss"], "money"),
        ("Net income", q_income, ["Net Income", "Net Income Common Stockholders", "Net Income From Continuing Operation Net Minority Interest"], "money"),
        ("Diluted EPS", q_income, ["Diluted EPS", "Diluted EPS Continuing Operations"], "per_share"),
        ("Operating cash flow", q_cashflow, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities", "Total Cash From Operating Activities"], "money"),
        ("Capital expenditure", q_cashflow, ["Capital Expenditure", "Capital Expenditures"], "money"),
        ("Cash & equivalents", q_balance, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"], "money"),
        ("Total debt", q_balance, ["Total Debt", "Long Term Debt And Capital Lease Obligation"], "money"),
        ("Current assets", q_balance, ["Current Assets"], "money"),
        ("Current liabilities", q_balance, ["Current Liabilities"], "money"),
    ]
    series_by_metric = {}
    all_periods = set()
    for label, frame, aliases, kind in specs:
        series = quarterly_series(frame, aliases)
        series_by_metric[label] = (series, kind)
        all_periods.update(series.index.tolist())
    all_periods_sorted = sorted(all_periods, reverse=True)
    periods = all_periods_sorted[:4]
    if not periods:
        return pd.DataFrame()

    ocf = quarterly_series(q_cashflow, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities", "Total Cash From Operating Activities"], periods=8)
    capex = quarterly_series(q_cashflow, ["Capital Expenditure", "Capital Expenditures"], periods=8)
    fcf_values = {}
    for period in set(ocf.index).union(capex.index):
        operating = ocf.get(period, np.nan)
        expenditure = capex.get(period, np.nan)
        if pd.notna(operating) and pd.notna(expenditure):
            fcf_values[period] = float(operating) - abs(float(expenditure))
        elif pd.notna(operating):
            fcf_values[period] = float(operating)
    series_by_metric["Free cash flow (approx.)"] = (pd.Series(fcf_values, dtype=float).sort_index(ascending=False).head(5), "money")

    rows = []
    for label, _, _, _ in specs:
        series, kind = series_by_metric[label]
        row = {"Metric": label}
        for period in periods:
            value = series.get(period, np.nan)
            row[period] = format_statement_value(value, label) if pd.notna(value) else "—"
        current = series.get(periods[0], np.nan)
        previous = series.get(periods[1], np.nan) if len(periods) > 1 else np.nan
        year_ago_period = all_periods_sorted[4] if len(all_periods_sorted) > 4 else None
        year_ago = series.get(year_ago_period, np.nan) if year_ago_period else np.nan
        row["QoQ change"] = ("—" if pd.isna(current) or pd.isna(previous) else (f"{(current / previous - 1) * 100:+.1f}%" if previous > 0 else "n/m"))
        row["YoY change"] = ("—" if pd.isna(current) or pd.isna(year_ago) else (f"{(current / year_ago - 1) * 100:+.1f}%" if year_ago > 0 else "n/m"))
        rows.append(row)
    series, _ = series_by_metric["Free cash flow (approx.)"]
    row = {"Metric": "Free cash flow (approx.)"}
    for period in periods:
        value = series.get(period, np.nan)
        row[period] = format_statement_value(value, "Free cash flow") if pd.notna(value) else "—"
    current = series.get(periods[0], np.nan)
    previous = series.get(periods[1], np.nan) if len(periods) > 1 else np.nan
    year_ago_period = all_periods_sorted[4] if len(all_periods_sorted) > 4 else None
    year_ago = series.get(year_ago_period, np.nan) if year_ago_period else np.nan
    row["QoQ change"] = "—" if pd.isna(current) or pd.isna(previous) else (f"{(current / previous - 1) * 100:+.1f}%" if previous > 0 else "n/m")
    row["YoY change"] = "—" if pd.isna(current) or pd.isna(year_ago) else (f"{(current / year_ago - 1) * 100:+.1f}%" if year_ago > 0 else "n/m")
    rows.append(row)
    return pd.DataFrame(rows).set_index("Metric")


# Header section
st.markdown(
    "<div class='tv-topbar'><div><div class='tv-brand'>◈ MARKET DESK</div><div class='tv-tag'>EQUITY RESEARCH WORKSPACE</div></div><div class='tv-tag'>MARKET DATA · FUNDAMENTALS · VALUATION</div></div>",
    unsafe_allow_html=True,
)

# Main control toolbar (Ticker, Timeframe, Indicators Toggle)
c_ticker, c_interval, c_period, c_indicators, c_refresh = st.columns([1.15, 1.0, 1.35, 3.8, 0.8])

with c_ticker:
    ticker = st.text_input("Ticker", value="AAPL", label_visibility="collapsed").strip().upper()

with c_interval:
    interval_label = st.selectbox(
        "Candle", ["15 min", "30 min", "1 hour", "4 hours", "1 day", "1 week"],
        index=4, label_visibility="collapsed",
        help="Candle interval. Intraday history is limited by Yahoo Finance."
    )
    interval_map = {"15 min": "15m", "30 min": "30m", "1 hour": "1h", "4 hours": "4h", "1 day": "1d", "1 week": "1wk"}

with c_period:
    period_options = ["5 days", "1 month", "3 months", "6 months", "1 year", "2 years", "5 years", "10 years", "Max"]
    period_label = st.selectbox(
        "History", period_options, index=4, label_visibility="collapsed",
        help="Amount of historical data to display."
    )
    period_map = {"5 days": "5d", "1 month": "1mo", "3 months": "3mo", "6 months": "6mo", "1 year": "1y", "2 years": "2y", "5 years": "5y", "10 years": "10y", "Max": "max"}

with c_indicators:
    selected_indicators = st.multiselect(
        "Indicators",
        options=["Volume", "SMA 20", "SMA 50", "SMA 200", "EMA 20", "Bollinger Bands", "RSI (14)", "MACD"],
        default=["Volume"],
        label_visibility="collapsed",
        placeholder="Select technical indicators..."
    )

with c_refresh:
    refresh = st.button("Refresh", use_container_width=True)

# Parse multiselect toggles
show_volume = "Volume" in selected_indicators
show_sma20 = "SMA 20" in selected_indicators
show_sma50 = "SMA 50" in selected_indicators
show_sma200 = "SMA 200" in selected_indicators
show_ema20 = "EMA 20" in selected_indicators
show_bollinger = "Bollinger Bands" in selected_indicators
show_rsi = "RSI (14)" in selected_indicators
show_macd = "MACD" in selected_indicators

if not ticker:
    st.info("Enter a ticker in the input box above to begin.")
    st.stop()

if refresh:
    fetch_ticker_data.clear()

try:
    with st.spinner(f"Loading {ticker} data…"):
        requested_period = period_map[period_label]
        interval = interval_map[interval_label]
        # Intraday Yahoo history is restricted: 15m/30m are limited to about 1 month,
        # while hourly/4-hour candles are limited to about 2 years.
        if interval in ("15m", "30m") and requested_period not in ("5d", "1mo"):
            requested_period = "1mo"
        elif interval in ("1h", "4h") and requested_period in ("5y", "10y", "max"):
            requested_period = "2y"
        hist, info, q_income, q_balance, q_cashflow, annual_income = fetch_ticker_data(
            ticker, requested_period, interval
        )
except Exception as exc:
    st.error(f"Could not load data for {ticker}: {exc}")
    st.stop()

if hist is None or hist.empty:
    st.error("No price history was returned. Check the ticker symbol or try again later.")
    st.stop()

currency_code = info.get("currency", "USD") or "USD"
currency_symbol = "$" if currency_code == "USD" else f"{currency_code} "
company_name = info.get("longName") or info.get("shortName") or ticker

st.markdown(
    f"<div class='tv-symbol'>{escape(str(company_name))} <span style='color:#787b86'>({escape(str(ticker))})</span></div>",
    unsafe_allow_html=True,
)
desc = " • ".join(str(x) for x in [info.get("sector"), info.get("industry"), info.get("exchange")] if x)
if desc:
    st.caption(desc)

last_close = first_present(info, "currentPrice", "regularMarketPrice")
if last_close is None:
    last_close = hist["Close"].dropna().iloc[-1] if not hist["Close"].dropna().empty else None
prev_close = hist["Close"].dropna().iloc[-2] if len(hist["Close"].dropna()) > 1 else None
change_pct = safe_ratio(float(last_close) - float(prev_close), float(prev_close)) * 100 if last_close is not None and prev_close not in (None, 0) else None

# Calculations for chart
chart_hist = hist.copy()
close = pd.to_numeric(chart_hist["Close"], errors="coerce")

if show_sma20:
    chart_hist["SMA 20"] = close.rolling(20, min_periods=20).mean()
if show_sma50:
    chart_hist["SMA 50"] = close.rolling(50, min_periods=50).mean()
if show_sma200:
    chart_hist["SMA 200"] = close.rolling(200, min_periods=200).mean()
if show_ema20:
    chart_hist["EMA 20"] = close.ewm(span=20, adjust=False, min_periods=20).mean()
if show_bollinger:
    bb_mid = close.rolling(20, min_periods=20).mean()
    bb_std = close.rolling(20, min_periods=20).std()
    chart_hist["BB upper"] = bb_mid + 2 * bb_std
    chart_hist["BB lower"] = bb_mid - 2 * bb_std

st.markdown("### Chart · Price action")
chart_left, chart_right = st.columns([2.6, 1])
with chart_left:
    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=chart_hist.index,
        open=chart_hist["Open"],
        high=chart_hist["High"],
        low=chart_hist["Low"],
        close=chart_hist["Close"],
        name=ticker,
        increasing_line_color="#089981",
        increasing_fillcolor="#089981",
        decreasing_line_color="#f23645",
        decreasing_fillcolor="#f23645",
        whiskerwidth=0.4,
    ))
    overlay_colors = {
        "SMA 20": "#2962ff",
        "SMA 50": "#f59e0b",
        "SMA 200": "#a855f7",
        "EMA 20": "#06b6d4",
        "BB upper": "#64748b",
        "BB lower": "#64748b",
    }
    for indicator, color in overlay_colors.items():
        if indicator in chart_hist.columns:
            is_bb = indicator.startswith("BB ")
            fig.add_trace(go.Scatter(
                x=chart_hist.index,
                y=chart_hist[indicator],
                mode="lines",
                name=indicator,
                line=dict(
                    width=1.25 if is_bb else 1.6,
                    color=color,
                    dash="dot" if is_bb else "solid",
                ),
                opacity=0.75 if is_bb else 0.95,
                connectgaps=False,
            ))
    fig.update_layout(
        height=400,
        margin=dict(l=8, r=12, t=12, b=8),
        xaxis_rangeslider_visible=False,
        yaxis_title=f"Price ({currency_code})",
        xaxis=dict(showgrid=True, gridcolor="rgba(42,46,57,0.65)", zerolinecolor="#2a2e39"),
        yaxis=dict(showgrid=True, gridcolor="rgba(42,46,57,0.65)", zerolinecolor="#2a2e39", side="right"),
        template="plotly_dark",
        paper_bgcolor="#1e222d",
        plot_bgcolor="#131722",
        hovermode="x unified",
        legend=dict(
            orientation="h",
            x=0.01,
            y=0.99,
            xanchor="left",
            yanchor="top",
            bgcolor="rgba(30,34,45,0.78)",
            bordercolor="#2a2e39",
            borderwidth=1,
            font=dict(size=11),
        ),
    )
    st.plotly_chart(fig, use_container_width=True)

    if show_volume and "Volume" in chart_hist.columns:
        vol_colors = np.where(
            pd.to_numeric(chart_hist["Close"], errors="coerce") >= pd.to_numeric(chart_hist["Open"], errors="coerce"),
            "rgba(8, 153, 129, 0.55)",
            "rgba(242, 54, 69, 0.55)",
        )
        volume_fig = go.Figure(go.Bar(
            x=chart_hist.index,
            y=chart_hist["Volume"],
            name="Volume",
            marker_color=vol_colors,
        ))
        volume_fig.update_layout(
            height=125,
            margin=dict(l=8, r=12, t=6, b=8),
            template="plotly_dark",
            paper_bgcolor="#1e222d",
            plot_bgcolor="#131722",
            xaxis=dict(showgrid=True, gridcolor="rgba(42,46,57,0.55)", zerolinecolor="#2a2e39"),
            yaxis=dict(title="Volume", side="right", showgrid=True, gridcolor="rgba(42,46,57,0.55)"),
            showlegend=False,
        )
        st.plotly_chart(volume_fig, use_container_width=True)

    if show_rsi:
        delta = close.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_gain = gain.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100 - (100 / (1 + rs))
        rsi = rsi.where(avg_loss != 0, 100)
        rsi_fig = go.Figure(go.Scatter(
            x=chart_hist.index,
            y=rsi,
            name="RSI 14",
            line=dict(color="#a855f7", width=1.8),
        ))
        rsi_fig.add_hline(y=70, line_dash="dash", line_width=1, line_color="rgba(242, 54, 69, 0.7)", annotation_text="70", annotation_position="top left")
        rsi_fig.add_hline(y=30, line_dash="dash", line_width=1, line_color="rgba(8, 153, 129, 0.7)", annotation_text="30", annotation_position="bottom left")
        rsi_fig.update_layout(
            height=165,
            margin=dict(l=8, r=12, t=12, b=8),
            template="plotly_dark",
            paper_bgcolor="#1e222d",
            plot_bgcolor="#131722",
            xaxis=dict(showgrid=True, gridcolor="rgba(42,46,57,0.55)", zerolinecolor="#2a2e39"),
            yaxis=dict(range=[0, 100], title="RSI", side="right", showgrid=True, gridcolor="rgba(42,46,57,0.55)"),
            showlegend=False,
        )
        st.plotly_chart(rsi_fig, use_container_width=True)

    if show_macd:
        ema12 = close.ewm(span=12, adjust=False, min_periods=12).mean()
        ema26 = close.ewm(span=26, adjust=False, min_periods=26).mean()
        macd_line = ema12 - ema26
        signal_line = macd_line.ewm(span=9, adjust=False, min_periods=9).mean()
        macd_histogram = macd_line - signal_line
        hist_colors = np.where(macd_histogram >= 0, "rgba(8, 153, 129, 0.65)", "rgba(242, 54, 69, 0.65)")
        macd_fig = go.Figure()
        macd_fig.add_trace(go.Bar(x=chart_hist.index, y=macd_histogram, name="Histogram", marker_color=hist_colors))
        macd_fig.add_trace(go.Scatter(x=chart_hist.index, y=macd_line, name="MACD", line=dict(color="#2962ff", width=1.7)))
        macd_fig.add_trace(go.Scatter(x=chart_hist.index, y=signal_line, name="Signal", line=dict(color="#f59e0b", width=1.7)))
        macd_fig.add_hline(y=0, line_color="#434651", line_width=1)
        macd_fig.update_layout(
            height=185,
            margin=dict(l=8, r=12, t=12, b=8),
            template="plotly_dark",
            paper_bgcolor="#1e222d",
            plot_bgcolor="#131722",
            xaxis=dict(showgrid=True, gridcolor="rgba(42,46,57,0.55)", zerolinecolor="#2a2e39"),
            yaxis=dict(title="MACD", side="right", showgrid=True, gridcolor="rgba(42,46,57,0.55)"),
            legend=dict(orientation="h", x=0.01, y=0.98, bgcolor="rgba(30,34,45,0.75)", font=dict(size=11)),
        )
        st.plotly_chart(macd_fig, use_container_width=True)

with chart_right:
    st.markdown("#### Market overview")
    price_val = fmt_num(last_close, currency_symbol)
    change_val = f"({change_pct:+.2f}%)" if change_pct is not None else "(N/A)"
    st.metric("Latest price", f"{price_val} {change_val}")
    st.metric("Market cap", fmt_large(first_present(info, "marketCap"), currency_symbol))

st.divider()
overview_tab, price_tab, statements_tab, dcf_tab = st.tabs(["Overview", "Price & Ratios", "Financial Statements", "DCF Model"])

with overview_tab:
    st.subheader("Quarterly fundamentals at a glance")
    overview_df = build_value_investor_table(q_income, q_balance, q_cashflow)
    if overview_df.empty:
        st.info("Quarterly financial data is not available for this ticker.")
    else:
        st.dataframe(overview_df, use_container_width=True, height=440)

with price_tab:
    st.subheader("Valuation and market ratios")
    metrics = [
        ("P/E (TTM)", f"{float(info['trailingPE']):.2f}x" if info.get("trailingPE") is not None else "N/A"),
        ("Forward P/E", f"{float(info['forwardPE']):.2f}x" if info.get("forwardPE") is not None else "N/A"),
        ("Dividend yield", f"{float(info['dividendYield'])*100:.2f}%" if info.get("dividendYield") is not None else "N/A"),
    ]
    for offset in range(0, len(metrics), 3):
        cols = st.columns(3)
        for col, (label, value) in zip(cols, metrics[offset:offset + 3]):
            col.metric(label, value)

with statements_tab:
    st.divider()
    st.header("Financial statements")
    st.subheader("Financial performance chart")
    chart_metric_options = {
        "Revenue": (q_income, ["Total Revenue", "Operating Revenue", "Revenue"]),
        "Gross profit": (q_income, ["Gross Profit"]),
        "Operating income": (q_income, ["Operating Income", "Operating Income or Loss"]),
        "Net income": (q_income, ["Net Income", "Net Income Common Stockholders", "Net Income From Continuing Operation Net Minority Interest"]),
        "Operating cash flow": (q_cashflow, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities", "Total Cash From Operating Activities"]),
        "Capital expenditure": (q_cashflow, ["Capital Expenditure", "Capital Expenditures"]),
        "Total assets": (q_balance, ["Total Assets"]),
        "Total debt": (q_balance, ["Total Debt", "Long Term Debt And Capital Lease Obligation"]),
        "Cash & equivalents": (q_balance, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]),
    }
    chart_metric = st.selectbox("Select metric to visualize", list(chart_metric_options.keys()))
    chart_frame, chart_aliases = chart_metric_options[chart_metric]
    chart_values = quarterly_series(chart_frame, chart_aliases, periods=12)
    if chart_values.empty:
        st.info(f"No quarterly {chart_metric.lower()} data is available to chart.")
    else:
        chart_values = chart_values.sort_index()
        values_m = chart_values.values / 1_000_000
        qoq_pct = pd.Series(chart_values.values, index=chart_values.index).pct_change() * 100
        bar_colors = [
            "rgba(41, 98, 255, 0.82)" if v >= 0 else "rgba(242, 54, 69, 0.78)"
            for v in values_m
        ]
        statement_chart = go.Figure()
        statement_chart.add_trace(go.Bar(
            x=chart_values.index,
            y=values_m,
            name=chart_metric,
            width=0.88,
            marker=dict(
                color=bar_colors,
                line=dict(color="rgba(147, 197, 253, 0.35)", width=1),
            ),
            customdata=qoq_pct.values,
            hovertemplate=(
                "<b>%{x}</b><br>"
                f"{chart_metric}: %{{y:,.2f}}M<br>"
                "QoQ: %{customdata:+.1f}%<extra></extra>"
            ),
        ))
        statement_chart.add_hline(y=0, line_color="#363a45", line_width=1)
        statement_chart.update_layout(
            height=300,
            bargap=0.06,
            margin=dict(l=8, r=12, t=12, b=8),
            template="plotly_dark",
            paper_bgcolor="#1e222d",
            plot_bgcolor="#131722",
            xaxis=dict(
                title="Quarter",
                showgrid=False,
                tickfont=dict(size=11, color="#9ca3af"),
            ),
            yaxis=dict(
                title="Amount (millions)",
                side="right",
                showgrid=True,
                gridcolor="rgba(42,46,57,0.55)",
                zeroline=False,
                tickfont=dict(size=11, color="#9ca3af"),
            ),
            showlegend=False,
        )
        st.plotly_chart(statement_chart, use_container_width=True)
    st.caption("Chart values are shown in millions.")

    tab1, tab2, tab3, tab4 = st.tabs(["Quarterly income", "Quarterly balance sheet", "Quarterly cash flow", "Annual income"])
    with tab1:
        display_statement(q_income, "Quarterly income statement")
    with tab2:
        display_statement(q_balance, "Quarterly balance sheet")
    with tab3:
        display_statement(q_cashflow, "Quarterly cash flow statement")
    with tab4:
        display_statement(annual_income, "Annual income statement")

with dcf_tab:
    st.divider()
    st.header("Future DCF model")
    latest_revenue = statement_value(annual_income, ["Total Revenue", "Operating Revenue", "Revenue"])
    latest_operating_income = statement_value(annual_income, ["Operating Income", "Operating Income or Loss"])
    latest_capex = statement_value(q_cashflow, ["Capital Expenditure", "Capital Expenditures"])
    latest_cash = first_present(info, "totalCash")
    latest_debt = first_present(info, "totalDebt")
    latest_shares = first_present(info, "sharesOutstanding")
    latest_price = last_close

    if latest_revenue is None or latest_revenue <= 0:
        latest_revenue = 1_000_000_000.0

    base_margin = (latest_operating_income / latest_revenue) if latest_operating_income is not None and latest_revenue else 0.20
    base_margin = float(np.clip(base_margin, -0.50, 0.80))
    base_capex_pct = abs(latest_capex / latest_revenue) if latest_capex is not None and latest_revenue else 0.05
    base_capex_pct = float(np.clip(base_capex_pct, 0.0, 0.50))

    with st.expander("DCF assumptions — edit these before relying on the result", expanded=True):
        a1, a2, a3 = st.columns(3)
        with a1:
            start_revenue = st.number_input("Starting annual revenue", min_value=1.0, value=float(latest_revenue), step=1_000_000.0, format="%.0f")
            revenue_growth = st.number_input("Annual revenue growth (%)", min_value=-50.0, max_value=100.0, value=8.0, step=1.0) / 100
            operating_margin = st.number_input("Operating margin (%)", min_value=-50.0, max_value=80.0, value=float(round(base_margin * 100, 2)), step=1.0) / 100
        with a2:
            tax_rate = st.number_input("Tax rate (%)", min_value=0.0, max_value=60.0, value=21.0, step=1.0) / 100
            da_pct = st.number_input("D&A as % of revenue", min_value=0.0, max_value=50.0, value=4.0, step=0.5) / 100
            capex_pct = st.number_input("Capital expenditure as % of revenue", min_value=0.0, max_value=50.0, value=float(round(base_capex_pct * 100, 2)), step=0.5) / 100
        with a3:
            nwc_pct = st.number_input("Change in NWC as % of incremental revenue", min_value=-50.0, max_value=50.0, value=1.0, step=0.5) / 100
            wacc = st.number_input("WACC / discount rate (%)", min_value=0.1, max_value=40.0, value=9.0, step=0.5) / 100
            terminal_growth = st.number_input("Terminal growth rate (%)", min_value=-5.0, max_value=10.0, value=2.5, step=0.25) / 100
        b1, b2, b3 = st.columns(3)
        with b1:
            shares = st.number_input("Diluted shares outstanding", min_value=0.0, value=float(latest_shares or 1_000_000_000), step=1_000_000.0, format="%.0f")
        with b2:
            net_debt_default = float(latest_debt or 0) - float(latest_cash or 0)
            net_debt = st.number_input("Net debt (debt minus cash)", value=net_debt_default, step=100_000_000.0, format="%.0f")
        with b3:
            current_share_price = st.number_input("Current share price", min_value=0.0, value=float(latest_price or 0), step=1.0, format="%.2f")

    if wacc <= terminal_growth:
        st.error("WACC must be greater than the terminal growth rate.")
    else:
        forecast_rows = []
        previous_revenue = float(start_revenue)
        pv_fcfs = 0.0
        for year in range(1, 6):
            revenue = previous_revenue * (1 + revenue_growth)
            ebit = revenue * operating_margin
            taxes = max(ebit, 0) * tax_rate
            da = revenue * da_pct
            capex = revenue * capex_pct
            change_nwc = (revenue - previous_revenue) * nwc_pct
            fcf = ebit - taxes + da - capex - change_nwc
            discount_factor = 1 / ((1 + wacc) ** year)
            pv_fcf = fcf * discount_factor
            pv_fcfs += pv_fcf
            forecast_rows.append({
                "Forecast year": f"Year {year}",
                "Revenue": revenue,
                "Operating income (EBIT)": ebit,
                "Taxes on EBIT": taxes,
                "D&A": da,
                "Capital expenditure": capex,
                "Change in NWC": change_nwc,
                "Free cash flow": fcf,
                "Discount factor": discount_factor,
                "Present value of FCF": pv_fcf,
            })
            previous_revenue = revenue

        terminal_fcf = forecast_rows[-1]["Free cash flow"] * (1 + terminal_growth)
        terminal_value = terminal_fcf / (wacc - terminal_growth)
        pv_terminal_value = terminal_value / ((1 + wacc) ** 5)
        enterprise_value = pv_fcfs + pv_terminal_value
        equity_value = enterprise_value - net_debt
        value_per_share = equity_value / shares if shares > 0 else None
        upside = ((value_per_share / current_share_price) - 1) * 100 if value_per_share is not None and current_share_price > 0 else None

        dcf_df = pd.DataFrame(forecast_rows).set_index("Forecast year")
        formatted_dcf = dcf_df.copy()
        for col in formatted_dcf.columns:
            if col == "Discount factor":
                formatted_dcf[col] = formatted_dcf[col].map(lambda x: f"{x:.3f}")
            else:
                formatted_dcf[col] = formatted_dcf[col].map(lambda value: format_statement_value(value, col))
        st.subheader("5-year forecast")
        st.dataframe(formatted_dcf, use_container_width=True)

        st.subheader("DCF valuation summary")
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("PV of forecast cash flows", f"{currency_symbol}{pv_fcfs:,.0f}")
        s2.metric("PV of terminal value", f"{currency_symbol}{pv_terminal_value:,.0f}")
        s3.metric("Enterprise value", f"{currency_symbol}{enterprise_value:,.0f}")
        s4.metric("Equity value", f"{currency_symbol}{equity_value:,.0f}")
        v1, v2, v3 = st.columns(3)
        v1.metric("Estimated value per share", f"{currency_symbol}{value_per_share:,.2f}" if value_per_share is not None else "N/A")
        v2.metric("Current share price", f"{currency_symbol}{current_share_price:,.2f}")
        v3.metric("Implied upside / downside", f"{upside:+.1f}%" if upside is not None else "N/A")
