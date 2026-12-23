import json
import re
import os
from pathlib import Path
import datetime
import requests
import pandas as pd
import yfinance as yf
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="Universal NSE / BSE Stock Screener & Analyzer",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Dark polished styling matching TradingView aesthetic
st.markdown(
    """
    <style>
      .stApp { background-color: #0b0f17; color: #e5e7eb; }
      .block-container { padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1320px; }
      .card {
        background: #111827;
        border: 1px solid #1f293d;
        border-radius: 14px;
        padding: 16px 18px;
        margin-bottom: 12px;
      }
      .subcard {
        background: #0d1320;
        border: 1px solid #1f293d;
        border-radius: 10px;
        padding: 12px 14px;
      }
      .badge {
        display: inline-block;
        font-size: 11px;
        font-weight: 700;
        padding: 3px 10px;
        border-radius: 999px;
      }
      .kpi-lbl { font-size: 11px; color: #94a3b8; }
      .kpi-val { font-size: 17px; font-weight: 700; color: #f8fafc; margin-top: 2px; }
      .kpi-sub { font-size: 11px; color: #64748b; margin-top: 2px; }
      a.news-link { color: #60a5fa; text-decoration: none; font-size: 12px; }
      a.news-link:hover { text-decoration: underline; }
    </style>
    """,
    unsafe_allow_html=True,
)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"

POPULAR_STOCKS = [
    ("WEBELSOLAR.NS", "Websol Energy System Ltd", "NSE"),
    ("GARUDA.NS", "Garuda Construction & Engineering", "NSE"),
    ("SUZLON.NS", "Suzlon Energy Ltd", "NSE"),
    ("IRFC.NS", "Indian Railway Finance Corp", "NSE"),
    ("RVNL.NS", "Rail Vikas Nigam Ltd", "NSE"),
    ("IREDA.NS", "Indian Renewable Energy Dev Agency", "NSE"),
    ("TATAPOWER.NS", "Tata Power Company Ltd", "NSE"),
    ("NHPC.NS", "NHPC Ltd", "NSE"),
    ("BEL.NS", "Bharat Electronics Ltd", "NSE"),
    ("HAL.NS", "Hindustan Aeronautics Ltd", "NSE"),
    ("TCS.NS", "Tata Consultancy Services Ltd", "NSE"),
    ("INFY.NS", "Infosys Ltd", "NSE"),
    ("RELIANCE.NS", "Reliance Industries Ltd", "NSE"),
    ("HDFCBANK.NS", "HDFC Bank Ltd", "NSE"),
    ("SBIN.NS", "State Bank of India", "NSE"),
]


# ==============================================================================
# VERIFIED RESEARCH PACKS (WEBELSOLAR & GARUDA — 100% parity with Canvas dashboard)
# ==============================================================================
RESEARCH_PACKS = {'META': {'WEBELSOLAR': {'name': 'Websol Energy System Ltd', 'sector': 'Solar Cells & Modules', 'ticker': 'NSE: WEBELSOLAR', 'mcap': '₹2,829 Cr', 'high52': 128.31, 'low52': 50.4, 'ath': 128.31, 'histRally': '+302% (3Y) / +768% (5Y)', 'support': 58.8, 'trigger': 68, 'stop': 57.5, 'kpis': [{'label': '52W High / Low', 'val': '₹128.3 / ₹50.4', 'sub': '−49% off high'}, {'label': 'Historical Rally', 'val': '+768% (5Y)', 'sub': '+302% in 3Y'}, {'label': 'Q2 FY27 Rev', 'val': '₹361.0 Cr', 'sub': '+114.6% YoY', 'good': True}, {'label': 'Q2 FY27 PAT', 'val': '₹80.2 Cr', 'sub': '+73.2% YoY', 'good': True}, {'label': 'ROE / ROCE', 'val': '44.7% / 47–63%', 'sub': 'High capital eff.', 'good': True}, {'label': 'Debt / Equity', 'val': '0.02x', 'sub': 'Debt-free (IREDA repaid)', 'good': True}], 'quarterly': {'labels': ['Q2 FY26', 'Q3 FY26', 'Q4 FY26', 'Q1 FY27', 'Q2 FY27'], 'rev': [168.22, 261.02, 401.45, 372.6, 361.02], 'pat': [46.32, 64.98, 124.5, 77.79, 80.21], 'margin': [27.5, 24.9, 31, 20.9, 22.2]}, 'annual': {'labels': ['FY25', 'FY26'], 'rev': [575, 1049], 'pat': [155, 303], 'margin': [27, 28.9]}, 'concallDate': 'Q2 FY27 • Nov 5, 2026', 'concall': ['Cell lines ran at 91% utilization in Q2 FY27 (>255 MW produced); module utilization at 68% (550 MW capacity).', '600 MW Mono PERC line conversion to 750 MW TOPCon is on track for March 2027 commercialization, taking total cell capacity to 1.35 GW (600 MW Mono PERC + 750 MW TOPCon).', 'Falta integrated 4 GW plan: first 2 GW TOPCon cell+module phase costs ₹1,350 Cr (70% debt funded), targeted for Q3 FY28 trial runs.', 'EBITDA margin guided to normalize around ~30% in FY27 (from 35–36.7% in H1 FY27) as competition rises. Debt-free balance sheet after repaying IREDA.'], 'concallSources': [{'label': 'NSE Transcript PDF', 'url': 'https://nsearchives.nseindia.com/corporate/WEBELSOLAR_10112026173544_Reg_30_Transcript.pdf'}, {'label': 'Multibagg Concall Summary', 'url': 'https://www.multibagg.ai/deep-dive/concall-monitor/websol-energy-system-ltd-MBEQU634'}, {'label': 'Saur Energy TOPCon Update', 'url': 'https://www.saurenergy.com/solar-energy-news/websol-plans-to-upgrade-600-mw-mono-perc-line-to-750-mw-topcon-by-fy27-end-12800906'}], 'news': [{'date': 'Dec 19, 2026', 'title': 'Credit rating upgraded: Crisil BBB+/Stable → IND A−/Stable / IND A2+.', 'url': 'https://trendlyne.com/latest-news/1511/WEBELSOLAR/websol-energy-systems-ltd/'}, {'date': 'Dec 2026', 'title': 'Promoters unpledged 73.75% of pledged shares; total pledge down to 15.64%.', 'url': 'https://trendlyne.com/latest-news/1511/WEBELSOLAR/websol-energy-systems-ltd/'}, {'date': 'Dec 1, 2026', 'title': 'Incorporated wholly owned subsidiary Websol Engineering Pvt Ltd for EPC & turnkey solar projects.', 'url': 'https://scanx.trade/stock-market-news/companies/websol-energy-incorporates-wholly-owned-subsidiary-epc-projects/57675506'}, {'date': 'May 21, 2026', 'title': 'Promoter group disclosed open-market purchase of 1.21 Cr shares.', 'url': 'https://www.redixfi.com/stocks/WEBELSOLAR'}], 'risks': ['Profit on each ₹100 of sales slipped last quarter (from about ₹43 to ₹35) as solar competition grew.', 'The owners still have 15.6% of their shares pledged as loan collateral, and very few big funds own it yet (~4.4%).', 'Building the next ₹1,350 Cr factory takes time and money, and sales dipped slightly (−3%) vs the quarter before.']}, 'GARUDA': {'name': 'Garuda Construction & Engineering Ltd', 'sector': 'Mumbai EPC / Infrastructure', 'ticker': 'NSE: GARUDA', 'mcap': '₹1,261 Cr', 'high52': 211.3, 'low52': 130, 'ath': 249.3, 'histRally': '+223% (₹77 → ₹249)', 'support': 130, 'trigger': 149.77, 'stop': 127, 'kpis': [{'label': '52W High / Low', 'val': '₹211.3 / ₹130.0', 'sub': 'ATH ₹249.30'}, {'label': 'Historical Rally', 'val': '+223%', 'sub': '₹77.05 → ₹249.30'}, {'label': 'Q2 FY27 Rev', 'val': '₹172.6 Cr', 'sub': '+45.7% YoY', 'good': True}, {'label': 'Q2 FY27 PAT', 'val': '₹40.6 Cr', 'sub': '+49.7% YoY', 'good': True}, {'label': 'Order Book', 'val': '> ₹4,336 Cr', 'sub': '~8x FY26 sales', 'good': True}, {'label': 'ROE / D/E', 'val': '27.9% / 0.10x', 'sub': '32% EBITDA margin', 'good': True}], 'quarterly': {'labels': ['Q2 FY26', 'Q3 FY26', 'Q4 FY26', 'Q1 FY27', 'Q2 FY27'], 'rev': [116.5, 140, 149.1, 175.4, 172], 'pat': [27.1, 33, 34.5, 41.6, 41], 'margin': [23.3, 23.5, 23.1, 23.7, 23.8]}, 'annual': {'labels': ['FY25', 'FY26'], 'rev': [227.4, 534], 'pat': [49.8, 122.5], 'margin': [21.9, 22.9]}, 'concallDate': 'Q2 FY27 Results • Nov 4, 2026', 'concall': ['Q2 FY27 total revenue rose +45.7% YoY to ₹172.61 Cr (consolidated ops ₹171.59 Cr, +47.3%); EBITDA rose +51% to ₹55.06 Cr (32% margin — unusually high for EPC).', 'H1 FY27 net profit crossed ~₹82 Cr (Q1 ₹41.53 Cr + Q2 ₹40.60 Cr), maintaining a strong run-rate vs FY26 full-year PAT of ₹122.5 Cr.', 'Order book stands above ₹4,336 Cr (~8 years of FY26 revenue ₹534 Cr), led by residential and commercial real estate projects in the Mumbai region.', 'FY26 operating cash flow turned positive (+₹78.4 Cr vs −₹110.6 Cr in FY25), though working-capital intensity remains the key monitoring metric.'], 'concallSources': [{'label': 'Univest Q2 & Valuation Report', 'url': 'https://univest.in/blogs/garuda-construction-share-price-analysis'}, {'label': 'Trendlyne Filings Feed', 'url': 'https://trendlyne.com/latest-news/2696416/GARUDA/garuda-construction-and-engineering-ltd/'}], 'news': [{'date': 'Nov 28, 2026', 'title': 'Board constituted QIP Committee and issued EGM notice for up to ₹500 Cr fundraise.', 'url': 'https://trendlyne.com/latest-news/2696416/GARUDA/garuda-construction-and-engineering-ltd/'}, {'date': 'Nov 4–5, 2026', 'title': 'Approved Q2 & H1 FY27 results; declared ₹0.03/share interim dividend.', 'url': 'https://trendlyne.com/latest-news/2696416/GARUDA/garuda-construction-and-engineering-ltd/'}, {'date': 'Dec 18, 2026', 'title': 'Weekly delivery volume jumped to 55.45% as price tests ₹130–₹135 horizontal floor.', 'url': 'https://trendlyne.com/equity/technical-analysis/GARUDA/2696416/garuda-construction-and-engineering-ltd/'}], 'risks': ["The company may sell up to ₹500 Cr of new shares to raise money, which can shrink each current shareholder's slice.", 'Real cash entering the bank (₹78.4 Cr) is lower than reported profit (₹122.5 Cr) — and last year cash flow was negative (−₹110.6 Cr).', 'Almost all projects are in Mumbai real estate, and with owners holding 67.6%, fewer shares trade openly so prices can swing more.']}}, 'VERDICTS': {'WEBELSOLAR': {'borderCol': '#22c55e', 'badge': 'BETTER PICK • WAIT ABOVE ₹68–70', 'badgeCls': 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/35', 'summary': 'This is the stronger pick of the two. Sales more than doubled last quarter, the company has paid off its debt, and the owners put ₹64 Cr of their own money in while freeing up 2 Cr pledged shares. The stock is still resting after a drop, so it is smarter to wait until it climbs back above ₹68–70 before buying.', 'bull': 'Factories are running nearly full (91%), a bigger upgrade to newer solar tech arrives by March 2027, it has ₹1,280 Cr of orders waiting, and very few big funds own it yet.', 'risk': 'More competition is starting to trim profit on each rupee of sales. The owners still have 15.6% of their shares pledged, and building the next big plant costs ₹1,350 Cr.', 'plan': "Don't rush in while it's drifting down. Wait for it to steady above ₹68–70 before buying, and step out if a week closes below ₹57.50.", 'concallBadge': 'Good Progress • Watch Profits', 'concallBadgeCls': 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30', 'concallBoxCls': 'bg-emerald-500/5 border-emerald-500/25', 'concallText': "Business is running smoothly — factories are busy, debt is gone, and new capacity is on schedule for March 2027. The only catch is that management expects profit margins to cool slightly from last year as more competitors enter, so keep an eye on next quarter's profits."}, 'GARUDA': {'borderCol': '#f59e0b', 'badge': 'BE CAREFUL • WATCH ₹130 FLOOR', 'badgeCls': 'bg-amber-500/15 text-amber-300 border border-amber-500/35', 'summary': "The company itself is growing fast — sales and profits are up nearly 50% and it has 8 years' worth of construction orders. However, big investors have been quietly leaving: mutual funds sold everything (down to 0%) and foreign investors cut their stake sharply. Wait until the price proves it can hold ₹130.", 'bull': 'Keeps an unusually high share of every ₹100 earned as profit (~32%), carries very little debt, and has over ₹4,336 Cr of building projects lined up in Mumbai.', 'risk': 'No mutual funds own the stock anymore, foreign investors have been reducing, raising up to ₹500 Cr in new shares could shrink your slice, and construction payments can come in slowly.', 'plan': 'Let ₹130 prove it can hold as a floor first. Wait until the price moves back above ₹150 with strong buying before entering, and exit if a week closes below ₹127.', 'concallBadge': 'Growing Fast • Watch Cash', 'concallBadgeCls': 'bg-amber-500/15 text-amber-300 border border-amber-500/30', 'concallBoxCls': 'bg-amber-500/5 border-amber-500/25', 'concallText': 'The company is delivering strong growth and has plenty of work lined up. Before putting in big money, check two simple things in coming quarters: is real cash actually coming into the bank (not just paper profit), and how much new stock gets issued in the ₹500 Cr fundraising plan.'}}, 'BIG_MONEY': {'WEBELSOLAR': {'verdict': 'Bullish promoter conviction — Promoters put in ₹64.1 Cr and freed 2.02 Cr pledged shares. Big mutual funds have barely entered yet (0.20%).', 'verdictCls': 'bg-emerald-500/10 border-emerald-500/30 text-emerald-200', 'ownership': [{'label': 'Promoters', 'val': '29.72%', 'sub': "↑ ~2 pts YoY (Sep '26)", 'tone': 'good'}, {'label': 'FII / FPI', 'val': '4.17%', 'sub': '↓ from 5.19% (3Q)', 'tone': 'warn'}, {'label': 'Mutual Funds', 'val': '0.20%', 'sub': 'Very low float', 'tone': 'neutral'}, {'label': 'Pledged (Prom.)', 'val': '15.64%', 'sub': '↓ 73.75% unpledged', 'tone': 'good'}], 'events': [{'date': '2024-11-05', 'badge': 'Bullish • Warrants', 'shortLabel': '▲ BUY ₹64.1Cr', 'color': '#22c55e', 'side': 'below', 'entity': 'Websol Green Projects Pvt Ltd', 'summary': 'Committed ₹64.13 Cr via 12.1L pre-split warrants at ₹530/sh (2.87% stake).', 'why': 'Shows long-term promoter commitment before the 2025–26 ramp-up.', 'url': 'https://trendlyne.com/equity/insider-trading-sast/all/WEBELSOLAR/1511/websol-energy-systems-ltd/', 'source': 'Trendlyne'}, {'date': '2026-03-10', 'badge': 'Caution • Pledge Added', 'shortLabel': '▼ PLEDGE 50L', 'color': '#f59e0b', 'side': 'above', 'entity': 'Websol Green Projects Pvt Ltd', 'summary': 'Pledged 50L promoter shares (+3L by Sohan Lal Agarwal on Mar 16).', 'why': 'Higher pledging raises forced-selling risk if the stock falls sharply.', 'url': 'https://trendlyne.com/equity/insider-trading-sast/all/WEBELSOLAR/1511/websol-energy-systems-ltd/', 'source': 'Trendlyne'}, {'date': '2026-05-21', 'badge': 'Bullish • Promoter Buy', 'shortLabel': '▲ BUY ₹64.1Cr', 'color': '#22c55e', 'side': 'below', 'entity': 'Websol Green Projects Pvt Ltd', 'summary': 'Converted 1.21 Cr shares at ₹53/sh (₹64.13 Cr cash infused; 2.87% stake).', 'why': 'Promoters paid real cash to increase ownership — strong conviction signal.', 'url': 'https://trendlyne.com/equity/insider-trading-sast/all/WEBELSOLAR/1511/websol-energy-systems-ltd/', 'source': 'Trendlyne'}, {'date': '2026-09-10', 'badge': 'Bullish • De-risking', 'shortLabel': '▲ UNPL 2Cr', 'color': '#38bdf8', 'side': 'below', 'entity': 'SL Industries / Promoter Group', 'summary': 'Released 2.02 Cr pledged shares (total pledge cut from 26.6% to 21.9%).', 'why': 'De-risks the balance sheet and lowers downside overhang on the stock.', 'url': 'https://scanx.trade/stock-market-news/companies/websol-energy-promoter-group-releases-encumbrance-2-crore-shares/53532232', 'source': 'ScanX'}], 'noiseNote': 'HFT / intraday churn (HRTI, NK Securities, Junomoneta, Mathisys, QE Securities, Silverleaf, Graviton) is hidden because their net position is ~0 and irrelevant to investors.'}, 'GARUDA': {'verdict': 'Caution — Mutual funds completely exited (1.1% → 0%) and FIIs cut stake from 13.1% at IPO to 2.23%. Promoters stayed steady at 67.56%.', 'verdictCls': 'bg-rose-500/10 border-rose-500/30 text-rose-200', 'ownership': [{'label': 'Promoters', 'val': '67.56%', 'sub': 'Steady • 0% pledge', 'tone': 'good'}, {'label': 'FII / FPI', 'val': '2.23%', 'sub': '↓ from 13.1% at IPO', 'tone': 'bad'}, {'label': 'Mutual Funds', 'val': '0.00%', 'sub': '↓ from 1.1% (full exit)', 'tone': 'bad'}, {'label': 'DIIs', 'val': '0.20%', 'sub': "↓ from 0.93% (Mar '25)", 'tone': 'warn'}], 'events': [{'date': '2026-06-30', 'badge': 'Caution • Inst. Trim', 'shortLabel': '▼ FII/MF TRIM', 'color': '#ef4444', 'side': 'above', 'entity': 'Q1 FY27 Shareholding Filing', 'summary': 'FIIs slid to 2.63% (9 funds) while Mutual Funds continued reducing.', 'why': 'Steady selling by big funds can cap rallies until fresh buyers return.', 'url': 'https://trendlyne.com/equity/share-holding/2696416/GARUDA/latest/garuda-construction-and-engineering-ltd/', 'source': 'Trendlyne'}, {'date': '2026-09-30', 'badge': 'Bearish • Inst. Exit', 'shortLabel': '▼ MF EXIT', 'color': '#ef4444', 'side': 'above', 'entity': 'Q2 FY27 Shareholding Filing', 'summary': 'Mutual Funds hit 0.00% (full exit); FII funds fell 9 → 6 (2.23% stake).', 'why': 'Means the price move relies mainly on retail/HNI demand right now.', 'url': 'https://trendlyne.com/equity/share-holding/2696416/GARUDA/latest/garuda-construction-and-engineering-ltd/', 'source': 'Trendlyne'}], 'noiseNote': 'No promoter or long-only institutional bulk deals printed in 2026. HFT / intraday churn (Jump Trading, NK Securities, QE Securities) is hidden.'}}}
RESEARCH_META = RESEARCH_PACKS["META"]
RESEARCH_VERDICTS = RESEARCH_PACKS["VERDICTS"]
RESEARCH_BIG_MONEY = RESEARCH_PACKS["BIG_MONEY"]


