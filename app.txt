import json
import os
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

    # Built-in rule-based plain-English verdict (works immediately with zero API key!)
    score = 0
    if rev_g is not None and rev_g > 0.15:
        score += 1
    if roe is not None and roe > 0.15:
        score += 1
    if de is not None and de < 50:
        score += 1
    if sma50w is not None and cmp_val >= sma50w:
        score += 1

    if score >= 3:
        badge, tone = "STRONG SETUP • WATCH SUPPORT", "good"
    elif score == 2:
        badge, tone = "MIXED • WAIT FOR CONFIRMATION", "warn"
    else:
        badge, tone = "BE CAREFUL • WEAK TREND", "bad"

    rev_txt = f"sales growing {rev_g*100:.0f}% YoY" if rev_g is not None else "steady business tracking"
    pm_txt = f"keeps about ₹{pm*100:.0f} as profit per ₹100 of sales" if pm is not None else "profit margins worth tracking"
    pos_txt = (
        f"trading {'above' if cmp_val >= sma50w else 'below'} its 1-year average price (₹{sma50w:.1f})"
        if sma50w
        else "still building its longer-term price history"
    )
    de_txt = (
        f"Low debt level (Debt/Equity {de/100:.2f}x)" if (de is not None and de < 50)
        else (f"Higher debt to keep an eye on (Debt/Equity {de/100:.2f}x)" if de is not None else "Check latest debt in annual filing")
    )

    return {
        "badge": badge,
        "tone": tone,
        "summary": (
            f"{info.get('shortName') or bundle['symbol']} shows {rev_txt} and {pm_txt}. "
            f"At ₹{cmp_val:,.2f}, the stock is currently {pos_txt}."
        ),
        "bull": f"Business momentum ({rev_txt}) with {pm_txt}." + (f" Earning {roe*100:.0f}% on shareholder money." if roe else ""),
        "risk": f"{de_txt}. " + (
            f"Currently sitting below its 1-year average (₹{sma50w:.1f}), so wait for buying strength."
            if sma50w and cmp_val < sma50w
            else "Always watch if quarterly sales or profits slow down."
        ),
        "plan": (
            f"Recent floor sits near ₹{low52:,.1f} and ceiling near ₹{high52:,.1f}. "
            f"Avoid chasing sudden spikes—wait for steady green weekly candles above support."
            if low52 and high52
            else "Wait for steady weekly candles above recent support before putting in big money."
        ),
        "source": "Rule-based Plain English (add optional GEMINI_API_KEY in Secrets for AI deep-dive)",
    }


