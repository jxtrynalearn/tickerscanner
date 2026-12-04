# Market Desk (`ticker_scanner_free`)

A local equity research and valuation prototype built with Streamlit, Plotly, `yfinance`, and `pandas`. It provides interactive candlestick charts with toggleable technical indicators, quarterly fundamental snapshots, valuation ratios, financial statements, and a 5-year Discounted Cash Flow (DCF) model.

## Features

- **Interactive Price Chart & Indicators:** Candlestick chart with timeframe selection (`1 month` to `Max`), manual cache refresh, and toggleable overlays/panes including **Volume**, **SMA 20**, **SMA 50**, **SMA 200**, **EMA 20**, **Bollinger Bands**, **RSI (14)**, and **MACD**.
- **Market Overview:** Latest price with daily percentage change, market capitalization, and company sector/industry/exchange metadata.
- **Overview Tab:** Quarterly fundamentals summary table with recent periods plus Quarter-over-Quarter (QoQ) and Year-over-Year (YoY) changes (including approximate Free Cash Flow).
- **Price & Ratios Tab:** Valuation and market metrics including Trailing P/E, Forward P/E, P/B, P/S, Trailing EPS, ROE, Profit Margin, Dividend Yield, 52-week high/low, and Beta.
- **Financial Statements Tab:** Quarterly income statement, quarterly balance sheet, quarterly cash flow statement, and annual income statement.
- **DCF Model Tab:** Editable 5-year Free Cash Flow projection and valuation calculator covering starting revenue, revenue growth, operating margin, tax rate, D&A %, CapEx %, net working capital change %, WACC, terminal growth rate, diluted shares, and net debt.

## Requirements

- **OS:** Windows 10 / 11
- **Python:** Python 3.12 recommended (for prebuilt binary wheel compatibility)
- **Network:** Internet connection for fetching market data via `yfinance`
- **API Keys:** None required for basic market data and DCF calculations

## Setup & Run on Windows (Python 3.12)

Using **Python 3.12**, `--only-binary=:all:`, and `python -m streamlit run app.py` helps avoid Python 3.14 source-build fallbacks (such as `meson.exe`) and avoids invoking `streamlit.exe` wrappers directly under Windows Smart App Control.

### 1. Install Python 3.12 (if not already installed)

```bat
py install 3.12
py -3.12 --version
```

### 2. Initial Setup & First Run

Run these commands in Command Prompt (`cmd`) to create the virtual environment, install dependencies, and start the app:

```bat
cd C:\Projects\tickerscan
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install --only-binary=:all: -r ticker_scanner_free\requirements.txt
cd C:\Projects\tickerscan\ticker_scanner_free
python -m streamlit run app.py
```

### 3. Subsequent Runs

To launch the app again later:

1. Temporarily turn off **Windows Smart App Control** if required by your system environment.
2. Open Command Prompt (`cmd`) and run:

```bat
cd C:\Projects\tickerscan\ticker_scanner_free
call ..\.venv\Scripts\activate.bat
python -m streamlit run app.py
```