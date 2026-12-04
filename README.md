# Ticker Scanner — free personal prototype

A local Streamlit app for US stocks. It displays historical price charts, available valuation ratios, company metadata, and financial statements.

## Requirements
- Windows 10/11
- Python 3.11 or 3.12 recommended
- Internet connection for public data sources
- No paid API key required

## Install on Windows

Open PowerShell in this folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

If PowerShell blocks activation, use Command Prompt instead:

```bat
.venv\Scripts\activate.bat
pip install -r requirements.txt
streamlit run app.py
```

Streamlit will open a local browser page, usually at `http://localhost:8501`.

## Use
- Enter a US ticker in the left sidebar, e.g. AAPL, MSFT, NVDA, KO.
- Select chart history.
- Use Refresh data to clear the cache and request data again.
- Financial statement tabs show whatever yfinance currently returns.

## Add local AI with Ollama (optional, still no paid API)
1. Install Ollama from https://ollama.com/download
2. In PowerShell, download a small model, e.g.:

   ```powershell
   ollama pull qwen2.5:3b
   ```

   With 16 GB RAM, a 3B or 7B quantized model is a sensible starting point; 7B may be slower depending on CPU/GPU. Keep some RAM free for Streamlit and your browser.
3. Keep Ollama running. Check it with:

   ```powershell
   ollama list
   ```
4. The Python package `ollama` is included in requirements. To test local generation:

   ```powershell
   python -c "import ollama; print(ollama.chat(model='qwen2.5:3b', messages=[{'role':'user','content':'Explain P/E ratio in two sentences.'}])['message']['content'])"
   ```

Ollama inference runs locally, so there is no per-token API fee. Model downloads use disk space and internet bandwidth. Model performance and output quality vary.

## Free data limitations
- `yfinance` is an unofficial interface and not an official Yahoo Finance API.
- Some ratios or statement rows may be missing or provider definitions can change.
- This is not a real-time market terminal. Verify important numbers using SEC filings or company investor-relations reports.
- Free availability does not automatically grant rights to redistribute data; this project is intended for personal use.

## Next features
1. AI earnings summary from text you provide or permitted public filings.
2. DCF calculator with manual assumptions first.
3. Local AI to propose assumptions; Python formulas calculate the valuation.
4. DCA backtest using historical prices and documented dividend/fee assumptions.