def build_tradingview_canvas_html(bundle: dict):
    payload = json.dumps({
        "symbol": bundle["symbol"].replace(".NS", "").replace(".BO", ""),
        "fullSymbol": bundle["symbol"],
        "ohlc": bundle["ohlc"],
        "quarterly": bundle["quarterly"],
        "annual": bundle["annual"],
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
  input[type=range] {{ flex: 1; accent-color: #38bdf8; cursor: pointer; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="row">
    <div class="group">
      <button class="pill active" data-tf="D">D</button>
      <button class="pill" data-tf="W">W</button>
      <button class="pill" data-tf="M">M</button>
      <button class="pill" id="btnLog">Log</button>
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
    <div class="mini" id="miniBox">
      <div class="mini-hdr">
        <span>Earnings <span style="color:#94a3b8;font-weight:400">(Cr)</span></span>
        <span>
          <button class="mini-btn active" id="mQ">Q</button>
          <button class="mini-btn" id="mY">Y</button>
          <button class="mini-btn" id="mTog">−</button>
        </span>
      </div>
      <div id="miniBody">
        <div style="position:relative;height:74px;width:100%"><canvas id="mc"></canvas></div>
        <div style="display:flex;justify-content:center;gap:8px;font-size:8.5px;color:#cbd5e1;margin-top:2px">
          <span><span style="color:#3b82f6">●</span> Rev</span>
          <span><span style="color:#22d3ee">●</span> PAT</span>
          <span><span style="color:#f97316">●</span> %</span>
        </div>
      </div>
    </div>
  </div>
  <div class="slider-row">
    <span id="rangeLbl">—</span>
    <input type="range" id="hSlider" min="0" max="100" value="100" />
  </div>
</div>

<script>
const DATA = {payload};
const DEF = {{ D: 140, W: 120, M: 84 }};
let st = {{
  tf: "D", log: false, auto: true, s6: true, s20: true, s50: true,
  vs: 0, vc: 140, hx: -1, hy: -1, minP: null, maxP: null,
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
document.getElementById("btnAuto").addEventListener("click",()=>{{ st.auto=true; document.getElementById("btnAuto").classList.add("active"); draw(); }});
[["bS6","s6"],["bS20","s20"],["bS50","s50"]].forEach(([id,k])=>document.getElementById(id).addEventListener("click",e=>{{ st[k]=!st[k]; e.currentTarget.classList.toggle("active",st[k]); draw(); }}));
function zoom(f,r=0.85){{ const tot=(DATA.ohlc[st.tf]||[]).length, oc=st.vc, nc=Math.max(Math.min(20,tot),Math.min(tot,Math.round(oc*f))); if(nc===oc)return; st.vs=Math.round(st.vs+oc*r-nc*r); st.vc=nc; clamp(); draw(); }}
document.getElementById("btnIn").addEventListener("click",()=>zoom(0.75));
document.getElementById("btnOut").addEventListener("click",()=>zoom(1.35));
document.getElementById("btnAll").addEventListener("click",()=>{{ resetView(true); st.auto=true; draw(); }});
document.getElementById("btnReset").addEventListener("click",()=>{{ resetView(false); st.auto=true; draw(); }});
document.getElementById("hSlider").addEventListener("input",e=>{{ st.vs=Number(e.target.value); clamp(); draw(); }});
document.getElementById("mQ").addEventListener("click",()=>{{ st.eMode="Q"; document.getElementById("mQ").classList.add("active"); document.getElementById("mY").classList.remove("active"); drawMini(); }});
document.getElementById("mY").addEventListener("click",()=>{{ st.eMode="A"; document.getElementById("mY").classList.add("active"); document.getElementById("mQ").classList.remove("active"); drawMini(); }});
document.getElementById("mTog").addEventListener("click",e=>{{ st.mOpen=!st.mOpen; document.getElementById("miniBody").style.display=st.mOpen?"block":"none"; e.currentTarget.textContent=st.mOpen?"−":"+"; if(st.mOpen) drawMini(); }});
["mousedown","wheel","dblclick"].forEach(ev=>document.getElementById("miniBox").addEventListener(ev,e=>e.stopPropagation()));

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
resetView(false); draw(); drawMini();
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
    scales:{{
      x:{{ grid:{{display:false}}, ticks:{{color:"#94a3b8"}} }},
      y:{{ position:"right", min:0, max:Math.ceil(maxR*1.32/50)*50, border:{{display:false}}, grid:{{color:"rgba(148,163,184,0.14)"}}, ticks:{{color:"#94a3b8",maxTicksLimit:5,callback:v=>v===0?"0.00":v+" Cr"}} }},
      yP:{{ display:false, min:0, max:Math.ceil(maxM/0.86/5)*5 }}
    }}
  }}
}});
</script></body></html>"""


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

# --- Live Search & Exchange Picker ---
c1, c2, c3 = st.columns([1.1, 3.0, 2.5])
with c1:
    exch_filter = st.selectbox("Exchange", ["ALL", "NSE", "BSE"], index=0)
with c2:
    search_q = st.text_input("Search NSE / BSE Stock", value="", placeholder="Type company or ticker (e.g. Suzlon, IRFC, Websol, Garuda, TCS)")
matches = search_nse_bse(search_q, exch_filter)
labels = [f"{s} — {n} ({e})" for s, n, e in matches]
with c3:
    picked_label = st.selectbox("Live Suggestions (pick to analyze)", labels, index=0)
picked_symbol = matches[labels.index(picked_label)][0]

# Optional Gemini key from Secrets or env
gemini_key = ""
try:
    gemini_key = st.secrets.get("GEMINI_API_KEY", "")
except Exception:
    pass
if not gemini_key:
    gemini_key = os.getenv("GEMINI_API_KEY", "")

with st.spinner(f"Fetching live market data & financials for {picked_symbol}..."):
    bundle = load_stock_bundle(picked_symbol)

info = bundle["info"]
d_bars = bundle["ohlc"]["D"]
if not d_bars:
    st.error(f"Could not find candle history for **{picked_symbol}**. Try switching between NSE (`.NS`) and BSE (`.BO`) above.")
    st.stop()

# --- Interactive TradingView-style Candlestick Canvas ---
components.html(build_tradingview_canvas_html(bundle), height=555, scrolling=False)

# --- Verdict Card directly below chart ---
verdict = generate_plain_english_verdict(bundle, gemini_key)
tone_map = {
    "good": ("#22c55e", "rgba(34,197,94,0.15)", "#86efac"),
    "warn": ("#f59e0b", "rgba(245,158,11,0.15)", "#fde68a"),
    "bad": ("#ef4444", "rgba(239,68,68,0.15)", "#fca5a5"),
}
b_col, bg_col, txt_col = tone_map.get(verdict.get("tone", "warn"), tone_map["warn"])
st.markdown(
    f"""
    <div class="card" style="border-left:4px solid {b_col};">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <span style="font-size:15px;font-weight:700;color:#fff;">Plain-English Verdict — {picked_symbol}</span>
          <span class="badge" style="background:{bg_col};color:{txt_col};border:1px solid {b_col}66;">{verdict['badge']}</span>
        </div>
        <span style="font-size:11px;color:#64748b;">{verdict.get('source','')}</span>
      </div>
      <p style="font-size:13px;color:#e2e8f0;line-height:1.55;margin:0 0 10px;">{verdict['summary']}</p>
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;">
        <div class="subcard">
          <div style="font-size:10.5px;font-weight:700;color:#4ade80;text-transform:uppercase;">Bull Case</div>
          <div style="font-size:12px;color:#cbd5e1;margin-top:4px;line-height:1.45;">{verdict['bull']}</div>
        </div>
        <div class="subcard">
          <div style="font-size:10.5px;font-weight:700;color:#fb7185;text-transform:uppercase;">Key Risk</div>
          <div style="font-size:12px;color:#cbd5e1;margin-top:4px;line-height:1.45;">{verdict['risk']}</div>
        </div>
        <div class="subcard">
          <div style="font-size:10.5px;font-weight:700;color:#38bdf8;text-transform:uppercase;">Action Plan</div>
          <div style="font-size:12px;color:#cbd5e1;margin-top:4px;line-height:1.45;">{verdict['plan']}</div>
        </div>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- KPI Strip ---
cmp_val = d_bars[-1]["c"]
high52 = info.get("fiftyTwoWeekHigh")
low52 = info.get("fiftyTwoWeekLow")
rev_g = info.get("revenueGrowth")
roe = info.get("returnOnEquity")
de = info.get("debtToEquity")
kpis = [
    ("Live Price", f"₹{cmp_val:,.2f}", info.get("sector") or "Equity"),
    ("Market Cap", fmt_inr_cr(info.get("marketCap")), info.get("exchange") or "NSE/BSE"),
    ("52W High / Low", f"₹{high52:,.0f} / ₹{low52:,.0f}" if high52 and low52 else "—", "Range"),
    ("Sales Growth", f"{rev_g*100:+.1f}% YoY" if rev_g is not None else "—", "Reported"),
    ("Return on Equity", f"{roe*100:.1f}%" if roe is not None else "—", "Capital efficiency"),
    ("Debt / Equity", f"{de/100:.2f}x" if de is not None else "—", "Lower is safer"),
]
cols = st.columns(6)
for col, (lbl, val, sub) in zip(cols, kpis):
    col.markdown(
        f'<div class="card" style="padding:12px;"><div class="kpi-lbl">{lbl}</div><div class="kpi-val">{val}</div><div class="kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )

# --- Income Statement + Ownership / News ---
left, right = st.columns([2, 1])
with left:
    st.markdown('<div class="card" style="padding:14px 16px;">', unsafe_allow_html=True)
    mode = st.radio("Income statement", ["Quarterly", "Annual"], horizontal=True, label_visibility="visible")
    src = bundle["quarterly"] if mode == "Quarterly" else bundle["annual"]
    if src["labels"]:
        components.html(build_income_chart_html(src, f"{picked_symbol} {mode}"), height=265, scrolling=False)
    else:
        st.info("Income statement history wasn't returned for this symbol on Yahoo Finance. Check Screener.in or NSE filings directly.")
    st.markdown("</div>", unsafe_allow_html=True)

with right:
    h_html = "".join(
        f'<div class="subcard" style="margin-bottom:6px;display:flex;justify-content:space-between;">'
        f'<span style="font-size:11.5px;color:#94a3b8;">{h["label"]}</span>'
        f'<strong style="font-size:12px;color:#fff;">{h["val"]}</strong></div>'
        for h in bundle["holders"]
    ) or '<div style="font-size:12px;color:#94a3b8;">No institutional breakdown returned for this ticker.</div>'
    st.markdown(
        f'<div class="card"><div style="font-size:14px;font-weight:700;color:#fff;margin-bottom:8px;">Ownership / Big Money</div>{h_html}</div>',
        unsafe_allow_html=True,
    )

# --- Latest News & Filings ---
if bundle["news"]:
    n_html = "".join(
        f'<div class="subcard" style="margin-bottom:8px;display:flex;justify-content:space-between;gap:12px;align-items:flex-start;">'
        f'<div><div style="font-size:10.5px;color:#38bdf8;font-weight:600;">{n["date"]}</div>'
        f'<div style="font-size:12.5px;color:#e2e8f0;margin-top:2px;">{n["title"]}</div></div>'
        f'<a class="news-link" href="{n["url"]}" target="_blank" rel="noopener noreferrer" style="white-space:nowrap;">Source ↗</a></div>'
        for n in bundle["news"]
    )
    st.markdown(
        f'<div class="card"><div style="font-size:14px;font-weight:700;color:#fff;margin-bottom:8px;">Latest News &amp; Developments</div>{n_html}</div>',
        unsafe_allow_html=True,
    )

st.caption("For informational purposes only. Data via Yahoo Finance (NSE/BSE). Consult a SEBI-registered adviser before investing.")
