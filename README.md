# Universal NSE / BSE Stock Screener & Analyzer (Streamlit Cloud)

A free, cloud-hosted Indian stock screener and analyzer with:
- **Live NSE / BSE ticker autocomplete search** (Yahoo Finance search API)
- **Interactive TradingView-style D / W / M candlestick chart** (full history, SMA 6/20/50, zoom/pan, right-axis drag-to-scale, crosshair pills, drawing & measure tools)
- **Compact top-right Earnings overlay (`Q` / `Y` toggle)** + full **Income statement** chart (`Revenue`, `Net income`, `Net margin %`)
- **Plain-English Verdict & Key Risks** (rule-based out of the box, or AI-powered if you add a free `GEMINI_API_KEY`)
- **Ownership / Big Money Snapshot & Latest News links**

## Deploy Free on Streamlit Community Cloud (3 Minutes)
1. Upload these files (`app.py`, `requirements.txt`, `.streamlit/config.toml`, `README.md`) to a new GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub, and click **New app**.
3. Pick your repo, set **Main file path** to `app.py`, and click **Deploy**.

### Optional: Enable AI Plain-English Research Verdict
In Streamlit Cloud → **App settings → Secrets**, add:
```toml
GEMINI_API_KEY = "your-free-gemini-api-key"
```
Without a key, the app still works completely using verified numbers and a clean plain-English rule-based summary.