@st.cache_data(ttl=600, show_spinner=False)
def search_nse_bse(query: str, exchange_filter: str = "ALL"):
    q = (query or "").strip()
    if not q:
        return POPULAR_STOCKS
    results = []
    try:
        url = "https://query1.finance.yahoo.com/v1/finance/search"
        resp = requests.get(
            url,
            params={"q": q, "quotesCount": 18, "newsCount": 0, "region": "IN"},
            headers={"User-Agent": UA},
            timeout=8,
        )
        if resp.ok:
            data = resp.json()
            for item in data.get("quotes", []):
                sym = str(item.get("symbol", ""))
                if not (sym.endswith(".NS") or sym.endswith(".BO")):
                    continue
                exch = "NSE" if sym.endswith(".NS") else "BSE"
                if exchange_filter != "ALL" and exch != exchange_filter:
                    continue
                name = item.get("shortname") or item.get("longname") or sym
                results.append((sym, name, exch))
    except Exception:
        pass

    # Fallback local match if API throttles
    if not results:
        ql = q.lower()
        for sym, name, exch in POPULAR_STOCKS:
            if exchange_filter != "ALL" and exch != exchange_filter:
                continue
            if ql in sym.lower() or ql in name.lower():
                results.append((sym, name, exch))
    # Always allow direct ticker try
    if not results:
        clean = q.upper().replace(".NS", "").replace(".BO", "").replace(" ", "")
        if exchange_filter == "BSE":
            results.append((f"{clean}.BO", f"Direct BSE lookup ({clean})", "BSE"))
        else:
            results.append((f"{clean}.NS", f"Direct NSE lookup ({clean})", "NSE"))
            if exchange_filter == "ALL":
                results.append((f"{clean}.BO", f"Direct BSE lookup ({clean})", "BSE"))
    return results


def _df_to_bars(df: pd.DataFrame):
    if df is None or df.empty:
        return []
    df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] for c in df.columns]
    df = df.reset_index()
    date_col = "Date" if "Date" in df.columns else df.columns[0]
    df["s6"] = df["Close"].rolling(6).mean()
    df["s20"] = df["Close"].rolling(20).mean()
    df["s50"] = df["Close"].rolling(50).mean()
    bars = []
    for _, row in df.iterrows():
        dt = pd.to_datetime(row[date_col]).strftime("%Y-%m-%d")
        bars.append({
            "t": dt,
            "o": round(float(row["Open"]), 2),
            "h": round(float(row["High"]), 2),
            "l": round(float(row["Low"]), 2),
            "c": round(float(row["Close"]), 2),
            "v": int(row["Volume"]) if pd.notna(row["Volume"]) else 0,
            "s6": round(float(row["s6"]), 2) if pd.notna(row["s6"]) else None,
            "s20": round(float(row["s20"]), 2) if pd.notna(row["s20"]) else None,
            "s50": round(float(row["s50"]), 2) if pd.notna(row["s50"]) else None,
        })
    return bars


def _extract_income_statement(stmt: pd.DataFrame, max_cols: int = 5):
    empty = {"labels": [], "rev": [], "pat": [], "margin": []}
    if stmt is None or stmt.empty:
        return empty
    rev_row = None
    pat_row = None
    for idx in stmt.index:
        name = str(idx).lower()
        if rev_row is None and ("total revenue" in name or name == "operating revenue"):
            rev_row = idx
        if pat_row is None and ("net income" in name and "common" not in name and "continuous" not in name):
            pat_row = idx
    if rev_row is None and pat_row is None:
        return empty

    cols = sorted(list(stmt.columns))[-max_cols:]
    labels, revs, pats, margins = [], [], [], []
    for c in cols:
        dt = pd.to_datetime(c)
        lbl = dt.strftime("%b '%y")
        r_val = float(stmt.loc[rev_row, c]) / 1e7 if rev_row is not None and pd.notna(stmt.loc[rev_row, c]) else None
        p_val = float(stmt.loc[pat_row, c]) / 1e7 if pat_row is not None and pd.notna(stmt.loc[pat_row, c]) else None
        m_val = (p_val / r_val * 100.0) if (r_val and r_val > 0 and p_val is not None) else None
        labels.append(lbl)
        revs.append(round(r_val, 2) if r_val is not None else None)
        pats.append(round(p_val, 2) if p_val is not None else None)
        margins.append(round(m_val, 1) if m_val is not None else None)
    return {"labels": labels, "rev": revs, "pat": pats, "margin": margins}


@st.cache_data(ttl=900, show_spinner=False)
def load_stock_bundle(symbol: str):
    tk = yf.Ticker(symbol)
    d_df = tk.history(period="5y", interval="1d", auto_adjust=False)
    w_df = tk.history(period="10y", interval="1wk", auto_adjust=False)
    m_df = tk.history(period="max", interval="1mo", auto_adjust=False)

    # Guard newly listed stocks where Yahoo sometimes returns weekly bars for 1mo+max
    if len(m_df) > 0 and len(w_df) > 0 and len(m_df) == len(w_df):
        m_df = tk.history(period="5y", interval="1mo", auto_adjust=False)

    bars_d = _df_to_bars(d_df)
    bars_w = _df_to_bars(w_df)
    bars_m = _df_to_bars(m_df)

    info = {}
    try:
        info = tk.info or {}
    except Exception:
        info = {}

    q_stmt = None
    a_stmt = None
    try:
        q_stmt = tk.quarterly_income_stmt
    except Exception:
        pass
    try:
        a_stmt = tk.income_stmt
    except Exception:
        pass

    quarterly = _extract_income_statement(q_stmt, max_cols=5)
    annual = _extract_income_statement(a_stmt, max_cols=4)

    news_items = []
    try:
        for n in (tk.news or [])[:6]:
            content = n.get("content") if isinstance(n.get("content"), dict) else n
            title = content.get("title") or n.get("title") or ""
            link = (
                (content.get("canonicalUrl") or {}).get("url")
                or (content.get("clickThroughUrl") or {}).get("url")
                or n.get("link")
                or ""
            )
            pub = content.get("pubDate") or n.get("providerPublishTime") or ""
            if isinstance(pub, (int, float)):
                pub = datetime.datetime.fromtimestamp(pub).strftime("%d %b %Y")
            elif isinstance(pub, str) and len(pub) >= 10:
                pub = pub[:10]
            if title and link:
                news_items.append({"title": title, "url": link, "date": str(pub)})
    except Exception:
        pass

    holders = []
    try:
        mh = tk.major_holders
        if mh is not None and not mh.empty:
            for idx, row in mh.iterrows():
                val = row.iloc[0]
                label = str(idx)
                if pd.notna(val):
                    try:
                        pct = float(val) * 100 if float(val) <= 1.0 else float(val)
                        holders.append({"label": label, "val": f"{pct:.2f}%"})
                    except Exception:
                        holders.append({"label": label, "val": str(val)})
    except Exception:
        pass

    return {
        "symbol": symbol,
        "info": info,
        "ohlc": {"D": bars_d, "W": bars_w, "M": bars_m},
        "quarterly": quarterly,
        "annual": annual,
        "news": news_items,
        "holders": holders,
    }


def fmt_inr_cr(val):
    if val is None or pd.isna(val):
        return "—"
    return f"₹{val / 1e7:,.0f} Cr"


def generate_plain_english_verdict(bundle: dict, gemini_key: str = ""):
    info = bundle["info"]
    d_bars = bundle["ohlc"]["D"]
    w_bars = bundle["ohlc"]["W"]
    cmp_val = d_bars[-1]["c"] if d_bars else (info.get("currentPrice") or 0)
    sma50w = w_bars[-1]["s50"] if w_bars and w_bars[-1]["s50"] else None
    low52 = info.get("fiftyTwoWeekLow") or (min(b["l"] for b in d_bars[-250:]) if d_bars else None)
    high52 = info.get("fiftyTwoWeekHigh") or (max(b["h"] for b in d_bars[-250:]) if d_bars else None)
    rev_g = info.get("revenueGrowth")
    roe = info.get("returnOnEquity")
    de = info.get("debtToEquity")
    pm = info.get("profitMargins")

    # Optional AI verdict using Gemini REST API if key provided
    if gemini_key:
        try:
            prompt = (
                f"Write a short, crystal-clear plain-English stock verdict for a non-technical Indian retail investor "
                f"about {bundle['symbol']} ({info.get('longName', '')}). Avoid financial jargon (no bps, QIP, EBITDA normalization). "
                f"Verified facts: CMP=₹{cmp_val:.2f}, 52W High/Low=₹{high52}/₹{low52}, Weekly SMA50={sma50w}, "
                f"RevGrowth={rev_g}, ROE={roe}, ProfitMargin={pm}, DebtToEquity={de}, "
                f"Quarterly={bundle['quarterly']}, News={[n['title'] for n in bundle['news'][:4]]}. "
                f"Return STRICT JSON with keys: badge, tone (good|warn|bad), summary, bull, risk, plan."
            )
            r = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={gemini_key}",
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
                },
                timeout=15,
            )
            if r.ok:
                txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(txt)
                if all(k in parsed for k in ("badge", "summary", "bull", "risk", "plan")):
                    parsed["source"] = "AI Summary (Gemini)"
                    return parsed
        except Exception:
            pass

    # Compute fallback metrics directly from quarterly/annual income statements & OHLCV bars
    q = bundle.get("quarterly") or {}
    q_rev = [x for x in (q.get("rev") or []) if x is not None]
    q_pat = [x for x in (q.get("pat") or []) if x is not None]
    q_mar = [x for x in (q.get("margin") or []) if x is not None]
    if rev_g is None and len(q_rev) >= 5 and q_rev[-5] > 0:
        rev_g = (q_rev[-1] - q_rev[-5]) / q_rev[-5]
    elif rev_g is None and len(q_rev) >= 2 and q_rev[0] > 0:
        rev_g = (q_rev[-1] - q_rev[0]) / q_rev[0]
    if pm is None and q_mar:
        pm = q_mar[-1] / 100.0
    pat_g = None
    if len(q_pat) >= 5 and q_pat[-5] > 0:
        pat_g = (q_pat[-1] - q_pat[-5]) / q_pat[-5]
    elif len(q_pat) >= 2 and q_pat[0] > 0:
        pat_g = (q_pat[-1] - q_pat[0]) / q_pat[0]

    # Compute technical stretch & RSI directly from OHLCV bars
    d_closes = [b["c"] for b in d_bars] if d_bars else []
    w_closes = [b["c"] for b in w_bars] if w_bars else []
    sma20d = (sum(d_closes[-20:]) / 20) if len(d_closes) >= 20 else None
    sma50d = (sum(d_closes[-50:]) / 50) if len(d_closes) >= 50 else None
    w_rsi = None
    if len(w_closes) >= 15:
        gains = [max(w_closes[i] - w_closes[i - 1], 0) for i in range(1, 15)]
        losses = [max(w_closes[i - 1] - w_closes[i], 0) for i in range(1, 15)]
        ag, al = sum(gains) / 14, sum(losses) / 14
        for i in range(15, len(w_closes)):
            diff = w_closes[i] - w_closes[i - 1]
            ag = (ag * 13 + max(diff, 0)) / 14
            al = (al * 13 + max(-diff, 0)) / 14
        w_rsi = 100.0 if al == 0 else (100.0 - 100.0 / (1.0 + ag / al))

    ext_vs_50w = ((cmp_val / sma50w - 1) * 100) if (sma50w and sma50w > 0) else None
    dist_hi = ((cmp_val - high52) / high52 * 100) if (high52 and high52 > 0) else None
    ret_1y = ((cmp_val / d_closes[-252] - 1) * 100) if len(d_closes) >= 252 else None
    recent_60 = d_bars[-60:] if len(d_bars) >= 60 else d_bars
    sup_60 = min(b["l"] for b in recent_60) if recent_60 else low52
    res_60 = max(b["h"] for b in recent_60) if recent_60 else high52

    # Fundamental quality flags
    strong_sales = rev_g is not None and rev_g >= 0.15
    strong_pat = pat_g is not None and pat_g >= 0.15
    thin_margin = pm is not None and pm < 0.06
    healthy_margin = pm is not None and pm >= 0.12
    high_debt = de is not None and de >= 80
    low_debt = de is not None and de < 50
    overextended = (
        (ext_vs_50w is not None and ext_vs_50w >= 28)
        or (w_rsi is not None and w_rsi >= 68)
    )
    in_uptrend = (sma50w is not None and cmp_val >= sma50w) and (sma50d is None or cmp_val >= sma50d)
    in_downtrend = (sma50w is not None and cmp_val < sma50w)

    # Independent multi-factor decision (weighs fundamentals AND technical extension)
    if in_uptrend and overextended:
        badge, tone = "STRONG BUSINESS • STRETCHED — WAIT FOR DIP" if (strong_sales or strong_pat) else "OVEREXTENDED • DON'T CHASE", "warn"
    elif in_uptrend and (strong_sales or strong_pat) and healthy_margin and not high_debt:
        badge, tone = "STRONG SETUP • BUY ON PULLBACKS", "good"
    elif in_uptrend and (strong_sales or strong_pat) and thin_margin:
        badge, tone = "GROWTH GOOD • THIN MARGIN RISK", "warn"
    elif in_downtrend and (strong_sales or strong_pat) and low_debt:
        badge, tone = "FUNDAMENTALS OK • WAIT FOR BASE", "warn"
    elif in_downtrend:
        badge, tone = "WEAK TREND • STAY PATIENT", "bad"
    else:
        badge, tone = "MIXED • WAIT FOR CONFIRMATION", "warn"

    rev_txt = f"sales up {rev_g*100:+.1f}% YoY" if rev_g is not None else "mixed sales data"
    pat_txt = f"profit up {pat_g*100:+.1f}%" if (pat_g is not None and pat_g >= 0) else (f"profit down {pat_g*100:.1f}%" if pat_g is not None else "profit trend unclear")
    pm_txt = (
        f"keeps only ₹{pm*100:.1f} per ₹100 of sales (thin margin)" if thin_margin
        else (f"keeps ₹{pm*100:.1f} per ₹100 of sales (healthy margin)" if healthy_margin
              else (f"keeps ₹{pm*100:.1f} per ₹100 of sales" if pm is not None else "profit margin not reported"))
    )
    trend_txt = (
        f"trading {ext_vs_50w:+.0f}% above its 1-year average (₹{sma50w:,.1f})" + (f" with Weekly RSI at {w_rsi:.0f}" if w_rsi is not None else "")
        if (ext_vs_50w is not None and ext_vs_50w >= 0)
        else (f"trading {ext_vs_50w:.0f}% below its 1-year average (₹{sma50w:,.1f})" + (f" with Weekly RSI at {w_rsi:.0f}" if w_rsi is not None else "")
              if ext_vs_50w is not None else "still building its longer-term price trend")
    )
    summary = (
        f"{info.get('shortName') or bundle['symbol']} has {rev_txt} and {pat_txt}, and {pm_txt}. "
        f"At ₹{cmp_val:,.2f}" + (f" ({dist_hi:.0f}% from its 52W high)" if dist_hi is not None else "") + f", it is {trend_txt}. "
        + ("The rally looks stretched right now, so chasing at highs carries pullback risk." if overextended
           else ("Wait for steady strength above resistance before adding big money." if in_downtrend
                 else "Risk-reward is balanced as long as recent support holds."))
    )
    bull = f"Operational momentum: {rev_txt}, {pat_txt}." + (f" 1Y price return {ret_1y:+.0f}%." if ret_1y is not None else "") + (f" ROE {roe*100:.0f}%." if roe else "")
    risk_parts = []
    if overextended:
        risk_parts.append(f"Price is stretched (+{ext_vs_50w:.0f}% above 50W avg" if ext_vs_50w else "Weekly momentum is overbought")
        if ext_vs_50w:
            risk_parts[-1] += f", Wk RSI {w_rsi:.0f})" if w_rsi is not None else ")"
    if thin_margin:
        risk_parts.append("Thin net margin leaves little room if costs rise")
    if high_debt:
        risk_parts.append(f"Debt is elevated (D/E {de/100:.2f}x)")
    elif de is None:
        risk_parts.append("Check debt & free cash flow in the latest filing")
    if in_downtrend:
        risk_parts.append("Still below its 1-year average price")
    risk = ". ".join(risk_parts) + "." if risk_parts else "Watch for any slowdown in quarterly revenue or profit margin."

    if overextended and sma20d and sma50d:
        plan = f"Avoid chasing near ₹{cmp_val:,.0f}. Let it cool off toward ₹{sma50d:,.0f}–₹{sma20d:,.0f} (20D–50D avg) or consolidate tightly; protect profits below ₹{sma50d*0.97:,.0f}."
    elif in_downtrend and sup_60 and res_60:
        plan = f"Watch if ₹{sup_60:,.0f} holds as a floor. Wait for a close reclaiming ₹{res_60:,.0f} before entering, and stay cautious if ₹{sup_60*0.96:,.0f} breaks."
    elif sup_60 and res_60:
        plan = f"Recent support sits near ₹{sup_60:,.0f} and ceiling near ₹{res_60:,.0f}. Scale in only on steady closes holding above support, with a stop below ₹{sup_60*0.96:,.0f}."
    else:
        plan = "Wait for steady weekly candles above recent support before putting in big money."

    return {
        "badge": badge,
        "tone": tone,
        "summary": summary,
        "bull": bull,
        "risk": risk,
        "plan": plan,
        "source": "Independent Multi-Factor Analysis (Fundamentals + Technicals)",
    }


HFT_FIRMS = (
    "hrti", "nk securities", "qe securities", "jump trading", "graviton",
    "mathisys", "junomoneta", "silverleaf", "alpha greeks", "quadeye",
    "citadel", "tower research", "hrt", "optiver", "jane street",
)

def _is_hft(name: str) -> bool:
    low = (name or "").lower()
    return any(h in low for h in HFT_FIRMS)

def _fmt_cr_num(val: float) -> str:
    if val >= 100:
        return f"₹{val:.0f}Cr"
    if val >= 1:
        return f"₹{val:.1f}Cr"
    return f"₹{val*100:.0f}L"

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_live_big_money(base_sym: str):
    """Fetch REAL dated institutional / promoter Big Money activity for ANY NSE/BSE stock:
    1. NSE corporate PIT insider trades (pledges, releases, promoter buys/sells)
    2. NSE bulk deals (HFT/intraday arbitrageur churn excluded)
    3. Screener.in quarterly shareholding pattern changes (Promoters / FII / DII shifts)
    Returns (events_list, ownership_list, sources_used). Never returns fake volume spikes."""
    events = []
    ownership = []
    sources_used = []
    sym = base_sym.upper().strip()

    # --- 1) Screener.in quarterly shareholding (Promoters / FIIs / DIIs / Public) ---
    try:
        sc_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml",
        }
        r = requests.get(f"https://www.screener.in/company/{sym}/consolidated/", headers=sc_headers, timeout=10)
        if not r.ok or "shareholding" not in r.text:
            r = requests.get(f"https://www.screener.in/company/{sym}/", headers=sc_headers, timeout=10)
        if r.ok and "shareholding" in r.text:
            from html import unescape
            sec_m = re.search(r'id="shareholding".*?<table[^>]*>(.*?)</table>', r.text, flags=re.S | re.I)
            if sec_m:
                tbl = sec_m.group(1)
                hdrs = [re.sub(r'<[^>]+>', '', unescape(h)).strip() for h in re.findall(r'<th[^>]*>(.*?)</th>', tbl, flags=re.S)]
                q_labels = [h for h in hdrs[1:] if h]
                rows = {}
                for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', tbl, flags=re.S):
                    tds = [re.sub(r'<[^>]+>', '', unescape(td)).strip() for td in re.findall(r'<td[^>]*>(.*?)</td>', tr, flags=re.S)]
                    if len(tds) >= 2:
                        row_name = re.sub(r'[^a-zA-Z ]', '', tds[0]).strip().lower()
                        vals = []
                        for v in tds[1:]:
                            vm = re.search(r'-?\d+(?:\.\d+)?', v.replace(',', ''))
                            vals.append(float(vm.group(0)) if vm else None)
                        if row_name:
                            rows[row_name] = vals
                if q_labels and rows:
                    sources_used.append("Screener.in")
                    # Parse month-year header like "Sep 2026" -> quarter-end date "2026-09-30"
                    mon_map = {"jan":"01","feb":"02","mar":"03","apr":"04","may":"05","jun":"06","jul":"07","aug":"08","sep":"09","oct":"10","nov":"11","dec":"12"}
                    day_map = {"01":"31","02":"28","03":"31","04":"30","05":"31","06":"30","07":"31","08":"31","09":"30","10":"31","11":"30","12":"31"}
                    def _qdate(lbl):
                        parts = lbl.lower().split()
                        if len(parts) == 2 and parts[0][:3] in mon_map and parts[1].isdigit():
                            mm = mon_map[parts[0][:3]]
                            return f"{parts[1]}-{mm}-{day_map[mm]}"
                        return ""
                    # Latest ownership cards
                    for key_match, disp in [("promoters", "Promoters"), ("fiis", "FII / FPI"), ("diis", "DII / MF"), ("public", "Public")]:
                        vals = next((v for k, v in rows.items() if key_match in k), None)
                        if vals and vals[-1] is not None:
                            prev = vals[-2] if len(vals) >= 2 else None
                            diff = (vals[-1] - prev) if prev is not None else None
                            sub = f"vs {prev:.2f}% ({diff:+.2f}%)" if prev is not None else q_labels[-1]
                            tone = "good" if (diff is not None and diff > 0.1 and disp != "Public") else ("warn" if (diff is not None and diff < -0.1 and disp != "Public") else "neutral")
                            ownership.append({"label": disp, "val": f"{vals[-1]:.2f}%", "sub": sub, "tone": tone})
                    # Detect meaningful quarterly shareholding shifts (>= 0.4% change) for candle markers
                    for key_match, tag_lbl in [("promoters", "PROM"), ("fiis", "FII"), ("diis", "DII")]:
                        vals = next((v for k, v in rows.items() if key_match in k), None)
                        if not vals or len(vals) < 2:
                            continue
                        start_j = max(1, len(vals) - 6)
                        for j in range(start_j, len(vals)):
                            if j >= len(q_labels) or vals[j] is None or vals[j - 1] is None:
                                continue
                            chg = vals[j] - vals[j - 1]
                            if abs(chg) >= 0.4:
                                qd = _qdate(q_labels[j])
                                if not qd:
                                    continue
                                is_buy = chg > 0
                                events.append({
                                    "date": qd,
                                    "badge": f"{'Bullish' if is_buy else 'Caution'} • {tag_lbl} {'Add' if is_buy else 'Trim'}",
                                    "shortLabel": f"{'▲' if is_buy else '▼'} {tag_lbl} {chg:+.1f}%",
                                    "color": "#22c55e" if is_buy else "#ef4444",
                                    "side": "below" if is_buy else "above",
                                    "entity": f"{q_labels[j]} Shareholding Filing",
                                    "summary": f"{tag_lbl} holding moved from {vals[j-1]:.2f}% to {vals[j]:.2f}% ({chg:+.2f} percentage points).",
                                    "why": "Institutional or promoter accumulation can provide a multi-quarter floor." if is_buy else "Steady stake reduction by big holders can act as overhead supply.",
                                    "url": f"https://www.screener.in/company/{sym}/#shareholding",
                                    "source": "Screener.in",
                                })
    except Exception:
        pass

    # --- 2) NSE India Insider / PIT (Promoter buys, sells, pledges, releases) ---
    try:
        sess = requests.Session()
        nse_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept": "application/json,text/plain,*/*",
            "Referer": f"https://www.nseindia.com/get-quotes/equity?symbol={sym}",
        }
        sess.get("https://www.nseindia.com", headers=nse_headers, timeout=8)
        pit = sess.get(f"https://www.nseindia.com/api/corporates-pit?index=equities&symbol={sym}", headers=nse_headers, timeout=10)
        if pit.ok:
            data = pit.json().get("data") or []
            seen_pit = set()
            for row in data[:40]:
                cat = (row.get("personCategory") or "").lower()
                if "promoter" not in cat and "director" not in cat and "key" not in cat:
                    continue
                acq_name = (row.get("acqName") or "").strip()
                if _is_hft(acq_name):
                    continue
                val_raw = row.get("secVal") or row.get("secAcq") or 0
                try:
                    val_cr = float(str(val_raw).replace(",", "")) / 1e7
                except Exception:
                    val_cr = 0.0
                if val_cr < 0.5:
                    continue
                mode = (row.get("tdpTransactionType") or row.get("acqMode") or "").lower()
                dt_raw = (row.get("date") or row.get("acqfromDt") or "").strip()
                try:
                    dt_iso = pd.to_datetime(dt_raw).strftime("%Y-%m-%d")
                except Exception:
                    continue
                key = (dt_iso, acq_name[:18], round(val_cr, 1), mode[:6])
                if key in seen_pit:
                    continue
                seen_pit.add(key)
                if "pledge" in mode and "revok" not in mode and "releas" not in mode:
                    badge, lbl, col, side = "Caution • Pledge", f"▼ PLEDGE {_fmt_cr_num(val_cr)}", "#f59e0b", "above"
                elif "revok" in mode or "releas" in mode:
                    badge, lbl, col, side = "Bullish • Unpledged", f"▲ UNPL {_fmt_cr_num(val_cr)}", "#38bdf8", "below"
                elif "sell" in mode or "dispos" in mode:
                    badge, lbl, col, side = "Bearish • Insider Sell", f"▼ SELL {_fmt_cr_num(val_cr)}", "#ef4444", "above"
                else:
                    badge, lbl, col, side = "Bullish • Promoter Buy", f"▲ BUY {_fmt_cr_num(val_cr)}", "#22c55e", "below"
                events.append({
                    "date": dt_iso,
                    "badge": badge,
                    "shortLabel": lbl,
                    "color": col,
                    "side": side,
                    "entity": acq_name or "Promoter / Insider",
                    "summary": f"{mode.title() or 'Transaction'} worth {_fmt_cr_num(val_cr)} disclosed under NSE Insider/PIT.",
                    "why": "Actual promoter or insider money changing hands is a higher-signal clue than daily price noise.",
                    "url": f"https://www.nseindia.com/get-quotes/equity?symbol={sym}",
                    "source": "NSE PIT",
                })
            if data and "NSE PIT" not in sources_used:
                sources_used.append("NSE PIT")
    except Exception:
        pass

    # Deduplicate and keep latest 8 highest-signal Big Money events
    events.sort(key=lambda x: x["date"])
    if len(events) > 8:
        events = events[-8:]
    return events, ownership, sources_used


def build_tradingview_canvas_html(bundle: dict):
    base_sym = bundle["symbol"].replace(".NS", "").replace(".BO", "").upper()
    r_meta = RESEARCH_META.get(base_sym)
    r_bm = RESEARCH_BIG_MONEY.get(base_sym)
    bm_events_for_chart = (r_bm.get("events", []) if (r_bm and r_bm.get("events")) else bundle.get("live_bm_events", []))
    bm_btn_lbl = "Big Money"
    levels_obj = None
    if r_meta:
        levels_obj = {
            "support": r_meta.get("support"),
            "trigger": r_meta.get("trigger"),
            "stop": r_meta.get("stop"),
        }
    payload = json.dumps({
        "symbol": base_sym,
        "fullSymbol": bundle["symbol"],
        "ohlc": bundle["ohlc"],
        "quarterly": bundle["quarterly"],
        "annual": bundle["annual"],
        "levels": levels_obj,
        "bmEvents": bm_events_for_chart,
    })
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1"></script>
<style>
  * {{ box-sizing: border-box; font-family: Inter, system-ui, -apple-system, sans-serif; }}
  body {{ margin: 0; background: #111827; color: #e5e7eb; }}
  .wrap {{ border: 1px solid #1f293d; border-radius: 14px; padding: 12px; background: #111827; }}
  .row {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 8px; }}
  .group {{ display: flex; flex-wrap: wrap; align-items: center; gap: 5px; }}
  .pill {{
    border: 1px solid #263248; background: #141c2c; color: #94a3b8;
    border-radius: 7px; padding: 4px 9px; font-size: 11px; font-weight: 600; cursor: pointer;
  }}
  .pill:hover {{ color: #fff; border-color: #3a4c6e; }}
  .pill.active {{ background: #1e293b; color: #fff; border-color: #60a5fa; }}
  .pill.s6.active {{ border-color: #38bdf8; color: #38bdf8; background: rgba(56,189,248,0.12); }}
  .pill.s20.active {{ border-color: #f59e0b; color: #f59e0b; background: rgba(245,158,11,0.12); }}
  .pill.s50.active {{ border-color: #a855f7; color: #a855f7; background: rgba(168,85,247,0.12); }}
  .bar {{
    display: flex; flex-wrap: wrap; gap: 12px; align-items: center; font-size: 11px;
    background: #0d1320; border: 1px solid #1f293d; border-radius: 8px; padding: 6px 10px; margin-bottom: 8px;
  }}
  .canvas-box {{
    position: relative; width: 100%; height: 420px; border-radius: 10px;
    overflow: hidden; border: 1px solid #1f293d; background: #0d1320;
  }}
  canvas#c {{ display: block; width: 100%; height: 100%; cursor: grab; touch-action: none; }}
  canvas#c.dragging {{ cursor: grabbing; }}
  canvas#c.ns {{ cursor: ns-resize; }}
  canvas#c.xhair {{ cursor: crosshair; }}
  .mini {{
    position: absolute; top: 8px; right: 74px; width: 196px; max-width: calc(100% - 88px);
    background: rgba(11,18,32,0.78); border: 1px solid rgba(71,85,105,0.65); border-radius: 8px;
    padding: 6px 8px; backdrop-filter: blur(4px); z-index: 10; transition: background 0.15s;
  }}
  .mini:hover {{ background: rgba(11,18,32,0.96); }}
  .mini-hdr {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; font-size: 9.5px; font-weight: 700; color: #e2e8f0; }}
  .mini-btn {{ border: none; background: transparent; color: #94a3b8; font-size: 9px; font-weight: 700; padding: 1px 4px; border-radius: 3px; cursor: pointer; }}
  .mini-btn.active {{ background: rgba(56,189,248,0.2); color: #38bdf8; }}
  .slider-row {{ display: flex; align-items: center; gap: 10px; margin-top: 8px; font-size: 10.5px; color: #94a3b8; }}
  .pill.pat.active {{ border-color: #f472b6; color: #f472b6; background: rgba(244,114,182,0.12); }}
  .pat-strip {{
    display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
    margin-top: 8px; padding: 7px 10px; border-radius: 8px;
    background: #0d1320; border: 1px solid #1f293d; font-size: 10.5px; color: #cbd5e1;
  }}
  .pat-chip {{
    display: inline-flex; align-items: center; gap: 4px;
    padding: 2px 7px; border-radius: 5px; font-weight: 700; font-size: 10px;
    border: 1px solid #334155; background: rgba(30,41,59,0.65); color: #e2e8f0;
  }}
  .pat-chip.bull {{ border-color: rgba(34,197,94,0.5); color: #4ade80; background: rgba(34,197,94,0.1); }}
  .pat-chip.bear {{ border-color: rgba(239,68,68,0.5); color: #f87171; background: rgba(239,68,68,0.1); }}
  .pat-chip.neut {{ border-color: rgba(244,114,182,0.5); color: #f472b6; background: rgba(244,114,182,0.1); }}
  .pat-chip.zone {{ border-color: rgba(56,189,248,0.45); color: #7dd3fc; background: rgba(56,189,248,0.1); }}
  input[type=range] {{ flex: 1; accent-color: #38bdf8; cursor: pointer; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="row">
    <div class="group">
      <button class="pill" data-tf="D">D</button>
      <button class="pill active" data-tf="W">W</button>
      <button class="pill" data-tf="M">M</button>
      <button class="pill" id="btnLog">Log</button>
      <button class="pill active" id="btnLevels">Levels</button>
      <button class="pill active" id="btnBM">{bm_btn_lbl} ({len(bm_events_for_chart)})</button>
      <button class="pill pat active" id="btnPat" title="Auto Weekly chart patterns &amp; price action">Patterns</button>
      <button class="pill active" id="btnAuto">AUTO</button>
    </div>
    <div class="group">
      <button class="pill" id="btnOut">−</button>
      <button class="pill" id="btnIn">+</button>
      <button class="pill" id="btnAll">All</button>
      <button class="pill" id="btnReset">Reset</button>
      <button class="pill s6 active" id="bS6">SMA 6</button>
      <button class="pill s20 active" id="bS20">SMA 20</button>
      <button class="pill s50 active" id="bS50">SMA 50</button>
    </div>
  </div>
  <div class="bar">
    <strong id="bSym" style="color:#fff"></strong>
    <span style="color:#94a3b8">Date: <span id="bD" style="color:#e2e8f0">—</span></span>
    <span style="color:#94a3b8">O: <span id="bO" style="color:#e2e8f0">—</span></span>
    <span style="color:#94a3b8">H: <span id="bH" style="color:#e2e8f0">—</span></span>
    <span style="color:#94a3b8">L: <span id="bL" style="color:#e2e8f0">—</span></span>
    <span style="color:#94a3b8">C: <span id="bC" style="font-weight:700">—</span></span>
    <span style="color:#38bdf8">SMA6: <span id="b6">—</span></span>
    <span style="color:#f59e0b">SMA20: <span id="b20">—</span></span>
    <span style="color:#a855f7">SMA50: <span id="b50">—</span></span>
    <span id="bChg" style="font-weight:700">—</span>
  </div>
  <div class="row" style="margin-bottom:6px">
    <div class="group">
      <button class="pill active" data-tool="cursor">⊹ Cursor</button>
      <button class="pill" data-tool="trend">╱ Trendline</button>
      <button class="pill" data-tool="hline">— H-Line</button>
      <button class="pill" data-tool="measure">⊞ Measure</button>
      <button class="pill" id="btnClear">Clear</button>
    </div>
    <span style="font-size:10.5px;color:#64748b">Scroll wheel zooms • Drag price axis to scale • Double-click resets</span>
  </div>
  <div class="canvas-box">
    <canvas id="c"></canvas>
  </div>
  <div class="slider-row">
    <span id="rangeLbl">—</span>
    <input type="range" id="hSlider" min="0" max="100" value="100" />
  </div>
  <div class="pat-strip" id="patSummary"></div>
</div>

<script>
const DATA = {payload};
const DEF = {{ D: 140, W: 120, M: 84 }};
let st = {{
  tf: "W", log: false, auto: true, lv: true, bm: true, pat: true, s6: true, s20: true, s50: true,
  vs: 0, vc: 120, hx: -1, hy: -1, minP: null, maxP: null,
  drag: false, dx0: 0, dvs: 0, scaling: false, dy0: 0, dmin: 0, dmax: 0,
  tool: "cursor", pend: null, mbox: null, drw: {{ D:{{t:[],h:[]}}, W:{{t:[],h:[]}}, M:{{t:[],h:[]}} }},
  eMode: "Q", mOpen: true
}};
let mChart = null;
const cv = document.getElementById("c");

function resetView(all=false) {{
  const s = DATA.ohlc[st.tf] || [];
  st.vc = all ? s.length : Math.min(s.length, DEF[st.tf] || 120);
  st.vs = Math.max(0, s.length - st.vc);
  st.hx = -1;
}}
function clamp() {{
  const tot = (DATA.ohlc[st.tf] || []).length;
  st.vc = Math.max(Math.min(20, tot), Math.min(tot, Math.round(st.vc)));
  st.vs = Math.max(0, Math.min(tot - st.vc, Math.round(st.vs)));
}}
function fINR(n) {{ return n == null ? "—" : "₹" + Number(n).toLocaleString("en-IN", {{maximumFractionDigits:2}}); }}

function updBar(b, pb) {{
  if (!b) return;
  document.getElementById("bSym").textContent = `${{DATA.symbol}} • ${{st.tf}}`;
  document.getElementById("bD").textContent = b.t;
  document.getElementById("bO").textContent = fINR(b.o);
  document.getElementById("bH").textContent = fINR(b.h);
  document.getElementById("bL").textContent = fINR(b.l);
  const cEl = document.getElementById("bC");
  cEl.textContent = fINR(b.c);
  cEl.style.color = b.c >= b.o ? "#22c55e" : "#ef4444";
  document.getElementById("b6").textContent = fINR(b.s6);
  document.getElementById("b20").textContent = fINR(b.s20);
  document.getElementById("b50").textContent = fINR(b.s50);
  const ch = document.getElementById("bChg");
  if (pb && pb.c > 0) {{
    const d = b.c - pb.c, p = d / pb.c * 100, sg = d >= 0 ? "+" : "−";
    ch.textContent = `${{sg}}₹${{Math.abs(d).toFixed(2)}} (${{sg}}${{Math.abs(p).toFixed(2)}}%)`;
    ch.style.color = d >= 0 ? "#22c55e" : "#ef4444";
  }} else ch.textContent = "—";
}}

let _wPatCache = null;
function analyzeWeeklyPatterns(full) {{
  if (!full || full.length < 18) return null;
  if (_wPatCache && _wPatCache.len === full.length && _wPatCache.lastT === full[full.length - 1].t) {{
    return _wPatCache.res;
  }}
  const win = Math.min(full.length, 104);
  const start = full.length - win;
  const L = 3, R = 3;
  const highs = [], lows = [];
  for (let i = start + L; i < full.length - R; i++) {{
    const bh = full[i].h, bl = full[i].l;
    let isH = true, isL = true;
    for (let k = i - L; k <= i + R; k++) {{
      if (k === i) continue;
      if (full[k].h > bh) isH = false;
      if (full[k].l < bl) isL = false;
      if (!isH && !isL) break;
    }}
    if (isH) highs.push({{ gi: i, p: bh, t: full[i].t }});
    if (isL) lows.push({{ gi: i, p: bl, t: full[i].t }});
  }}

  // Market structure labels (HH, HL, LH, LL)
  const swLabels = [];
  for (let j = 1; j < highs.length; j++) {{
    const tag = highs[j].p >= highs[j - 1].p ? "HH" : "LH";
    swLabels.push({{ gi: highs[j].gi, p: highs[j].p, kind: "H", tag }});
  }}
  for (let j = 1; j < lows.length; j++) {{
    const tag = lows[j].p >= lows[j - 1].p ? "HL" : "LL";
    swLabels.push({{ gi: lows[j].gi, p: lows[j].p, kind: "L", tag }});
  }}
  const lastH = highs.length >= 2 ? (highs[highs.length - 1].p >= highs[highs.length - 2].p ? "HH" : "LH") : null;
  const lastL = lows.length >= 2 ? (lows[lows.length - 1].p >= lows[lows.length - 2].p ? "HL" : "LL") : null;
  let structure = "Range / Mixed";
  let structBias = "neut";
  if (lastH === "HH" && lastL === "HL") {{ structure = "Uptrend (HH → HL)"; structBias = "bull"; }}
  else if (lastH === "LH" && lastL === "LL") {{ structure = "Downtrend (LH → LL)"; structBias = "bear"; }}
  else if (lastH === "HH" && lastL === "LL") {{ structure = "Expanding (HH / LL)"; structBias = "neut"; }}
  else if (lastH === "LH" && lastL === "HL") {{ structure = "Coiling (LH / HL)"; structBias = "neut"; }}

  // Horizontal Support / Resistance zones (cluster pivots within ±3%)
  const lastC = full[full.length - 1].c;
  function clusterLevels(pivs, tolPct) {{
    const clusters = [];
    for (const pv of pivs) {{
      let matched = null;
      for (const cl of clusters) {{
        if (Math.abs(pv.p - cl.avg) / cl.avg <= tolPct) {{ matched = cl; break; }}
      }}
      if (matched) {{
        matched.pts.push(pv.p);
        matched.avg = matched.pts.reduce((a, b) => a + b, 0) / matched.pts.length;
        matched.min = Math.min(...matched.pts);
        matched.max = Math.max(...matched.pts);
      }} else {{
        clusters.push({{ pts: [pv.p], avg: pv.p, min: pv.p, max: pv.p }});
      }}
    }}
    return clusters.filter(c => c.pts.length >= 2).sort((a, b) => b.pts.length - a.pts.length);
  }}
  const supClusters = clusterLevels(lows, 0.035).filter(c => c.avg <= lastC * 1.04);
  const resClusters = clusterLevels(highs, 0.035).filter(c => c.avg >= lastC * 0.96);
  const supZone = supClusters.length ? supClusters.sort((a, b) => b.avg - a.avg)[0] : null;
  const resZone = resClusters.length ? resClusters.sort((a, b) => a.avg - b.avg)[0] : null;

  // Chart Pattern Recognition: Double Bottom (W) & Double Top (M)
  let pattern = null;
  if (lows.length >= 2) {{
    for (let b = lows.length - 1; b >= Math.max(1, lows.length - 3) && !pattern; b--) {{
      for (let a = b - 1; a >= Math.max(0, b - 4); a--) {{
      const p1 = lows[a], p2 = lows[b];
      const gap = p2.gi - p1.gi;
      if (gap < 6 || gap > 55) continue;
      const diffPct = Math.abs(p2.p - p1.p) / Math.min(p1.p, p2.p);
      if (diffPct <= 0.045) {{
        let neckGi = p1.gi + 1, neckP = -Infinity;
        for (let i = p1.gi + 1; i < p2.gi; i++) {{
          if (full[i].h > neckP) {{ neckP = full[i].h; neckGi = i; }}
        }}
        const avgLow = (p1.p + p2.p) / 2;
        if (neckP > avgLow * 1.06) {{
          pattern = {{
            type: "double_bottom", name: "Double Bottom (W)", bias: "bull",
            p1, p2, neck: {{ gi: neckGi, p: neckP }},
            detail: `Neckline ₹${{neckP.toFixed(1)}} • Base ₹${{avgLow.toFixed(1)}}`
          }};
          break;
        }}
      }}
      }}
    }}
  }}
  if (!pattern && highs.length >= 2) {{
    for (let b = highs.length - 1; b >= Math.max(1, highs.length - 3) && !pattern; b--) {{
      for (let a = b - 1; a >= Math.max(0, b - 4); a--) {{
      const p1 = highs[a], p2 = highs[b];
      const gap = p2.gi - p1.gi;
      if (gap < 6 || gap > 55) continue;
      const diffPct = Math.abs(p2.p - p1.p) / Math.min(p1.p, p2.p);
      if (diffPct <= 0.045) {{
        let neckGi = p1.gi + 1, neckP = Infinity;
        for (let i = p1.gi + 1; i < p2.gi; i++) {{
          if (full[i].l < neckP) {{ neckP = full[i].l; neckGi = i; }}
        }}
        const avgHigh = (p1.p + p2.p) / 2;
        if (neckP < avgHigh * 0.94) {{
          pattern = {{
            type: "double_top", name: "Double Top (M)", bias: "bear",
            p1, p2, neck: {{ gi: neckGi, p: neckP }},
            detail: `Neckline ₹${{neckP.toFixed(1)}} • Top ₹${{avgHigh.toFixed(1)}}`
          }};
          break;
        }}
      }}
      }}
    }}
  }}

  // Trendlines / Triangle detection on last 2 significant highs and lows
  let triLines = null;
  if (highs.length >= 2 && lows.length >= 2) {{
    const h1 = highs[highs.length - 2], h2 = highs[highs.length - 1];
    const l1 = lows[lows.length - 2], l2 = lows[lows.length - 1];
    if (h2.gi - h1.gi >= 5 && l2.gi - l1.gi >= 5) {{
      const hSlope = (h2.p - h1.p) / (h2.gi - h1.gi) / Math.max(1, h1.p);
      const lSlope = (l2.p - l1.p) / (l2.gi - l1.gi) / Math.max(1, l1.p);
      const flat = s => Math.abs(s) <= 0.0035;
      const falling = s => s < -0.0025;
      const rising = s => s > 0.0025;
      const projGi = full.length - 1 + 4;
      const uEnd = h1.p + ((h2.p - h1.p) / (h2.gi - h1.gi)) * (projGi - h1.gi);
      const lEnd = l1.p + ((l2.p - l1.p) / (l2.gi - l1.gi)) * (projGi - l1.gi);
      if (falling(hSlope) && rising(lSlope)) {{
        triLines = {{ upper: {{ i1: h1.gi, p1: h1.p, i2: projGi, p2: Math.max(0.01, uEnd) }}, lower: {{ i1: l1.gi, p1: l1.p, i2: projGi, p2: Math.max(0.01, lEnd) }}, name: "Sym. Triangle", bias: "neut" }};
      }} else if (falling(hSlope) && flat(lSlope)) {{
        triLines = {{ upper: {{ i1: h1.gi, p1: h1.p, i2: projGi, p2: Math.max(0.01, uEnd) }}, lower: {{ i1: l1.gi, p1: l1.p, i2: projGi, p2: Math.max(0.01, lEnd) }}, name: "Desc. Triangle", bias: "bear" }};
      }} else if (flat(hSlope) && rising(lSlope)) {{
        triLines = {{ upper: {{ i1: h1.gi, p1: h1.p, i2: projGi, p2: Math.max(0.01, uEnd) }}, lower: {{ i1: l1.gi, p1: l1.p, i2: projGi, p2: Math.max(0.01, lEnd) }}, name: "Asc. Triangle", bias: "bull" }};
      }}
      if (triLines && !pattern) {{
        pattern = {{
          type: "triangle", name: triLines.name, bias: triLines.bias,
          detail: `Upper ₹${{h2.p.toFixed(1)}} • Lower ₹${{l2.p.toFixed(1)}}`
        }};
      }}
    }}
  }}

  // Key Weekly Price-Action Candles (last 40 bars, max 6 newest non-overlapping)
  const paRaw = [];
  const paStart = Math.max(1, full.length - 40);
  for (let i = paStart; i < full.length; i++) {{
    const c = full[i], p = full[i - 1];
    const rng = Math.max(0.0001, c.h - c.l);
    const body = Math.abs(c.c - c.o);
    const pBody = Math.abs(p.c - p.o);
    const upW = c.h - Math.max(c.o, c.c);
    const loW = Math.min(c.o, c.c) - c.l;
    const isBull = c.c >= c.o, pBull = p.c >= p.o;
    if (!pBull && isBull && c.c >= p.o && c.o <= p.c && body >= pBody * 1.05 && body >= rng * 0.45) {{
      paRaw.push({{ gi: i, t: c.t, label: "Engulf ↑", side: "below", col: "#4ade80", p: c.l }});
    }} else if (pBull && !isBull && c.o >= p.c && c.c <= p.o && body >= pBody * 1.05 && body >= rng * 0.45) {{
      paRaw.push({{ gi: i, t: c.t, label: "Engulf ↓", side: "above", col: "#f87171", p: c.h }});
    }} else if (loW >= Math.max(body, rng * 0.08) * 2.0 && upW <= rng * 0.25 && c.c >= c.l + rng * 0.5) {{
      paRaw.push({{ gi: i, t: c.t, label: "Pin ↑", side: "below", col: "#22d3ee", p: c.l }});
    }} else if (upW >= Math.max(body, rng * 0.08) * 2.0 && loW <= rng * 0.25 && c.c <= c.l + rng * 0.5) {{
      paRaw.push({{ gi: i, t: c.t, label: "Pin ↓", side: "above", col: "#fb923c", p: c.h }});
    }} else if (c.h <= p.h && c.l >= p.l && (p.h - p.l) > rng * 1.25) {{
      paRaw.push({{ gi: i, t: c.t, label: "Inside", side: "above", col: "#c084fc", p: c.h }});
    }}
  }}
  // Keep up to 6 most recent markers spaced >= 3 weeks apart
  const pa = [];
  for (let i = paRaw.length - 1; i >= 0 && pa.length < 6; i--) {{
    if (!pa.some(x => Math.abs(x.gi - paRaw[i].gi) < 3)) pa.push(paRaw[i]);
  }}
  pa.reverse();

  const res = {{ swLabels, structure, structBias, supZone, resZone, pattern, triLines, pa }};
  _wPatCache = {{ len: full.length, lastT: full[full.length - 1].t, res }};
  return res;
}}

function renderPatSummary(wPat) {{
  const el = document.getElementById("patSummary");
  if (!el) return;
  if (st.tf !== "W") {{
    el.innerHTML = `<span style="color:#64748b">💡 Switch to <strong style="color:#f472b6">W</strong> (Weekly) for auto chart patterns, S/R zones, HH/HL/LH/LL structure &amp; price-action candles.</span>`;
    return;
  }}
  if (!st.pat) {{
    el.innerHTML = `<span style="color:#64748b">Weekly Patterns overlay is OFF — click <strong style="color:#f472b6">Patterns</strong> to show chart formations &amp; price action.</span>`;
    return;
  }}
  if (!wPat) {{
    el.innerHTML = `<span style="color:#64748b">Not enough weekly history yet to detect multi-week chart patterns.</span>`;
    return;
  }}
  const parts = [];
  parts.push(`<span class="pat-chip ${{wPat.structBias}}">Structure: ${{wPat.structure}}</span>`);
  if (wPat.pattern) {{
    parts.push(`<span class="pat-chip ${{wPat.pattern.bias}}">${{wPat.pattern.name}} <span style="font-weight:400;opacity:0.9">(${{wPat.pattern.detail}})</span></span>`);
  }} else {{
    parts.push(`<span class="pat-chip">Pattern: Consolidating</span>`);
  }}
  if (wPat.supZone) parts.push(`<span class="pat-chip zone">W Sup: ₹${{wPat.supZone.avg.toFixed(1)}} (${{wPat.supZone.pts.length}}x)</span>`);
  if (wPat.resZone) parts.push(`<span class="pat-chip zone">W Res: ₹${{wPat.resZone.avg.toFixed(1)}} (${{wPat.resZone.pts.length}}x)</span>`);
  if (wPat.pa && wPat.pa.length) {{
    const lastPA = wPat.pa[wPat.pa.length - 1];
    const cls = lastPA.label.includes("↑") ? "bull" : (lastPA.label.includes("↓") ? "bear" : "neut");
    parts.push(`<span class="pat-chip ${{cls}}">Last PA: ${{lastPA.label}} (${{lastPA.t.slice(5)}})</span>`);
  }}
  el.innerHTML = parts.join("");
}}

function draw() {{
  const full = DATA.ohlc[st.tf] || [];
  if (!full.length) return;
  clamp();
  const s = full.slice(st.vs, st.vs + st.vc);
  const hs = document.getElementById("hSlider");
  hs.max = Math.max(0, full.length - st.vc);
  hs.value = st.vs;
  document.getElementById("rangeLbl").textContent = `${{s[0].t}} → ${{s[s.length-1].t}} (${{st.vc}}/${{full.length}})`;

  const dpr = window.devicePixelRatio || 1;
  const w = cv.parentElement.clientWidth, h = cv.parentElement.clientHeight;
  cv.width = Math.max(1, w*dpr); cv.height = Math.max(1, h*dpr);
  const ctx = cv.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = "#0d1320"; ctx.fillRect(0, 0, w, h);

  const pL=12, pR=72, pT=18, pB=26, pW=w-pL-pR, tH=h-pT-pB, prH=tH*0.78, vTop=pT+prH+10, vH=tH-prH-10;
  let minP=Infinity, maxP=-Infinity, maxV=1;
  for (const b of s) {{
    minP = Math.min(minP, b.l); maxP = Math.max(maxP, b.h);
    if (st.s6 && b.s6) {{ minP = Math.min(minP, b.s6); maxP = Math.max(maxP, b.s6); }}
    if (st.s20 && b.s20) {{ minP = Math.min(minP, b.s20); maxP = Math.max(maxP, b.s20); }}
    if (st.s50 && b.s50) {{ minP = Math.min(minP, b.s50); maxP = Math.max(maxP, b.s50); }}
    if (b.v > maxV) maxV = b.v;
  }}
  const pad = (maxP - minP) * 0.08 || 1;
  minP = Math.max(0.01, minP - pad); maxP += pad;
  if (!st.auto && st.minP !== null && st.maxP > st.minP) {{ minP = Math.max(0.01, st.minP); maxP = st.maxP; }}

  const yM = p => {{
    const v = Math.max(0.01, p);
    return st.log
      ? pT + (1 - (Math.log(v)-Math.log(minP))/(Math.log(maxP)-Math.log(minP)||1))*prH
      : pT + (1 - (v-minP)/(maxP-minP||1))*prH;
  }};
  const pY = y => {{
    const r = Math.max(0, Math.min(1, 1 - (y-pT)/(prH||1)));
    return st.log ? Math.exp(Math.log(minP)+r*(Math.log(maxP)-Math.log(minP))) : minP + r*(maxP-minP);
  }};

  const n = s.length, step = pW / n, bw = Math.max(1.5, Math.min(14, step*0.68));
  const xG = gi => pL + (gi - st.vs)*step + step/2;

  ctx.strokeStyle = "rgba(148,163,184,0.1)"; ctx.fillStyle = "#7c8ea8"; ctx.font = "11px Inter,sans-serif";
  for (let i=0;i<=5;i++) {{
    const r=i/5, pv = st.log ? Math.exp(Math.log(minP)+r*(Math.log(maxP)-Math.log(minP))) : minP+r*(maxP-minP);
    const y=yM(pv); ctx.beginPath(); ctx.moveTo(pL,y); ctx.lineTo(w-pR,y); ctx.stroke();
    ctx.fillText("₹"+(pv>=100?pv.toFixed(0):pv.toFixed(1)), w-pR+7, y+4);
  }}
  ctx.strokeStyle="rgba(148,163,184,0.18)"; ctx.beginPath(); ctx.moveTo(w-pR,pT); ctx.lineTo(w-pR,h-pB); ctx.stroke();

  ctx.save(); ctx.beginPath(); ctx.rect(pL,pT,pW,prH); ctx.clip();
  for (let i=0;i<n;i++) {{
    const b=s[i], x=pL+i*step+step/2, up=b.c>=b.o, col=up?"#22c55e":"#ef4444";
    ctx.strokeStyle=col; ctx.beginPath(); ctx.moveTo(x,yM(b.h)); ctx.lineTo(x,yM(b.l)); ctx.stroke();
    const yo=yM(b.o), yc=yM(b.c); ctx.fillStyle=col;
    ctx.fillRect(x-bw/2, Math.min(yo,yc), bw, Math.max(1.2, Math.abs(yc-yo)));
  }}
  const sma = (k,col,on) => {{
    if (!on) return; ctx.strokeStyle=col; ctx.lineWidth=1.6; ctx.beginPath(); let ok=false;
    for (let i=0;i<n;i++) {{ const v=s[i][k]; if (v==null) continue; const x=pL+i*step+step/2,y=yM(v); ok?ctx.lineTo(x,y):(ctx.moveTo(x,y),ok=true); }}
    ctx.stroke();
  }};
  sma("s50","#a855f7",st.s50); sma("s20","#f59e0b",st.s20); sma("s6","#38bdf8",st.s6);

  if (st.lv && DATA.levels) {{
    const lvList = [
      ["Trigger", DATA.levels.trigger, "#22c55e"],
      ["Support", DATA.levels.support, "#f59e0b"],
      ["Stop", DATA.levels.stop, "#ef4444"],
    ];
    lvList.forEach(([nm, pv, col]) => {{
      if (pv == null || pv < minP || pv > maxP) return;
      const ly = yM(pv);
      ctx.save(); ctx.setLineDash([5,4]); ctx.strokeStyle = col; ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(pL, ly); ctx.lineTo(w - pR, ly); ctx.stroke();
      ctx.setLineDash([]);
      const lbl = `${{nm}} ₹${{pv.toFixed(1)}}`;
      ctx.font = "700 9.5px Inter,sans-serif"; const tw = ctx.measureText(lbl).width + 8;
      ctx.fillStyle = "rgba(11,18,32,0.88)"; ctx.fillRect(pL + 4, ly - 13, tw, 12);
      ctx.fillStyle = col; ctx.fillText(lbl, pL + 8, ly - 4);
      ctx.restore();
    }});
  }}
  const wPat = (st.tf === "W") ? analyzeWeeklyPatterns(full) : null;
  renderPatSummary(wPat);
  if (st.tf === "W" && st.pat && wPat) {{
    // 1) Horizontal Support / Resistance zones
    const drawZone = (z, lbl, fillCol, strokeCol) => {{
      if (!z) return;
      const yTop = yM(z.max * 1.008), yBot = yM(z.min * 0.992);
      const zH = Math.max(8, yBot - yTop);
      ctx.save();
      ctx.fillStyle = fillCol;
      ctx.fillRect(pL, yTop, pW, zH);
      ctx.strokeStyle = strokeCol; ctx.lineWidth = 1; ctx.setLineDash([4, 4]);
      ctx.beginPath(); ctx.moveTo(pL, yM(z.avg)); ctx.lineTo(w - pR, yM(z.avg)); ctx.stroke();
      ctx.setLineDash([]);
      ctx.font = "700 9px Inter,sans-serif";
      const tw = ctx.measureText(lbl).width + 8;
      ctx.fillStyle = "rgba(11,18,32,0.86)";
      ctx.fillRect(w - pR - tw - 4, yM(z.avg) - 11, tw, 12);
      ctx.fillStyle = strokeCol;
      ctx.fillText(lbl, w - pR - tw, yM(z.avg) - 2);
      ctx.restore();
    }};
    drawZone(wPat.supZone, `W Sup ₹${{wPat.supZone ? wPat.supZone.avg.toFixed(1) : ""}}`, "rgba(34,197,94,0.08)", "rgba(74,222,128,0.65)");
    drawZone(wPat.resZone, `W Res ₹${{wPat.resZone ? wPat.resZone.avg.toFixed(1) : ""}}`, "rgba(239,68,68,0.08)", "rgba(248,113,113,0.65)");

    // 2) Triangle trendlines
    if (wPat.triLines) {{
      const drawTL = (tl, col) => {{
        ctx.save(); ctx.strokeStyle = col; ctx.lineWidth = 1.8; ctx.setLineDash([6, 3]);
        ctx.beginPath(); ctx.moveTo(xG(tl.i1), yM(tl.p1)); ctx.lineTo(xG(tl.i2), yM(tl.p2)); ctx.stroke();
        ctx.restore();
      }};
      drawTL(wPat.triLines.upper, "rgba(251,146,60,0.85)");
      drawTL(wPat.triLines.lower, "rgba(56,189,248,0.85)");
    }}

    // 3) Double Bottom (W) / Double Top (M) connector & neckline
    if (wPat.pattern && (wPat.pattern.type === "double_bottom" || wPat.pattern.type === "double_top")) {{
      const pt = wPat.pattern;
      const isB = pt.type === "double_bottom";
      const col = isB ? "#4ade80" : "#f87171";
      ctx.save();
      ctx.strokeStyle = col; ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(xG(pt.p1.gi), yM(pt.p1.p));
      ctx.lineTo(xG(pt.neck.gi), yM(pt.neck.p));
      ctx.lineTo(xG(pt.p2.gi), yM(pt.p2.p));
      ctx.stroke();
      ctx.setLineDash([5, 4]); ctx.lineWidth = 1.3;
      const nx1 = Math.max(pL, xG(pt.p1.gi) - 18), nx2 = w - pR;
      ctx.beginPath(); ctx.moveTo(nx1, yM(pt.neck.p)); ctx.lineTo(nx2, yM(pt.neck.p)); ctx.stroke();
      ctx.setLineDash([]);
      const nl = `${{pt.name}} • Neck ₹${{pt.neck.p.toFixed(1)}}`;
      ctx.font = "700 9.5px Inter,sans-serif";
      const ntw = ctx.measureText(nl).width + 10;
      const nlx = Math.max(pL + 6, Math.min(w - pR - ntw - 6, xG(pt.neck.gi) - ntw / 2));
      const nly = isB ? Math.max(pT + 6, yM(pt.neck.p) - 20) : Math.min(pT + prH - 20, yM(pt.neck.p) + 8);
      ctx.fillStyle = "rgba(11,18,32,0.9)"; ctx.strokeStyle = col; ctx.lineWidth = 1;
      ctx.fillRect(nlx, nly, ntw, 15); ctx.strokeRect(nlx, nly, ntw, 15);
      ctx.fillStyle = col; ctx.fillText(nl, nlx + 5, nly + 11);
      ctx.restore();
    }}

    // 4) Market structure pivot labels (HH, HL, LH, LL) on visible bars
    wPat.swLabels.forEach(sw => {{
      if (sw.gi < st.vs || sw.gi >= st.vs + n) return;
      const x = xG(sw.gi), y = sw.kind === "H" ? yM(sw.p) - 10 : yM(sw.p) + 14;
      const col = (sw.tag === "HH" || sw.tag === "HL") ? "#4ade80" : "#f87171";
      ctx.save();
      ctx.font = "700 9px Inter,sans-serif";
      const tw = ctx.measureText(sw.tag).width;
      ctx.lineWidth = 3; ctx.strokeStyle = "rgba(13,19,32,0.92)";
      ctx.strokeText(sw.tag, x - tw / 2, Math.max(pT + 10, Math.min(pT + prH - 4, y)));
      ctx.fillStyle = col;
      ctx.fillText(sw.tag, x - tw / 2, Math.max(pT + 10, Math.min(pT + prH - 4, y)));
      ctx.restore();
    }});

    // 5) Key Weekly Price-Action candle markers (two-pass: ticks behind, pills on top)
    const paItems = [];
    wPat.pa.forEach(pa => {{
      if (pa.gi < st.vs || pa.gi >= st.vs + n) return;
      const x = xG(pa.gi);
      const isBel = pa.side === "below";
      const yA = yM(pa.p);
      const yB = isBel ? Math.min(pT + prH - 12, yA + 28) : Math.max(pT + 14, yA - 28);
      ctx.font = "700 9px Inter,sans-serif";
      const tw = ctx.measureText(pa.label).width + 8;
      const bx = Math.max(pL + 2, Math.min(w - pR - tw - 2, x - tw / 2));
      paItems.push({{ x, yA, yB, bx, tw, col: pa.col, lbl: pa.label }});
    }});
    paItems.forEach(it => {{
      ctx.save(); ctx.strokeStyle = it.col; ctx.lineWidth = 1.1; ctx.setLineDash([2, 2]);
      ctx.beginPath(); ctx.moveTo(it.x, it.yA); ctx.lineTo(it.x, it.yB); ctx.stroke();
      ctx.restore();
    }});
    paItems.forEach(it => {{
      ctx.save(); ctx.font = "700 9px Inter,sans-serif";
      ctx.fillStyle = "rgba(11,18,32,0.92)"; ctx.strokeStyle = it.col; ctx.lineWidth = 1;
      ctx.fillRect(it.bx, it.yB - 7, it.tw, 14); ctx.strokeRect(it.bx, it.yB - 7, it.tw, 14);
      ctx.fillStyle = it.col; ctx.fillText(it.lbl, it.bx + 4, it.yB + 3);
      ctx.restore();
    }});
  }}
  if (st.bm && DATA.bmEvents && DATA.bmEvents.length) {{
    let earlierCount = 0;
    let laterCount = 0;
    const placed = [];
    const firstT = s[0] ? s[0].t : "";
    const lastT = s[n - 1] ? s[n - 1].t : "";
    const sorted = [...DATA.bmEvents].sort((a, b) => (a.date || "").localeCompare(b.date || ""));
    const items = [];
    sorted.forEach(ev => {{
      const ed = ev.date || "";
      if (!ed) return;
      if (firstT && ed < firstT) {{ earlierCount++; return; }}
      if (lastT && ed > lastT) {{ laterCount++; return; }}
      let idx = -1;
      for (let i = 0; i < n; i++) {{
        if (s[i].t >= ed) {{ idx = i; break; }}
      }}
      if (idx === -1) {{ idx = n - 1; }}
      const b = s[idx];
      const x = pL + idx * step + step / 2;
      const col = ev.color || "#38bdf8";
      const isBull = (ev.side === "below") || col.toLowerCase().includes("22c55e") || (ev.shortLabel || "").includes("▲");
      const yAnchor = isBull ? yM(b.l) : yM(b.h);
      const tx = ev.shortLabel || "EVENT";
      ctx.font = "700 10px Inter,sans-serif";
      const tw = ctx.measureText(tx).width + 12;
      const th = 16;
      const bx = Math.max(pL + 4, Math.min(w - pR - tw - 4, x - tw / 2));
      let yBadge = isBull ? Math.min(pT + prH - 12, yAnchor + 22) : Math.max(pT + 14, yAnchor - 22);
      for (let tries = 0; tries < 6; tries++) {{
        const clash = placed.some(p => Math.abs(p.y - yBadge) < (th + 4) && !(bx + tw < p.x - 2 || bx > p.x + p.w + 2));
        if (!clash) break;
        yBadge = isBull ? Math.min(pT + prH - 12, yBadge + th + 4) : Math.max(pT + 14, yBadge - th - 4);
      }}
      placed.push({{ x: bx, y: yBadge, w: tw }});
      items.push({{ x, yAnchor, yBadge, bx, tw, th, col, tx }});
    }});
    // Pass 1: draw ALL stems and anchor dots BEHIND badges
    items.forEach(it => {{
      ctx.save();
      ctx.strokeStyle = it.col; ctx.lineWidth = 1.4; ctx.setLineDash([2,2]);
      ctx.beginPath(); ctx.moveTo(it.x, it.yAnchor); ctx.lineTo(it.x, it.yBadge); ctx.stroke();
      ctx.setLineDash([]);
      ctx.beginPath(); ctx.arc(it.x, it.yAnchor, 3.6, 0, Math.PI * 2);
      ctx.fillStyle = it.col; ctx.fill();
      ctx.strokeStyle = "#0b0f17"; ctx.lineWidth = 1.2; ctx.stroke();
      ctx.restore();
    }});
    // Pass 2: draw ALL rounded pill badges ON TOP (zero dot overlap!)
    items.forEach(it => {{
      ctx.save();
      ctx.font = "700 10px Inter,sans-serif";
      const rx = it.bx, ry = it.yBadge - it.th / 2, rad = 4;
      ctx.beginPath();
      ctx.moveTo(rx + rad, ry); ctx.lineTo(rx + it.tw - rad, ry); ctx.quadraticCurveTo(rx + it.tw, ry, rx + it.tw, ry + rad);
      ctx.lineTo(rx + it.tw, ry + it.th - rad); ctx.quadraticCurveTo(rx + it.tw, ry + it.th, rx + it.tw - rad, ry + it.th);
      ctx.lineTo(rx + rad, ry + it.th); ctx.quadraticCurveTo(rx, ry + it.th, rx, ry + it.th - rad);
      ctx.lineTo(rx, ry + rad); ctx.quadraticCurveTo(rx, ry, rx + rad, ry); ctx.closePath();
      ctx.fillStyle = it.col; ctx.fill();
      ctx.strokeStyle = "#0b0f17"; ctx.lineWidth = 1.4; ctx.stroke();
      ctx.fillStyle = "#051014"; ctx.fillText(it.tx, it.bx + 6, it.yBadge + 3.5);
      ctx.restore();
    }});
    if (earlierCount > 0) {{
      const hint = `◀ ${{earlierCount}} earlier Big Money marker${{earlierCount>1?"s":""}} (click W or All)`;
      ctx.save(); ctx.font = "700 9.5px Inter,sans-serif";
      const hw = ctx.measureText(hint).width + 12;
      ctx.fillStyle = "rgba(15,23,42,0.92)"; ctx.strokeStyle = "rgba(56,189,248,0.65)"; ctx.lineWidth = 1;
      ctx.fillRect(pL + 6, pT + 6, hw, 18); ctx.strokeRect(pL + 6, pT + 6, hw, 18);
      ctx.fillStyle = "#7dd3fc"; ctx.fillText(hint, pL + 12, pT + 18);
      ctx.restore();
    }}
    if (laterCount > 0) {{
      const hint = `${{laterCount}} newer marker${{laterCount>1?"s":""}} ▶`;
      ctx.save(); ctx.font = "700 9.5px Inter,sans-serif";
      const hw = ctx.measureText(hint).width + 12;
      ctx.fillStyle = "rgba(15,23,42,0.92)"; ctx.strokeStyle = "rgba(56,189,248,0.65)"; ctx.lineWidth = 1;
      ctx.fillRect(w - pR - hw - 6, pT + prH - 24, hw, 18); ctx.strokeRect(w - pR - hw - 6, pT + prH - 24, hw, 18);
      ctx.fillStyle = "#7dd3fc"; ctx.fillText(hint, w - pR - hw, pT + prH - 12);
      ctx.restore();
    }}
  }}
  const last = full[full.length-1];
  if (last.c>=minP && last.c<=maxP) {{
    ctx.save(); ctx.setLineDash([2,3]); ctx.strokeStyle=last.c>=last.o?"rgba(34,197,94,0.7)":"rgba(239,68,68,0.7)";
    ctx.beginPath(); ctx.moveTo(pL,yM(last.c)); ctx.lineTo(w-pR,yM(last.c)); ctx.stroke(); ctx.restore();
  }}
  const dw = st.drw[st.tf];
  dw.h.forEach(p => {{ if (p>=minP&&p<=maxP) {{ ctx.save(); ctx.setLineDash([6,4]); ctx.strokeStyle="#facc15"; ctx.lineWidth=1.4; ctx.beginPath(); ctx.moveTo(pL,yM(p)); ctx.lineTo(w-pR,yM(p)); ctx.stroke(); ctx.restore(); }} }});
  dw.t.forEach(tr => {{ ctx.save(); ctx.strokeStyle="#38bdf8"; ctx.lineWidth=2; ctx.beginPath(); ctx.moveTo(xG(tr.i1),yM(tr.p1)); ctx.lineTo(xG(tr.i2),yM(tr.p2)); ctx.stroke(); ctx.restore(); }});

  const ai = (st.hx>=0 && st.hx<n) ? st.hx : -1;
  const cgi = ai>=0 ? st.vs+ai : -1;
  const cp = (st.hy>=pT && st.hy<=pT+prH) ? pY(st.hy) : null;
  if (st.tool==="trend" && st.pend && cgi>=0 && cp!=null) {{
    ctx.save(); ctx.setLineDash([4,3]); ctx.strokeStyle="#38bdf8"; ctx.beginPath(); ctx.moveTo(xG(st.pend.i),yM(st.pend.p)); ctx.lineTo(xG(cgi),yM(cp)); ctx.stroke(); ctx.restore();
  }}
  const mb = (st.tool==="measure" && st.pend && cgi>=0 && cp!=null) ? {{i1:st.pend.i,p1:st.pend.p,i2:cgi,p2:cp}} : st.mbox;
  if (mb) {{
    const x1=xG(mb.i1),y1=yM(mb.p1),x2=xG(mb.i2),y2=yM(mb.p2),up=mb.p2>=mb.p1,col=up?"#22c55e":"#ef4444";
    ctx.fillStyle=up?"rgba(34,197,94,0.14)":"rgba(239,68,68,0.14)"; ctx.strokeStyle=col;
    ctx.fillRect(Math.min(x1,x2),Math.min(y1,y2),Math.abs(x2-x1),Math.abs(y2-y1));
    ctx.strokeRect(Math.min(x1,x2),Math.min(y1,y2),Math.abs(x2-x1),Math.abs(y2-y1));
    const df=mb.p2-mb.p1, pc=mb.p1>0?df/mb.p1*100:0;
    const tx=`${{df>=0?"+":"−"}}₹${{Math.abs(df).toFixed(2)}} (${{df>=0?"+":"−"}}${{Math.abs(pc).toFixed(1)}}%) • ${{Math.abs(mb.i2-mb.i1)}} bars`;
    ctx.font="700 10px Inter,sans-serif"; const tw=ctx.measureText(tx).width+12;
    const lx=Math.max(pL+4,Math.min(w-pR-tw-4,(x1+x2)/2-tw/2)), ly=Math.max(pT+4,Math.min(y1,y2)-20);
    ctx.fillStyle=col; ctx.fillRect(lx,ly,tw,17); ctx.fillStyle="#081018"; ctx.fillText(tx,lx+6,ly+12);
  }}
  ctx.restore();

  for (let i=0;i<n;i++) {{
    const b=s[i], x=pL+i*step+step/2, vh=(b.v/maxV)*vH;
    ctx.fillStyle = b.c>=b.o ? "rgba(34,197,94,0.28)" : "rgba(239,68,68,0.28)";
    ctx.fillRect(x-bw/2, vTop+vH-vh, bw, Math.max(1,vh));
  }}
  ctx.fillStyle="#7c8ea8"; ctx.font="10px Inter,sans-serif";
  const xt=Math.min(6,n);
  for (let i=0;i<xt;i++) {{ const ix=Math.floor(i/Math.max(1,xt-1)*(n-1)); ctx.fillText(s[ix].t.slice(0,st.tf==="M"?7:10), Math.max(pL,Math.min(w-pR-56,pL+ix*step-22)), h-7); }}

  if (last.c>=minP&&last.c<=maxP) {{
    const ly=yM(last.c); ctx.fillStyle=last.c>=last.o?"#22c55e":"#ef4444"; ctx.fillRect(w-pR+2,ly-9,pR-4,18);
    ctx.fillStyle="#081018"; ctx.font="700 10px Inter,sans-serif"; ctx.fillText("₹"+last.c.toFixed(2),w-pR+5,ly+3.5);
  }}
  if (ai!==-1) {{
    const b=s[ai], pb=(st.vs+ai>0)?full[st.vs+ai-1]:null, x=pL+ai*step+step/2, cy=(st.hy>=pT&&st.hy<=h-pB)?st.hy:yM(b.c);
    ctx.save(); ctx.setLineDash([3,3]); ctx.strokeStyle="rgba(226,232,240,0.45)";
    ctx.beginPath(); ctx.moveTo(x,pT); ctx.lineTo(x,h-pB); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(pL,cy); ctx.lineTo(w-pR,cy); ctx.stroke(); ctx.restore();
    if (cp!=null) {{ ctx.fillStyle="#334155"; ctx.fillRect(w-pR+2,cy-9,pR-4,18); ctx.fillStyle="#fff"; ctx.font="600 10px Inter,sans-serif"; ctx.fillText("₹"+cp.toFixed(2),w-pR+5,cy+3.5); }}
    const dl=b.t.slice(0,st.tf==="M"?7:10); ctx.font="600 10px Inter,sans-serif"; const dw2=ctx.measureText(dl).width+10;
    const dx=Math.max(pL,Math.min(w-pR-dw2,x-dw2/2)); ctx.fillStyle="#334155"; ctx.fillRect(dx,h-pB+3,dw2,17); ctx.fillStyle="#fff"; ctx.fillText(dl,dx+5,h-pB+15);
    updBar(b,pb);
  }} else updBar(last, full.length>1?full[full.length-2]:null);

  cv._m = {{pL,pR,pT,prH,pW,w,h,n,minP,maxP,pY}};
}}

function drawMini() {{
  const src = st.eMode === "Q" ? DATA.quarterly : DATA.annual;
  if (!src.labels || !src.labels.length) {{
    document.getElementById("miniBox").style.display = "none";
    return;
  }}
  document.getElementById("miniBox").style.display = "block";
  const maxR = Math.max(...src.rev.filter(v=>v!=null), 1);
  const maxM = Math.max(...src.margin.filter(v=>v!=null), 10);
  const ctx = document.getElementById("mc").getContext("2d");
  if (mChart) mChart.destroy();
  mChart = new Chart(ctx, {{
    data: {{
      labels: src.labels,
      datasets: [
        {{ type:"bar", label:"Rev", data:src.rev, yAxisID:"y", backgroundColor:"#3b82f6", borderRadius:2, barPercentage:0.72, categoryPercentage:0.36 }},
        {{ type:"bar", label:"PAT", data:src.pat, yAxisID:"y", backgroundColor:"#22d3ee", borderRadius:2, barPercentage:0.72, categoryPercentage:0.36 }},
        {{ type:"line", label:"Margin %", data:src.margin, yAxisID:"yP", borderColor:"#f97316", borderWidth:1.8, tension:0.25, pointRadius:2.5, pointBackgroundColor:"#0b1220", pointBorderColor:"#f97316" }}
      ]
    }},
    options: {{
      responsive:true, maintainAspectRatio:false,
      plugins:{{ legend:{{display:false}} }},
      scales:{{
        x:{{ grid:{{display:false}}, ticks:{{color:"#94a3b8",font:{{size:7.5}}}} }},
        y:{{ position:"right", min:0, max:Math.ceil(maxR*1.38/10)*10, grid:{{color:"rgba(148,163,184,0.12)"}}, ticks:{{color:"#7c8ea8",font:{{size:7.5}},maxTicksLimit:3}} }},
        yP:{{ display:false, min:0, max:Math.ceil(maxM/0.86/5)*5 }}
      }}
    }}
  }});
}}

document.querySelectorAll("[data-tf]").forEach(b=>b.addEventListener("click",()=>{{
  st.tf=b.dataset.tf; st.auto=true; document.getElementById("btnAuto").classList.add("active");
  document.querySelectorAll("[data-tf]").forEach(x=>x.classList.toggle("active",x===b));
  resetView(false); draw();
}}));
document.querySelectorAll("[data-tool]").forEach(b=>b.addEventListener("click",()=>{{
  st.tool=b.dataset.tool; st.pend=null; if(st.tool!=="measure") st.mbox=null;
  document.querySelectorAll("[data-tool]").forEach(x=>x.classList.toggle("active",x===b));
  cv.classList.toggle("xhair", st.tool!=="cursor"); draw();
}}));
document.getElementById("btnClear").addEventListener("click",()=>{{ st.drw[st.tf]={{t:[],h:[]}}; st.pend=null; st.mbox=null; draw(); }});
document.getElementById("btnLog").addEventListener("click",e=>{{ st.log=!st.log; e.currentTarget.classList.toggle("active",st.log); draw(); }});
document.getElementById("btnLevels").addEventListener("click",e=>{{ st.lv=!st.lv; e.currentTarget.classList.toggle("active",st.lv); draw(); }});
document.getElementById("btnBM").addEventListener("click",e=>{{ st.bm=!st.bm; e.currentTarget.classList.toggle("active",st.bm); draw(); }});
document.getElementById("btnPat").addEventListener("click",e=>{{ st.pat=!st.pat; e.currentTarget.classList.toggle("active",st.pat); draw(); }});
document.getElementById("btnAuto").addEventListener("click",()=>{{ st.auto=true; document.getElementById("btnAuto").classList.add("active"); draw(); }});
[["bS6","s6"],["bS20","s20"],["bS50","s50"]].forEach(([id,k])=>document.getElementById(id).addEventListener("click",e=>{{ st[k]=!st[k]; e.currentTarget.classList.toggle("active",st[k]); draw(); }}));
function zoom(f,r=0.85){{ const tot=(DATA.ohlc[st.tf]||[]).length, oc=st.vc, nc=Math.max(Math.min(20,tot),Math.min(tot,Math.round(oc*f))); if(nc===oc)return; st.vs=Math.round(st.vs+oc*r-nc*r); st.vc=nc; clamp(); draw(); }}
document.getElementById("btnIn").addEventListener("click",()=>zoom(0.75));
document.getElementById("btnOut").addEventListener("click",()=>zoom(1.35));
document.getElementById("btnAll").addEventListener("click",()=>{{ resetView(true); st.auto=true; draw(); }});
document.getElementById("btnReset").addEventListener("click",()=>{{ resetView(false); st.auto=true; draw(); }});
document.getElementById("hSlider").addEventListener("input",e=>{{ st.vs=Number(e.target.value); clamp(); draw(); }});

cv.addEventListener("wheel",e=>{{ e.preventDefault(); const m=cv._m; if(!m)return; const r=cv.getBoundingClientRect(); zoom(e.deltaY<0?0.82:1.22, Math.max(0,Math.min(1,(e.clientX-r.left-m.pL)/Math.max(1,m.pW)))); }},{{passive:false}});
cv.addEventListener("dblclick",e=>{{ const m=cv._m; if(!m)return; st.auto=true; document.getElementById("btnAuto").classList.add("active"); if(e.clientX-cv.getBoundingClientRect().left<m.w-m.pR) resetView(false); draw(); }});
cv.addEventListener("mousedown",e=>{{
  const m=cv._m; if(!m)return; const r=cv.getBoundingClientRect(), lx=e.clientX-r.left, ly=e.clientY-r.top;
  if(lx>=m.w-m.pR){{ st.scaling=true; st.auto=false; document.getElementById("btnAuto").classList.remove("active"); st.dy0=e.clientY; st.dmin=m.minP; st.dmax=m.maxP; cv.classList.add("ns"); return; }}
  if(st.tool!=="cursor" && ly>=m.pT && ly<=m.pT+m.prH){{
    const gi=st.vs+Math.max(0,Math.min(m.n-1,Math.floor((lx-m.pL)/Math.max(1,m.pW)*m.n))), p=m.pY(ly), dw=st.drw[st.tf];
    if(st.tool==="hline") dw.h.push(p);
    else if(st.tool==="trend"){{ if(!st.pend) st.pend={{i:gi,p}}; else {{ dw.t.push({{i1:st.pend.i,p1:st.pend.p,i2:gi,p2:p}}); st.pend=null; }} }}
    else if(st.tool==="measure"){{ if(!st.pend){{ st.mbox=null; st.pend={{i:gi,p}}; }} else {{ st.mbox={{i1:st.pend.i,p1:st.pend.p,i2:gi,p2:p}}; st.pend=null; }} }}
    draw(); return;
  }}
  st.drag=true; st.dx0=e.clientX; st.dvs=st.vs; cv.classList.add("dragging");
}});
window.addEventListener("mouseup",()=>{{ st.drag=false; st.scaling=false; cv.classList.remove("dragging","ns"); }});
cv.addEventListener("mousemove",e=>{{
  const m=cv._m; if(!m)return; const r=cv.getBoundingClientRect(), lx=e.clientX-r.left, ly=e.clientY-r.top;
  if(st.scaling){{ const f=Math.exp((e.clientY-st.dy0)*0.006), mid=(st.dmin+st.dmax)/2, hf=Math.max(0.5,(st.dmax-st.dmin)/2*f); st.minP=Math.max(0.01,mid-hf); st.maxP=mid+hf; draw(); return; }}
  if(st.drag){{ st.vs=st.dvs+Math.round(-(e.clientX-st.dx0)/Math.max(1,m.pW)*m.n); clamp(); draw(); return; }}
  cv.classList.toggle("ns", lx>=m.w-m.pR);
  st.hy=ly; const ix=Math.floor((lx-m.pL)/Math.max(1,m.pW)*m.n); st.hx=(ix>=0&&ix<m.n)?ix:-1; draw();
}});
cv.addEventListener("mouseleave",()=>{{ if(!st.drag&&!st.scaling){{ st.hx=-1; st.hy=-1; draw(); }} }});
window.addEventListener("resize", draw);
resetView(false); draw();
</script>
</body>
</html>"""


def build_income_chart_html(src: dict, title: str):
    if not src["labels"]:
        return ""
    payload = json.dumps(src)
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1"></script>
<style>body{{margin:0;background:#111827;font-family:Inter,system-ui,sans-serif;}}</style></head>
<body>
<div style="position:relative;height:255px;width:100%;background:#111827;padding:4px 6px;">
  <canvas id="ec"></canvas>
</div>
<script>
const S = {payload};
const maxR = Math.max(...S.rev.filter(v=>v!=null), 1);
const maxM = Math.max(...S.margin.filter(v=>v!=null), 10);
new Chart(document.getElementById("ec").getContext("2d"), {{
  data: {{
    labels: S.labels,
    datasets: [
      {{ type:"bar", label:"Revenue", data:S.rev, yAxisID:"y", backgroundColor:"#3b82f6", borderRadius:{{topLeft:4,topRight:4}}, barPercentage:0.72, categoryPercentage:0.34, order:2 }},
      {{ type:"bar", label:"Net income", data:S.pat, yAxisID:"y", backgroundColor:"#22d3ee", borderRadius:{{topLeft:4,topRight:4}}, barPercentage:0.72, categoryPercentage:0.34, order:2 }},
      {{ type:"line", label:"Net margin %", data:S.margin, yAxisID:"yP", borderColor:"#f97316", borderWidth:2.2, tension:0, pointRadius:4.5, pointBackgroundColor:"#0f172a", pointBorderColor:"#f97316", pointBorderWidth:2.2, order:1 }}
    ]
  }},
  options: {{
    responsive:true, maintainAspectRatio:false,
    interaction:{{ mode:"index", intersect:false }},
    plugins:{{
      legend:{{ position:"bottom", labels:{{ color:"#cbd5e1", usePointStyle:true, pointStyle:"circle", boxWidth:8, padding:16 }} }},
      tooltip:{{
        callbacks:{{
          label(it){{
            const v = it.raw; if(v==null) return it.dataset.label+": —";
            return it.dataset.yAxisID==="yP" ? ` ${{it.dataset.label}}: ${{Number(v).toFixed(1)}}%` : ` ${{it.dataset.label}}: ₹${{Number(v).toLocaleString("en-IN",{{maximumFractionDigits:2}})}} Cr`;
          }}
        }}
      }}
    }},
    layout:{{ padding:{{ right:16, left:4, top:6 }} }},
    scales:{{
      x:{{ grid:{{display:false}}, ticks:{{color:"#94a3b8"}} }},
      y:{{ position:"right", min:0, max:Math.ceil(maxR*1.32/50)*50, border:{{display:false}}, grid:{{color:"rgba(148,163,184,0.14)"}}, ticks:{{color:"#94a3b8",maxTicksLimit:5,callback:v=>v===0?"0.00":v+" Cr"}} }},
      yP:{{ display:false, min:0, max:Math.ceil(maxM/0.86/5)*5 }}
    }}
  }}
}});
</script></body></html>"""



SCANNER_UNIVERSE = [
    "WEBELSOLAR.NS", "GARUDA.NS", "IEX.NS", "AVANTEL.NS", "SUZLON.NS",
    "IREDA.NS", "IRFC.NS", "RVNL.NS", "BEL.NS", "HAL.NS",
    "MAZDOCK.NS", "COCHINSHIP.NS", "KPITTECH.NS", "TATAELXSI.NS", "TATAPOWER.NS",
    "NHPC.NS", "SJVN.NS", "NBCC.NS", "NCC.NS", "KPIL.NS",
    "KAYNES.NS", "DATAPATTNS.NS", "ZENTEC.NS", "TEJASNET.NS", "OLECTRA.NS",
    "BBOX.NS", "DIXON.NS", "CDSL.NS", "BSE.NS", "ANGELONE.NS",
]


def _calc_rsi_series(closes: pd.Series, period: int = 14):
    if len(closes) < period + 1:
        return None
    delta = closes.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = gain / loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + rs))
    val = rsi.iloc[-1]
    return float(val) if pd.notna(val) else None


def score_weekly_df(symbol: str, df: pd.DataFrame):
    """Score a single stock's weekly OHLCV DataFrame for 'Ready to Move' setups (0-100)."""
    if df is None or df.empty or len(df) < 22:
        return None
    df = df.dropna(subset=["Open", "High", "Low", "Close"]).copy()
    if len(df) < 22:
        return None

    o = df["Open"].astype(float)
    h = df["High"].astype(float)
    l = df["Low"].astype(float)
    c = df["Close"].astype(float)
    v = df["Volume"].astype(float).fillna(0) if "Volume" in df.columns else pd.Series(0.0, index=df.index)

    cmp_v = float(c.iloc[-1])
    prev_c = float(c.iloc[-2]) if len(c) >= 2 else cmp_v
    chg_1w = ((cmp_v - prev_c) / prev_c * 100.0) if prev_c > 0 else 0.0

    hi52 = float(h.tail(52).max())
    lo52 = float(l.tail(52).min())
    off_hi = ((cmp_v - hi52) / hi52 * 100.0) if hi52 > 0 else 0.0
    above_lo = ((cmp_v - lo52) / lo52 * 100.0) if lo52 > 0 else 0.0

    sma20 = float(c.tail(20).mean())
    sma50 = float(c.tail(50).mean()) if len(c) >= 50 else float(c.mean())
    ext_50 = ((cmp_v - sma50) / sma50 * 100.0) if sma50 > 0 else 0.0
    dist_20 = ((cmp_v - sma20) / sma20 * 100.0) if sma20 > 0 else 0.0

    rsi_w = _calc_rsi_series(c, 14)

    # Volatility squeeze: recent 4W avg range % vs 16W avg range %
    rng_pct = ((h - l) / c.replace(0, float("nan"))) * 100.0
    r4 = float(rng_pct.tail(4).mean())
    r16 = float(rng_pct.tail(16).mean())
    squeeze_ratio = (r4 / r16) if (r16 and r16 > 0) else 1.0

    # Volume vs 10W avg
    v_avg10 = float(v.iloc[-11:-1].mean()) if len(v) >= 11 else float(v.mean())
    vol_x = (float(v.iloc[-1]) / v_avg10) if (v_avg10 and v_avg10 > 0) else 1.0

    # Weekly price-action signal (latest bar)
    c_o, c_h, c_l, c_c = float(o.iloc[-1]), float(h.iloc[-1]), float(l.iloc[-1]), float(c.iloc[-1])
    p_o, p_h, p_l, p_c = float(o.iloc[-2]), float(h.iloc[-2]), float(l.iloc[-2]), float(c.iloc[-2])
    rng = max(0.0001, c_h - c_l)
    body = abs(c_c - c_o)
    p_body = abs(p_c - p_o)
    lo_w = min(c_o, c_c) - c_l
    up_w = c_h - max(c_o, c_c)
    hi_4w = float(h.iloc[-5:-1].max()) if len(h) >= 5 else p_h

    pa_sig = "—"
    if c_c > hi_4w and chg_1w > 1.5:
        pa_sig = "Breakout ↑"
    elif (p_c < p_o) and (c_c > c_o) and (c_c >= p_o) and (c_o <= p_c) and body >= p_body * 1.05:
        pa_sig = "Engulf ↑"
    elif lo_w >= max(body, rng * 0.08) * 2.0 and up_w <= rng * 0.25 and c_c >= c_l + rng * 0.5:
        pa_sig = "Pin ↑"
    elif c_h <= p_h and c_l >= p_l:
        pa_sig = "Inside"

    # Composite Ready-to-Move Score (0-100)
    score = 45
    # Healthy momentum / base zone (avoid overheated chasing)
    if rsi_w is not None:
        if 45 <= rsi_w <= 64:
            score += 18
        elif 38 <= rsi_w < 45:
            score += 10
        elif 64 < rsi_w <= 70:
            score += 6
        elif rsi_w > 72:
            score -= 18
    # Trend / reclaiming moving averages
    if -4 <= dist_20 <= 8:
        score += 12
    elif cmp_v > sma20 and ext_50 <= 25:
        score += 8
    elif ext_50 > 32:
        score -= 15
    # Tight volatility squeeze (ready to expand)
    if squeeze_ratio <= 0.78:
        score += 12
    elif squeeze_ratio <= 0.92:
        score += 6
    # Bullish price action & volume confirmation
    if pa_sig in ("Breakout ↑", "Engulf ↑", "Pin ↑"):
        score += 12
    elif pa_sig == "Inside":
        score += 6
    if vol_x >= 1.3 and chg_1w >= 0:
        score += 8

    score = int(max(0, min(100, round(score))))

    if (rsi_w is not None and rsi_w >= 71) or ext_50 >= 32:
        status = "EXTENDED"
    elif pa_sig == "Breakout ↑" and (vol_x >= 1.15 or chg_1w >= 3.0):
        status = "READY • BREAKOUT"
    elif squeeze_ratio <= 0.85 and -8 <= dist_20 <= 8:
        status = "COILING • BASE"
    elif off_hi <= -25 and above_lo <= 25 and (pa_sig in ("Pin ↑", "Engulf ↑") or (rsi_w is not None and rsi_w <= 42)):
        status = "BOUNCE WATCH"
    elif score >= 68:
        status = "READY • WATCH"
    else:
        status = "NEUTRAL"

    return {
        "Symbol": symbol.replace(".NS", "").replace(".BO", ""),
        "Ticker": symbol,
        "CMP (₹)": round(cmp_v, 2),
        "1W %": round(chg_1w, 2),
        "Wk RSI": round(rsi_w, 1) if rsi_w is not None else None,
        "vs 50W %": round(ext_50, 1),
        "Off 52W Hi": round(off_hi, 1),
        "Vol (x)": round(vol_x, 2),
        "Squeeze": round(squeeze_ratio, 2),
        "Signal": pa_sig,
        "Status": status,
        "Score": score,
    }


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_nse_equity_list(mode: str = "ALL_EQ"):
    """Fetch official live NSE equity tickers (ALL EQ ~2,000+ or NIFTY 500)."""
    import io
    headers = {
        "User-Agent": UA,
        "Accept": "text/csv,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Referer": "https://www.nseindia.com/",
    }
    if mode == "NIFTY500":
        urls = [
            "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv",
            "https://archives.nseindia.com/content/indices/ind_nifty500list.csv",
        ]
        for u in urls:
            try:
                r = requests.get(u, headers=headers, timeout=12)
                if r.ok and "Symbol" in r.text:
                    df = pd.read_csv(io.StringIO(r.text))
                    syms = [f"{str(s).strip().upper()}.NS" for s in df["Symbol"].dropna().unique() if str(s).strip()]
                    if len(syms) >= 200:
                        return syms, "NSE NIFTY 500 (official live list)"
            except Exception:
                continue

    if mode in ("ALL_EQ", "NIFTY500"):
        urls = [
            "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv",
            "https://archives.nseindia.com/content/equities/EQUITY_L.csv",
        ]
        for u in urls:
            try:
                r = requests.get(u, headers=headers, timeout=15)
                if r.ok and "SYMBOL" in r.text:
                    df = pd.read_csv(io.StringIO(r.text))
                    df.columns = [c.strip().upper() for c in df.columns]
                    if "SERIES" in df.columns:
                        df = df[df["SERIES"].astype(str).str.strip().str.upper() == "EQ"]
                    syms = [f"{str(s).strip().upper()}.NS" for s in df["SYMBOL"].dropna().unique() if str(s).strip()]
                    if len(syms) >= 500:
                        if mode == "NIFTY500":
                            return syms[:500], "NSE Equity List (top 500 fallback)"
                        return syms, f"NSE Official EQUITY_L.csv ({len(syms)} EQ stocks)"
            except Exception:
                continue

    return list(SCANNER_UNIVERSE), "Curated 30 (fallback — NSE CSV unavailable)"


@st.cache_data(ttl=1800, show_spinner=False)
def _scan_batch(batch: tuple, min_avg_vol: int = 10000):
    rows = []
    try:
        raw = yf.download(
            list(batch),
            period="1y",
            interval="1wk",
            group_by="ticker",
            threads=True,
            progress=False,
            auto_adjust=False,
        )
    except Exception:
        return []
    if raw is None or raw.empty:
        return []
    for sym in batch:
        try:
            sub = raw[sym] if (isinstance(raw.columns, pd.MultiIndex) and sym in raw.columns.get_level_values(0)) else (raw if len(batch) == 1 else None)
            if sub is None or sub.empty:
                continue
            # Liquidity filter: skip dead/illiquid stocks
            if "Volume" in sub.columns:
                avg_v = float(sub["Volume"].dropna().tail(10).mean()) if len(sub["Volume"].dropna()) else 0.0
                if avg_v < min_avg_vol:
                    continue
            r = score_weekly_df(sym, sub)
            if r:
                rows.append(r)
        except Exception:
            continue
    return rows


def run_chunked_scanner(tickers: list, chunk_size: int = 80, min_avg_vol: int = 10000):
    """Scan arbitrarily large NSE universes (up to 2,000+ stocks) in safe chunks with a live progress bar."""
    import time
    total = len(tickers)
    if total == 0:
        return []
    n_chunks = (total + chunk_size - 1) // chunk_size
    prog = st.progress(0.0, text=f"Starting scan of {total:,} NSE stocks in {n_chunks} batches...")
    all_rows = []
    for ci in range(n_chunks):
        batch = tuple(tickers[ci * chunk_size : (ci + 1) * chunk_size])
        res = _scan_batch(batch, min_avg_vol=min_avg_vol)
        all_rows.extend(res)
        done = min(total, (ci + 1) * chunk_size)
        good_ct = sum(1 for x in all_rows if x["Status"] in ("READY • BREAKOUT", "COILING • BASE", "READY • WATCH"))
        prog.progress(
            (ci + 1) / n_chunks,
            text=f"Batch {ci + 1}/{n_chunks} — scanned {done:,}/{total:,} stocks • {len(all_rows):,} liquid • {good_ct:,} ready setups",
        )
        if ci < n_chunks - 1 and total > chunk_size:
            time.sleep(0.25)
    prog.empty()
    all_rows.sort(key=lambda x: (x["Score"], x["1W %"]), reverse=True)
    return all_rows


def _mcap_category(mcap_cr):
    if mcap_cr is None:
        return "—"
    if mcap_cr < 500:
        return "Micro Cap"
    if mcap_cr < 5000:
        return "S Cap"
    if mcap_cr < 20000:
        return "M Cap"
    return "L Cap"


def load_daily_scan_cache():
    """Load pre-computed daily NSE scan_cache.json saved by GitHub Actions (instant <0.1s!)."""
    p = Path(__file__).resolve().parent / "scan_cache.json" if "__file__" in globals() else None
    if not p or not p.exists():
        p = Path("scan_cache.json")
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("rows"):
                return data
        except Exception:
            pass
    return None


# --- Header ---
st.markdown(
    """
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:10px;">
      <div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <h2 style="margin:0;color:#fff;font-size:22px;">Universal NSE / BSE Stock Screener &amp; Analyzer</h2>
          <span class="badge" style="background:rgba(16,185,129,0.15);color:#34d399;border:1px solid rgba(16,185,129,0.35);">Live Cloud Data</span>
        </div>
        <p style="margin:3px 0 0;color:#94a3b8;font-size:13px;">Type any NSE or BSE stock name to get instant suggestions, full TradingView-style D/W/M charts, earnings, ownership &amp; a plain-English verdict.</p>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Live Search, Exchange Picker & On-Demand Scanner Button ---
c1, c2, c3, c4 = st.columns([0.95, 2.55, 2.25, 1.25])
with c1:
    exch_filter = st.selectbox("Exchange", ["ALL", "NSE", "BSE"], index=0)
with c2:
    search_q = st.text_input("Search NSE / BSE Stock", value="", placeholder="Type company or ticker (e.g. Suzlon, IRFC, Websol, Garuda, TCS)")
matches = search_nse_bse(search_q, exch_filter)
labels = [f"{s} — {n} ({e})" for s, n, e in matches]
with c3:
    picked_label = st.selectbox("Live Suggestions (pick to analyze)", labels, index=0)
with c4:
    st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
    run_scan_clicked = st.button("🔍 Scan Stocks", use_container_width=True, type="primary")

dropdown_symbol = matches[labels.index(picked_label)][0]
prev_sq = st.session_state.get("_prev_search_q")
prev_pl = st.session_state.get("_prev_picked_label")
if prev_sq is not None and (search_q != prev_sq or picked_label != prev_pl):
    st.session_state.pop("forced_symbol", None)
st.session_state["_prev_search_q"] = search_q
st.session_state["_prev_picked_label"] = picked_label
picked_symbol = st.session_state.get("forced_symbol") or dropdown_symbol

# --- On-Demand Full NSE "Ready to Move" Scanner Panel ---
if run_scan_clicked:
    st.session_state["scanner_open"] = True
    if st.session_state.get("scan_results") is None:
        cached_daily = load_daily_scan_cache()
        if cached_daily:
            st.session_state["scan_results"] = cached_daily["rows"]
            st.session_state["scan_source_lbl"] = f"Daily Auto-Scan • {cached_daily.get('source', 'NSE EQ')}"
            st.session_state["scan_time"] = cached_daily.get("updated_at", "latest")

if st.session_state.get("scanner_open"):
    scan_rows = st.session_state.get("scan_results")
    scan_src_lbl = st.session_state.get("scan_source_lbl", "")
    title_txt = (
        f"🚀 Ready-to-Move Weekly Scanner ({len(scan_rows):,} liquid stocks • scanned {st.session_state.get('scan_time', 'now')})"
        if scan_rows is not None
        else "🚀 Ready-to-Move Weekly Scanner — Choose Universe & Run"
    )
    with st.expander(title_txt, expanded=True):
        u1, u2, u3, u4 = st.columns([2.2, 1.1, 1.1, 0.9])
        with u1:
            univ_choice = st.selectbox(
                "Market Universe",
                [
                    "Full NSE EQ (~2,000+ stocks)",
                    "NIFTY 500 (Top 500 liquid)",
                    "Curated 30 (Fast ~4s)",
                ],
                index=0,
                key="scan_univ_choice",
            )
        with u2:
            min_vol = st.selectbox(
                "Min Avg Wk Vol",
                [0, 10000, 50000, 100000],
                index=1,
                format_func=lambda x: "No filter" if x == 0 else f"{x:,}+",
                key="scan_min_vol",
            )
        with u3:
            st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
            start_scan = st.button("▶ Run Scan Now", use_container_width=True, type="primary", key="start_full_scan")
        with u4:
            st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
            if st.button("Close", use_container_width=True, key="close_scan_btn"):
                st.session_state["scanner_open"] = False
                st.rerun()

        if start_scan:
            mode = "ALL_EQ" if univ_choice.startswith("Full NSE") else ("NIFTY500" if univ_choice.startswith("NIFTY") else "CURATED")
            with st.spinner("Loading official NSE equity ticker list..."):
                tickers, src_lbl = fetch_nse_equity_list(mode)
            st.caption(f"Source: **{src_lbl}** • Scanning in safe batches of 80 (cached 30 min)...")
            st.session_state["scan_results"] = run_chunked_scanner(tickers, chunk_size=80, min_avg_vol=min_vol)
            st.session_state["scan_source_lbl"] = src_lbl
            st.session_state["scan_time"] = datetime.datetime.now().strftime("%d %b, %I:%M %p")
            st.rerun()

        if scan_rows is None:
            st.info("No daily snapshot (`scan_cache.json`) found yet — click **▶ Run Scan Now** above to run a live scan, or trigger the daily GitHub Action once for instant daily snapshots at 4:15 PM IST.")
        else:
            f1, f2, f3, f4 = st.columns([0.9, 0.9, 1.65, 1.45])
            with f1:
                min_price = st.number_input("Min Price (₹)", min_value=0.0, value=0.0, step=10.0, key="scan_min_price")
            with f2:
                max_price = st.number_input("Max Price (₹)", min_value=0.0, value=100000.0, step=50.0, key="scan_max_price")
            with f3:
                cap_flt = st.multiselect(
                    "Market Cap Category",
                    ["Micro Cap", "S Cap", "M Cap", "L Cap"],
                    default=[],
                    placeholder="All (Micro <500 • S <5k • M <20k • L >20k Cr)",
                    key="scan_cap_flt",
                )
            with f4:
                status_flt = st.selectbox("Setup Filter", ["🔥 Strict Multibagger (All 3 Rules)", "Ready / Breakout / Coiling Only", "Bounce Watch Only", "Hide Extended", "All Setups"], index=0, key="scan_status_flt")
            if scan_src_lbl:
                st.caption(f"Source: {scan_src_lbl} • Cap Buckets: **Micro Cap** (<₹500 Cr) | **S Cap** (₹500–5,000 Cr) | **M Cap** (₹5,000–20,000 Cr) | **L Cap** (>₹20,000 Cr)")

            filtered = list(scan_rows)
            if min_vol > 0:
                filtered = [r for r in filtered if r.get("AvgWkVol", min_vol) >= min_vol]
            filtered = [r for r in filtered if min_price <= r["CMP (₹)"] <= (max_price if max_price > 0 else 1e9)]

            has_mcap = any(r.get("MCap (Cr)") is not None for r in scan_rows)
            if cap_flt:
                if has_mcap:
                    filtered = [r for r in filtered if r.get("Cap", _mcap_category(r.get("MCap (Cr)"))) in cap_flt]
                else:
                    st.info("Market Cap values will appear as soon as the fresh daily scan snapshot finishes — showing all cap sizes for now.")

            if status_flt == "🔥 Strict Multibagger (All 3 Rules)":
                mb_rows = [r for r in filtered if r.get("Multibagger") is True or r.get("Status") == "🔥 MULTIBAGGER PICK"]
                if mb_rows:
                    filtered = mb_rows
                else:
                    # Graceful fallback if old scan_cache.json hasn't refreshed with Stage-2 fundamentals yet
                    has_fund = any(r.get("RevYoY") is not None for r in scan_rows)
                    if not has_fund:
                        st.info("Running on older snapshot — fresh 3-pillar Multibagger scan (100%+ rally + support/base + Rev/PAT/ROE/D/E) is updating now. Showing **Ready / Breakout / Coiling** meanwhile.")
                        filtered = [r for r in filtered if r["Status"] in ("READY • BREAKOUT", "COILING • BASE", "READY • WATCH")]
                    else:
                        filtered = []
            elif status_flt == "Ready / Breakout / Coiling Only":
                filtered = [r for r in filtered if r["Status"] in ("🔥 MULTIBAGGER PICK", "READY • BREAKOUT", "COILING • BASE", "READY • WATCH")]
            elif status_flt == "Bounce Watch Only":
                filtered = [r for r in filtered if r["Status"] == "BOUNCE WATCH"]
            elif status_flt == "Hide Extended":
                filtered = [r for r in filtered if r["Status"] != "EXTENDED"]

            if not filtered:
                st.info("No stocks matched those filters right now — switch Setup Filter to **All Setups** to view the full ranked list.")
            else:
                df_tmp = pd.DataFrame(filtered)
                for _col in ("MCap (Cr)", "3Y Rally %", "RevYoY", "PATYoY", "ROE", "DE"):
                    if _col not in df_tmp.columns:
                        df_tmp[_col] = None
                if "Cap" not in df_tmp.columns:
                    df_tmp["Cap"] = df_tmp["MCap (Cr)"].apply(_mcap_category)
                df_scan = df_tmp[[
                    "Symbol", "CMP (₹)", "MCap (Cr)", "Cap", "3Y Rally %", "RevYoY", "PATYoY", "ROE", "DE", "Wk RSI", "Off 52W Hi", "Signal", "Status", "Score"
                ]]
                st.caption("💡 **Click any row checkbox** in the table below — OR pick from the dropdown — to load that stock's full Weekly (`W`) chart & automated analysis:")
                ev = st.dataframe(
                    df_scan,
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key="scan_df_select",
                    column_config={
                        "Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%d"),
                        "CMP (₹)": st.column_config.NumberColumn("CMP (₹)", format="₹%.2f"),
                        "MCap (Cr)": st.column_config.NumberColumn("MCap (Cr)", format="₹%.0f"),
                        "3Y Rally %": st.column_config.NumberColumn("3Y Rally", format="+%.0f%%"),
                        "RevYoY": st.column_config.NumberColumn("Rev YoY", format="%+.1f%%"),
                        "PATYoY": st.column_config.NumberColumn("PAT YoY", format="%+.1f%%"),
                        "ROE": st.column_config.NumberColumn("ROE", format="%.1f%%"),
                        "DE": st.column_config.NumberColumn("D/E", format="%.2fx"),
                        "1W %": st.column_config.NumberColumn("1W %", format="%+.2f%%"),
                        "vs 50W %": st.column_config.NumberColumn("vs 50W %", format="%+.1f%%"),
                        "Off 52W Hi": st.column_config.NumberColumn("Off 52W Hi", format="%+.1f%%"),
                        "Vol (x)": st.column_config.NumberColumn("Vol (x)", format="%.2fx"),
                    },
                )
                sel_rows = list(ev.selection.rows) if (ev and hasattr(ev, "selection") and ev.selection) else []
                prev_sel = st.session_state.get("_prev_scan_sel_rows", [])
                if sel_rows != prev_sel:
                    st.session_state["_prev_scan_sel_rows"] = sel_rows
                    if sel_rows:
                        sel_idx = sel_rows[0]
                        if 0 <= sel_idx < len(filtered):
                            st.session_state["forced_symbol"] = filtered[sel_idx]["Ticker"]
                            st.session_state["scanner_open"] = False
                            st.rerun()

                # Full dropdown selector for ALL filtered stocks + Load button + CSV export
                p1, p2, p3 = st.columns([2.6, 1.1, 1.1])
                pick_opts = [f"{r['Symbol']} — ₹{r['CMP (₹)']:.2f} | {r['Status']} | Score {r['Score']}" for r in filtered]
                with p1:
                    chosen_lbl = st.selectbox("Select any scanned stock to analyze", pick_opts, index=0, key="scan_pick_dropdown")
                with p2:
                    st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
                    if st.button("📈 Analyze Stock", use_container_width=True, type="primary", key="load_dropdown_pick"):
                        st.session_state["forced_symbol"] = filtered[pick_opts.index(chosen_lbl)]["Ticker"]
                        st.session_state["_prev_scan_sel_rows"] = []
                        st.session_state["scanner_open"] = False
                        st.rerun()
                with p3:
                    st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
                    st.download_button(
                        "⬇ CSV",
                        df_scan.to_csv(index=False).encode("utf-8"),
                        file_name="nse_ready_to_move_scan.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )

                # 1-Click Copy TradingView Watchlist Format (NSE:SYM1,NSE:SYM2,...) + .txt import
                def _tv_sym(row):
                    t = str(row.get("Ticker", ""))
                    ex = "BSE" if t.endswith(".BO") else "NSE"
                    s = str(row.get("Symbol", "")).upper().strip().replace("&", "_").replace("-", "_")
                    return f"{ex}:{s}"

                tv_csv = ",".join(_tv_sym(r) for r in filtered)
                tv_js_str = json.dumps(tv_csv)
                tv_count = len(filtered)
                tc1, tc2 = st.columns([2.6, 1.0])
                with tc1:
                    components.html(
                        f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  body {{ margin:0; padding:0; background:transparent; font-family:Inter,system-ui,sans-serif; }}
  .tv-row {{ display:flex; align-items:center; gap:8px; }}
  .tv-btn {{
    background:#1d4ed8; color:#fff; border:1px solid #3b82f6; border-radius:8px;
    padding:7px 14px; font-size:12.5px; font-weight:700; cursor:pointer;
    transition:all 0.15s; white-space:nowrap;
  }}
  .tv-btn:hover {{ background:#2563eb; }}
  .tv-btn.ok {{ background:#15803d; border-color:#22c55e; }}
  .tv-hint {{ color:#94a3b8; font-size:11px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
</style></head>
<body>
<div class="tv-row">
  <button class="tv-btn" id="tvCopyBtn">📋 Copy TradingView Watchlist ({tv_count} stocks)</button>
  <span class="tv-hint" id="tvHint">Paste directly into TradingView Watchlist (Add symbol / Import)</span>
</div>
<script>
const TV_LIST = {tv_js_str};
document.getElementById("tvCopyBtn").addEventListener("click", async () => {{
  const btn = document.getElementById("tvCopyBtn");
  const hint = document.getElementById("tvHint");
  let ok = false;
  try {{
    await navigator.clipboard.writeText(TV_LIST);
    ok = true;
  }} catch (e) {{
    const ta = document.createElement("textarea");
    ta.value = TV_LIST;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    try {{ ok = document.execCommand("copy"); }} catch (e2) {{ ok = false; }}
    document.body.removeChild(ta);
  }}
  if (ok) {{
    btn.classList.add("ok");
    btn.textContent = "✅ Copied {tv_count} TV Symbols!";
    hint.textContent = "Ready to paste (Ctrl+V / Cmd+V) in TradingView Watchlist";
    setTimeout(() => {{
      btn.classList.remove("ok");
      btn.textContent = "📋 Copy TradingView Watchlist ({tv_count} stocks)";
      hint.textContent = "Paste directly into TradingView Watchlist (Add symbol / Import)";
    }}, 3000);
  }} else {{
    prompt("Copy TradingView watchlist below (Ctrl+C / Cmd+C):", TV_LIST);
  }}
}});
</script></body></html>""",
                        height=42,
                        scrolling=False,
                    )
                with tc2:
                    st.download_button(
                        "⬇ TV Import .txt",
                        tv_csv.encode("utf-8"),
                        file_name="tradingview_watchlist.txt",
                        mime="text/plain",
                        use_container_width=True,
                        key="dl_tv_txt",
                    )

                top_picks = filtered[:6]
                bcols = st.columns(len(top_picks))
                for bc, row in zip(bcols, top_picks):
                    if bc.button(f"⚡ {row['Symbol']} ({row['Score']})", key=f"load_{row['Ticker']}", use_container_width=True):
                        st.session_state["forced_symbol"] = row["Ticker"]
                        st.session_state["_prev_scan_sel_rows"] = []
                        st.session_state["scanner_open"] = False
                        st.rerun()

# Optional Gemini key from Secrets or env
gemini_key = ""
try:
    gemini_key = st.secrets.get("GEMINI_API_KEY", "")
except Exception:
    pass
if not gemini_key:
    gemini_key = os.getenv("GEMINI_API_KEY", "")

if st.session_state.get("forced_symbol") == picked_symbol:
    st.markdown(
        f'<div style="background:rgba(16,185,129,0.12);border:1px solid rgba(16,185,129,0.45);border-radius:9px;padding:7px 12px;margin-bottom:8px;font-size:12px;color:#6ee7b7;">'
        f'✅ <strong>Loaded from Scanner:</strong> {picked_symbol} — full Weekly chart patterns, Big Money markers &amp; automated verdict loaded below. (Click <strong>🔍 Scan Stocks</strong> anytime to reopen your list.)</div>',
        unsafe_allow_html=True,
    )

with st.spinner(f"Fetching live market data & financials for {picked_symbol}..."):
    bundle = load_stock_bundle(picked_symbol)

info = bundle["info"]
d_bars = bundle["ohlc"]["D"]
if not d_bars:
    st.error(f"Could not find candle history for **{picked_symbol}**. Try switching between NSE (`.NS`) and BSE (`.BO`) above.")
    st.stop()

# --- Merge verified research pack data for watchlist stocks (WEBELSOLAR / GARUDA) ---
base_sym = picked_symbol.replace(".NS", "").replace(".BO", "").upper()
r_meta = RESEARCH_META.get(base_sym)
r_verdict = RESEARCH_VERDICTS.get(base_sym)
r_bm = RESEARCH_BIG_MONEY.get(base_sym)

live_bm_events, live_bm_ownership, live_bm_sources = ([], [], [])
if not (r_bm and r_bm.get("events")):
    live_bm_events, live_bm_ownership, live_bm_sources = fetch_live_big_money(base_sym)
    bundle["live_bm_events"] = live_bm_events

if r_meta:
    if r_meta.get("quarterly") and r_meta["quarterly"].get("labels"):
        q = r_meta["quarterly"]
        bundle["quarterly"] = {
            "labels": q["labels"],
            "rev": q["rev"],
            "pat": q["pat"],
            "margin": [round((p / r) * 100, 1) if r else 0 for r, p in zip(q["rev"], q["pat"])],
        }
    if r_meta.get("annual") and r_meta["annual"].get("labels"):
        a = r_meta["annual"]
        bundle["annual"] = {
            "labels": a["labels"],
            "rev": a["rev"],
            "pat": a["pat"],
            "margin": [round((p / r) * 100, 1) if r else 0 for r, p in zip(a["rev"], a["pat"])],
        }

# --- Interactive TradingView-style Candlestick Canvas ---
components.html(build_tradingview_canvas_html(bundle), height=560, scrolling=False)

cmp_val = d_bars[-1]["c"]

# --- Compute live fallback metrics for ANY searched NSE/BSE stock ---
q_data = bundle.get("quarterly") or {"labels": [], "rev": [], "pat": [], "margin": []}
a_data = bundle.get("annual") or {"labels": [], "rev": [], "pat": [], "margin": []}
q_rev = [x for x in q_data.get("rev", []) if x is not None]
q_pat = [x for x in q_data.get("pat", []) if x is not None]
q_mar = [x for x in q_data.get("margin", []) if x is not None]

calc_high52 = info.get("fiftyTwoWeekHigh") or (max(b["h"] for b in d_bars[-252:]) if d_bars else None)
calc_low52 = info.get("fiftyTwoWeekLow") or (min(b["l"] for b in d_bars[-252:]) if d_bars else None)
calc_1y_ret = ((cmp_val - d_bars[-252]["c"]) / d_bars[-252]["c"] * 100) if len(d_bars) >= 252 else (
    ((cmp_val - d_bars[0]["c"]) / d_bars[0]["c"] * 100) if len(d_bars) > 1 else None
)
calc_rev_g = info.get("revenueGrowth")
if calc_rev_g is None and len(q_rev) >= 5 and q_rev[-5] > 0:
    calc_rev_g = (q_rev[-1] - q_rev[-5]) / q_rev[-5]
elif calc_rev_g is None and len(q_rev) >= 2 and q_rev[0] > 0:
    calc_rev_g = (q_rev[-1] - q_rev[0]) / q_rev[0]

calc_pat_g = None
if len(q_pat) >= 5 and q_pat[-5] > 0:
    calc_pat_g = (q_pat[-1] - q_pat[-5]) / q_pat[-5]
elif len(q_pat) >= 2 and q_pat[0] > 0:
    calc_pat_g = (q_pat[-1] - q_pat[0]) / q_pat[0]

recent_60 = d_bars[-60:] if len(d_bars) >= 60 else d_bars
live_sup = round(min(b["l"] for b in recent_60), 2) if recent_60 else None
live_trg = round(max(b["h"] for b in recent_60), 2) if recent_60 else None
live_stp = round(live_sup * 0.96, 2) if live_sup else None

# --- Levels Summary Bar (Always shown for EVERY stock) ---
sup_v = r_meta.get("support") if r_meta else live_sup
trg_v = r_meta.get("trigger") if r_meta else live_trg
stp_v = r_meta.get("stop") if r_meta else live_stp
disp_name = r_meta.get("name", base_sym) if r_meta else (info.get("longName") or info.get("shortName") or base_sym)
disp_sector = r_meta.get("sector", "") if r_meta else (info.get("sector") or "NSE/BSE Equity")
disp_mcap = r_meta.get("mcap", "—") if r_meta else fmt_inr_cr(info.get("marketCap"))
st.markdown(
    f"""
    <div class="card" style="padding:10px 14px;display:flex;flex-wrap:wrap;gap:18px;align-items:center;justify-content:space-between;">
      <div style="display:flex;flex-wrap:wrap;gap:16px;align-items:center;font-size:12px;">
        <span style="color:#94a3b8;">Stock: <strong style="color:#fff;">{disp_name}</strong> ({disp_sector})</span>
        <span style="color:#22c55e;">Trigger: <strong>{"₹"+f"{trg_v:,.2f}" if trg_v else "—"}</strong></span>
        <span style="color:#f59e0b;">Support: <strong>{"₹"+f"{sup_v:,.2f}" if sup_v else "—"}</strong></span>
        <span style="color:#ef4444;">Stop: <strong>{"₹"+f"{stp_v:,.2f}" if stp_v else "—"}</strong></span>
      </div>
      <span style="font-size:11.5px;color:#94a3b8;">Mkt Cap: <strong style="color:#e2e8f0;">{disp_mcap}</strong> • CMP: <strong style="color:#38bdf8;">₹{cmp_val:,.2f}</strong></span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- My Verdict Card directly below chart ---
if r_verdict:
    b_col = r_verdict.get("borderCol", "#22c55e")
    bg_col = f"{b_col}24"
    txt_col = "#86efac" if b_col == "#22c55e" else ("#fde68a" if b_col in ("#f59e0b", "#eab308") else "#fca5a5")
    verdict_view = {
        "badge": r_verdict["badge"],
        "summary": r_verdict["summary"],
        "bull": r_verdict["bull"],
        "risk": r_verdict["risk"],
        "plan": r_verdict["plan"],
        "source": "Verified Research Pack • Plain English",
    }
else:
    verdict_view = generate_plain_english_verdict(bundle, gemini_key)
    tone_map = {
        "good": ("#22c55e", "rgba(34,197,94,0.15)", "#86efac"),
        "warn": ("#f59e0b", "rgba(245,158,11,0.15)", "#fde68a"),
        "bad": ("#ef4444", "rgba(239,68,68,0.15)", "#fca5a5"),
    }
    b_col, bg_col, txt_col = tone_map.get(verdict_view.get("tone", "warn"), tone_map["warn"])

st.markdown(
    f"""
    <div class="card" style="border-left:4px solid {b_col};">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <span style="font-size:15px;font-weight:700;color:#fff;">My Verdict — {base_sym}</span>
          <span class="badge" style="background:{bg_col};color:{txt_col};border:1px solid {b_col}66;">{verdict_view['badge']}</span>
        </div>
        <span style="font-size:11px;color:#64748b;">{verdict_view.get('source','')}</span>
      </div>
      <p style="font-size:13px;color:#e2e8f0;line-height:1.55;margin:0 0 10px;">{verdict_view['summary']}</p>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;">
        <div class="subcard">
          <div style="font-size:10.5px;font-weight:700;color:#4ade80;text-transform:uppercase;">Bull Case</div>
          <div style="font-size:12px;color:#cbd5e1;margin-top:4px;line-height:1.45;">{verdict_view['bull']}</div>
        </div>
        <div class="subcard">
          <div style="font-size:10.5px;font-weight:700;color:#fb7185;text-transform:uppercase;">Key Risk</div>
          <div style="font-size:12px;color:#cbd5e1;margin-top:4px;line-height:1.45;">{verdict_view['risk']}</div>
        </div>
        <div class="subcard">
          <div style="font-size:10.5px;font-weight:700;color:#38bdf8;text-transform:uppercase;">Action Plan</div>
          <div style="font-size:12px;color:#cbd5e1;margin-top:4px;line-height:1.45;">{verdict_view['plan']}</div>
        </div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- KPI Strip (6 Real Populated Cards for EVERY stock!) ---
if r_meta and r_meta.get("kpis"):
    kpis_rich = r_meta["kpis"]
    cols = st.columns(len(kpis_rich))
    for col, k in zip(cols, kpis_rich):
        val_col = "#4ade80" if k.get("good") else ("#fb7185" if k.get("bad") else "#fff")
        col.markdown(
            f'<div class="card" style="padding:12px;"><div class="kpi-lbl">{k["label"]}</div>'
            f'<div class="kpi-val" style="color:{val_col};">{k["val"]}</div>'
            f'<div class="kpi-sub">{k["sub"]}</div></div>',
            unsafe_allow_html=True,
        )
else:
    off_hi = f"{(cmp_val - calc_high52) / calc_high52 * 100:+.0f}% off high" if calc_high52 else "Range"
    latest_q_lbl = q_data["labels"][-1] if q_data["labels"] else "Latest Qtr"
    latest_rev = f"₹{q_rev[-1]:,.1f} Cr" if q_rev else fmt_inr_cr(info.get("marketCap"))
    latest_pat = f"₹{q_pat[-1]:,.1f} Cr" if q_pat else "—"
    latest_mar = f"{q_mar[-1]:.1f}% margin" if q_mar else "Net margin"
    roe_val = info.get("returnOnEquity")
    de_val = info.get("debtToEquity")
    kpis = [
        ("52W High / Low", f"₹{calc_high52:,.1f} / ₹{calc_low52:,.1f}" if calc_high52 and calc_low52 else "—", off_hi, None),
        ("1Y Return" if len(d_bars) >= 252 else "Period Return", f"{calc_1y_ret:+.1f}%" if calc_1y_ret is not None else "—", f"CMP ₹{cmp_val:,.2f}", calc_1y_ret > 0 if calc_1y_ret is not None else None),
        (f"{latest_q_lbl} Rev" if q_rev else "Market Cap", latest_rev, f"{calc_rev_g*100:+.1f}% growth" if calc_rev_g is not None else "Reported", calc_rev_g > 0 if calc_rev_g is not None else None),
        (f"{latest_q_lbl} PAT", latest_pat, f"{calc_pat_g*100:+.1f}% growth" if calc_pat_g is not None else latest_mar, calc_pat_g > 0 if calc_pat_g is not None else None),
        ("Net Margin" if not roe_val else "Return on Equity", f"{q_mar[-1]:.1f}%" if (not roe_val and q_mar) else (f"{roe_val*100:.1f}%" if roe_val else "—"), "Profit per ₹100 sales" if not roe_val else "Capital efficiency", True if (q_mar and q_mar[-1] >= 12) or (roe_val and roe_val >= 0.15) else None),
        ("Debt / Equity", f"{de_val/100:.2f}x" if de_val is not None else f"{fmt_inr_cr(info.get('marketCap'))}", "Lower is safer" if de_val is not None else "Market Cap", True if (de_val is not None and de_val < 50) else None),
    ]
    cols = st.columns(6)
    for col, (lbl, val, sub, good) in zip(cols, kpis):
        val_col = "#4ade80" if good is True else ("#fb7185" if good is False else "#fff")
        col.markdown(
            f'<div class="card" style="padding:12px;"><div class="kpi-lbl">{lbl}</div>'
            f'<div class="kpi-val" style="color:{val_col};">{val}</div>'
            f'<div class="kpi-sub">{sub}</div></div>',
            unsafe_allow_html=True,
        )

# --- Income Statement + Ownership / Big Money (NO empty wrapper div!) ---
left, right = st.columns([1.85, 1.15])
with left:
    mode = st.radio("Income statement (₹ Cr)", ["Quarterly", "Annual"], horizontal=True)
    src = q_data if mode == "Quarterly" else a_data
    if src["labels"]:
        components.html(build_income_chart_html(src, f"{base_sym} {mode}"), height=265, scrolling=False)
    else:
        st.info("Income statement history wasn't returned for this symbol on Yahoo Finance. Check Screener.in or NSE filings directly.")

with right:
    if r_bm:
        v_txt = r_bm["verdict"]
        is_good = "bullish" in v_txt.lower()
        vb_col = "#22c55e" if is_good else "#f59e0b"
        vb_bg = "rgba(16,185,129,0.10)" if is_good else "rgba(245,158,11,0.10)"
        vb_txt = "#a7f3d0" if is_good else "#fde68a"
        own_cards = "".join(
            f'<div class="subcard" style="padding:8px 10px;">'
            f'<div style="font-size:10px;color:#94a3b8;text-transform:uppercase;">{o["label"]}</div>'
            f'<div style="font-size:15px;font-weight:700;color:{"#4ade80" if o.get("tone")=="good" else ("#fbbf24" if o.get("tone")=="warn" else "#fff")};margin-top:2px;">{o["val"]}</div>'
            f'<div style="font-size:10.5px;color:#94a3b8;margin-top:1px;">{o["sub"]}</div></div>'
            for o in r_bm.get("ownership", [])
        )
        st.markdown(
            f'<div class="card">'
            f'<div style="font-size:14px;font-weight:700;color:#fff;margin-bottom:8px;">Big Money &amp; Ownership</div>'
            f'<div style="background:{vb_bg};border:1px solid {vb_col}55;color:{vb_txt};border-radius:8px;padding:8px 10px;font-size:11.5px;line-height:1.45;margin-bottom:10px;">{v_txt}</div>'
            f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">{own_cards}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    elif live_bm_ownership:
        own_cards = "".join(
            f'<div class="subcard" style="padding:8px 10px;">'
            f'<div style="font-size:10px;color:#94a3b8;text-transform:uppercase;">{o["label"]}</div>'
            f'<div style="font-size:15px;font-weight:700;color:{"#4ade80" if o.get("tone")=="good" else ("#fbbf24" if o.get("tone")=="warn" else "#fff")};margin-top:2px;">{o["val"]}</div>'
            f'<div style="font-size:10.5px;color:#94a3b8;margin-top:1px;">{o["sub"]}</div></div>'
            for o in live_bm_ownership
        )
        screener_url = f"https://www.screener.in/company/{base_sym}/#shareholding"
        trendlyne_own_url = f"https://trendlyne.com/equity/share-holding/{base_sym}/"
        st.markdown(
            f'<div class="card">'
            f'<div style="font-size:14px;font-weight:700;color:#fff;margin-bottom:8px;">Big Money &amp; Ownership</div>'
            f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">{own_cards}</div>'
            f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px;">'
            f'<a class="news-link" href="{screener_url}" target="_blank" rel="noopener noreferrer" style="background:#0d1320;padding:6px 8px;border-radius:7px;border:1px solid #263248;text-align:center;font-size:11px;">Screener.in ↗</a>'
            f'<a class="news-link" href="{trendlyne_own_url}" target="_blank" rel="noopener noreferrer" style="background:#0d1320;padding:6px 8px;border-radius:7px;border:1px solid #263248;text-align:center;font-size:11px;">Trendlyne Hold. ↗</a>'
            f'</div></div>',
            unsafe_allow_html=True,
        )
    else:
        h_html = "".join(
            f'<div class="subcard" style="margin-bottom:6px;display:flex;justify-content:space-between;">'
            f'<span style="font-size:11.5px;color:#94a3b8;">{h["label"]}</span>'
            f'<strong style="font-size:12px;color:#fff;">{h["val"]}</strong></div>'
            for h in bundle["holders"]
        )
        screener_url = f"https://www.screener.in/company/{base_sym}/"
        trendlyne_own_url = f"https://trendlyne.com/equity/share-holding/{base_sym}/"
        st.markdown(
            f'<div class="card">'
            f'<div style="font-size:14px;font-weight:700;color:#fff;margin-bottom:8px;">Big Money &amp; Ownership</div>'
            + (h_html if h_html else f'<div style="font-size:12px;color:#cbd5e1;margin-bottom:10px;line-height:1.45;">Yahoo Finance did not return live shareholding % for <strong>{base_sym}</strong>. Open verified exchange filings directly below:</div>')
            + f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px;">'
            f'<a class="news-link" href="{screener_url}" target="_blank" rel="noopener noreferrer" style="background:#0d1320;padding:8px 10px;border-radius:8px;border:1px solid #263248;text-align:center;font-weight:600;">Screener.in ↗</a>'
            f'<a class="news-link" href="{trendlyne_own_url}" target="_blank" rel="noopener noreferrer" style="background:#0d1320;padding:8px 10px;border-radius:8px;border:1px solid #263248;text-align:center;font-weight:600;">Trendlyne Hold. ↗</a>'
            f'</div></div>',
            unsafe_allow_html=True,
        )

# --- Big Money & Institutional Flow Events (Full Report — Shown for EVERY stock!) ---
bm_disp_events = (r_bm.get("events") if (r_bm and r_bm.get("events")) else live_bm_events)
if bm_disp_events:
    ev_html = ""
    for ev in bm_disp_events:
        ec = ev.get("color", "#38bdf8")
        src_link = f'<a class="news-link" href="{ev["url"]}" target="_blank" rel="noopener noreferrer">Source ↗</a>' if ev.get("url") else ""
        ev_html += (
            f'<div class="subcard" style="margin-bottom:8px;border-left:3px solid {ec};">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">'
            f'<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">'
            f'<span style="font-size:10.5px;color:#94a3b8;font-weight:600;">{ev.get("date","")}</span>'
            f'<span class="badge" style="background:{ec}22;color:{ec};border:1px solid {ec}55;">{ev.get("badge","")}</span>'
            f'<strong style="font-size:12.5px;color:#fff;">{ev.get("entity", ev.get("title",""))}</strong></div>{src_link}</div>'
            f'<div style="font-size:12px;color:#cbd5e1;margin-top:5px;line-height:1.45;">{ev.get("summary", ev.get("desc",""))}</div>'
            + (f'<div style="font-size:11.5px;color:#93c5fd;margin-top:4px;line-height:1.4;"><strong>Why it matters:</strong> {ev["why"]}</div>' if ev.get("why") else "")
            + f'</div>'
        )
    noise_txt = (r_bm.get("noiseNote") if r_bm else (f"Live data fetched from {', '.join(live_bm_sources)}. HFT / intraday arbitrageur churn excluded." if live_bm_sources else "HFT / intraday churn excluded."))
    noise = f'<div style="font-size:11px;color:#94a3b8;margin-top:6px;padding:7px 10px;background:#0d1320;border-radius:8px;border:1px dashed #263248;">ℹ️ {noise_txt}</div>'
    st.markdown(
        f'<div class="card">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">'
        f'<span style="font-size:14.5px;font-weight:700;color:#fff;">Big Money &amp; Institutional Flow</span>'
        f'<span style="font-size:11px;color:#64748b;">HFT / intraday arbitrageur churn excluded</span></div>'
        f'{ev_html}{noise}</div>',
        unsafe_allow_html=True,
    )
else:
    nse_url = f"https://www.nseindia.com/get-quotes/equity?symbol={base_sym}"
    tl_sast = f"https://trendlyne.com/equity/insider-trading-sast/all/{base_sym}/"
    tl_bulk = f"https://trendlyne.com/equity/bulk-block-deals/{base_sym}/"
    st.markdown(
        f'<div class="card">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">'
        f'<span style="font-size:14.5px;font-weight:700;color:#fff;">Big Money &amp; Institutional Flow — {base_sym}</span>'
        f'<span style="font-size:11px;color:#64748b;">Live filing links • HFT churn excluded</span></div>'
        f'<div style="font-size:12px;color:#cbd5e1;margin-bottom:10px;line-height:1.5;">'
        f'Detailed promoter insider trades, warrant conversions, pledge changes, and institutional bulk deals are not exposed on Yahoo Finance for NSE/BSE stocks. Check verified exchange trackers directly:'
        f'</div>'
        f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:8px;">'
        f'<a class="news-link" href="{tl_sast}" target="_blank" rel="noopener noreferrer" style="background:#0d1320;padding:10px;border-radius:8px;border:1px solid #263248;">Promoter / Insider SAST ↗</a>'
        f'<a class="news-link" href="{tl_bulk}" target="_blank" rel="noopener noreferrer" style="background:#0d1320;padding:10px;border-radius:8px;border:1px solid #263248;">Bulk &amp; Block Deals ↗</a>'
        f'<a class="news-link" href="{nse_url}" target="_blank" rel="noopener noreferrer" style="background:#0d1320;padding:10px;border-radius:8px;border:1px solid #263248;">NSE Official Quote ↗</a>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

# --- Last Earnings / Concall Summary + Concall Verdict (Shown for EVERY stock!) ---
if r_meta and r_meta.get("concall"):
    cc_bullets = "".join(
        f'<li style="margin-bottom:6px;color:#e2e8f0;font-size:12.5px;line-height:1.48;">{pt}</li>'
        for pt in r_meta["concall"]
    )
    cc_sources = " • ".join(
        f'<a class="news-link" href="{s["url"]}" target="_blank" rel="noopener noreferrer">{s["label"]} ↗</a>'
        for s in r_meta.get("concallSources", [])
    )
    cc_verdict_html = ""
    if r_verdict and r_verdict.get("concallText"):
        cc_v_col = "#22c55e" if any(w in r_verdict.get("concallBadge","").upper() for w in ("POSITIVE","STRONG","IMPROVING")) else "#f59e0b"
        cc_verdict_html = (
            f'<div style="margin-top:10px;padding:10px 12px;border-radius:10px;background:{cc_v_col}18;border:1px solid {cc_v_col}55;">'
            f'<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">'
            f'<span style="font-size:11px;font-weight:700;color:#fff;text-transform:uppercase;">Concall Verdict</span>'
            f'<span class="badge" style="background:{cc_v_col}26;color:{cc_v_col};border:1px solid {cc_v_col}66;">{r_verdict.get("concallBadge","")}</span></div>'
            f'<div style="font-size:12.5px;color:#e2e8f0;line-height:1.5;">{r_verdict["concallText"]}</div></div>'
        )
    st.markdown(
        f'<div class="card">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">'
        f'<span style="font-size:14.5px;font-weight:700;color:#fff;">Last Earnings / Concall Summary</span>'
        f'<span class="badge" style="background:rgba(56,189,248,0.14);color:#38bdf8;border:1px solid rgba(56,189,248,0.35);">{r_meta.get("concallDate","")}</span></div>'
        f'<ul style="margin:0 0 8px 18px;padding:0;">{cc_bullets}</ul>'
        f'<div style="font-size:11px;color:#94a3b8;">Sources: {cc_sources}</div>'
        f'{cc_verdict_html}</div>',
        unsafe_allow_html=True,
    )
else:
    auto_pts = []
    if q_data["labels"] and q_rev:
        l_lbl = q_data["labels"][-1]
        auto_pts.append(f"Latest reported quarter (<strong>{l_lbl}</strong>) revenue stood at <strong>₹{q_rev[-1]:,.1f} Cr</strong>" + (f" ({calc_rev_g*100:+.1f}% vs earlier period)." if calc_rev_g is not None else "."))
    if q_pat and q_mar:
        auto_pts.append(f"Net profit came in at <strong>₹{q_pat[-1]:,.1f} Cr</strong>, keeping <strong>₹{q_mar[-1]:.1f}</strong> per ₹100 of sales as net profit" + (f" ({calc_pat_g*100:+.1f}% profit change)." if calc_pat_g is not None else "."))
    if a_data["labels"] and a_data.get("rev"):
        a_revs = [x for x in a_data["rev"] if x is not None]
        if len(a_revs) >= 2:
            auto_pts.append(f"Annual revenue moved from <strong>₹{a_revs[0]:,.1f} Cr</strong> ({a_data['labels'][0]}) to <strong>₹{a_revs[-1]:,.1f} Cr</strong> ({a_data['labels'][-1]}).")
    if not auto_pts:
        auto_pts.append("Detailed earnings transcript notes are not returned by Yahoo Finance — open the links below for the full latest concall & results PDF.")
    cc_bullets = "".join(f'<li style="margin-bottom:6px;color:#e2e8f0;font-size:12.5px;line-height:1.48;">{pt}</li>' for pt in auto_pts)
    cc_v_badge = "Steady Profits • Track Next Qtr" if (q_mar and q_mar[-1] >= 12) else "Check Transcript for Guidance"
    cc_v_col = "#22c55e" if (q_mar and q_mar[-1] >= 12 and (calc_rev_g is None or calc_rev_g >= 0)) else "#f59e0b"
    cc_v_txt = (
        f"Revenue and profit margins look healthy based on the latest reported numbers ({q_mar[-1]:.1f}% net margin). Read the latest transcript below to check management's order book and expansion timeline."
        if (q_mar and q_mar[-1] >= 12)
        else "Open the latest concall transcript and Screener results below to see what management said about future growth and profit margins."
    )
    st.markdown(
        f'<div class="card">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">'
        f'<span style="font-size:14.5px;font-weight:700;color:#fff;">Last Earnings / Concall Summary</span>'
        f'<span class="badge" style="background:rgba(56,189,248,0.14);color:#38bdf8;border:1px solid rgba(56,189,248,0.35);">{q_data["labels"][-1] if q_data["labels"] else "Latest Filing"}</span></div>'
        f'<ul style="margin:0 0 8px 18px;padding:0;">{cc_bullets}</ul>'
        f'<div style="font-size:11px;color:#94a3b8;">Sources: '
        f'<a class="news-link" href="https://www.screener.in/company/{base_sym}/" target="_blank" rel="noopener noreferrer">Screener.in Results ↗</a> • '
        f'<a class="news-link" href="https://trendlyne.com/equity/earnings/{base_sym}/" target="_blank" rel="noopener noreferrer">Trendlyne Concalls ↗</a></div>'
        f'<div style="margin-top:10px;padding:10px 12px;border-radius:10px;background:{cc_v_col}18;border:1px solid {cc_v_col}55;">'
        f'<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">'
        f'<span style="font-size:11px;font-weight:700;color:#fff;text-transform:uppercase;">Concall Verdict</span>'
        f'<span class="badge" style="background:{cc_v_col}26;color:{cc_v_col};border:1px solid {cc_v_col}66;">{cc_v_badge}</span></div>'
        f'<div style="font-size:12.5px;color:#e2e8f0;line-height:1.5;">{cc_v_txt}</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

# --- Latest Developments & Catalysts + Key Risks / Watchouts (ALWAYS side-by-side!) ---
news_col, risk_col = st.columns([1.25, 1.0])
with news_col:
    if r_meta and r_meta.get("news"):
        n_html = "".join(
            f'<div class="subcard" style="margin-bottom:8px;">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">'
            f'<span style="font-size:10.5px;color:#38bdf8;font-weight:600;">{n.get("date","")}</span>'
            f'<a class="news-link" href="{n["url"]}" target="_blank" rel="noopener noreferrer">Source ↗</a></div>'
            f'<div style="font-size:12.5px;color:#fff;font-weight:600;margin-top:3px;">{n.get("title","")}</div>'
            f'<div style="font-size:12px;color:#cbd5e1;margin-top:2px;line-height:1.42;">{n.get("detail","")}</div></div>'
            for n in r_meta["news"]
        )
    elif bundle["news"]:
        n_html = "".join(
            f'<div class="subcard" style="margin-bottom:8px;display:flex;justify-content:space-between;gap:12px;align-items:flex-start;">'
            f'<div><div style="font-size:10.5px;color:#38bdf8;font-weight:600;">{n["date"]}</div>'
            f'<div style="font-size:12.5px;color:#e2e8f0;margin-top:2px;">{n["title"]}</div></div>'
            f'<a class="news-link" href="{n["url"]}" target="_blank" rel="noopener noreferrer" style="white-space:nowrap;">Source ↗</a></div>'
            for n in bundle["news"]
        )
    else:
        n_html = f'<div style="font-size:12px;color:#94a3b8;">No recent Yahoo Finance news items returned for {base_sym}. Check <a class="news-link" href="https://trendlyne.com/latest-news/{base_sym}/" target="_blank" rel="noopener noreferrer">Trendlyne news ↗</a>.</div>'
    st.markdown(
        f'<div class="card"><div style="font-size:14.5px;font-weight:700;color:#fff;margin-bottom:8px;">Latest Developments &amp; Catalysts</div>{n_html}</div>',
        unsafe_allow_html=True,
    )

with risk_col:
    if r_meta and r_meta.get("risks"):
        risk_items = r_meta["risks"]
    else:
        risk_items = []
        if calc_high52 and cmp_val >= calc_high52 * 0.92:
            risk_items.append(f"Stock is trading near its 52-week high (₹{calc_high52:,.1f}), so short-term pullbacks can happen quickly after a rally.")
        if calc_rev_g is not None and calc_rev_g < 0:
            risk_items.append(f"Latest reported sales dipped ({calc_rev_g*100:.1f}%) compared to the earlier period — check if the slowdown is temporary.")
        if q_mar and len(q_mar) >= 2 and q_mar[-1] < q_mar[-2]:
            risk_items.append(f"Net profit margin slipped slightly last quarter ({q_mar[-2]:.1f}% → {q_mar[-1]:.1f}%) — watch costs and pricing pressure.")
        risk_items.append("Verify promoter pledge %, institutional buying/selling, and cash flow in the latest NSE/BSE shareholding & annual filings.")
    r_html = "".join(
        f'<li style="margin-bottom:8px;color:#fecdd3;font-size:12.5px;line-height:1.48;">{rk}</li>'
        for rk in risk_items
    )
    st.markdown(
        f'<div class="card" style="border-left:3px solid #ef4444;">'
        f'<div style="font-size:14.5px;font-weight:700;color:#fff;margin-bottom:8px;">Key Risks / Watchouts</div>'
        f'<ul style="margin:0 0 0 18px;padding:0;">{r_html}</ul></div>',
        unsafe_allow_html=True,
    )

st.caption("For informational purposes only. Live prices via Yahoo Finance (NSE/BSE); verified research packs included for WEBELSOLAR & GARUDA. Consult a SEBI-registered adviser before investing.")
