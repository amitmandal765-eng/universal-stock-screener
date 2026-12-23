"""Daily post-market NSE EQ (~2,000+ stocks) scanner for GitHub Actions.
Fetches official EQUITY_L.csv, downloads 1y weekly OHLCV via yfinance in chunks,
scores every liquid stock, and writes scan_cache.json for instant loading in Streamlit.
"""
import datetime
import io
import json
import time
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
)


def fetch_all_nse_eq():
    headers = {
        "User-Agent": UA,
        "Accept": "text/csv,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Referer": "https://www.nseindia.com/",
    }
    urls = [
        "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv",
        "https://archives.nseindia.com/content/equities/EQUITY_L.csv",
    ]
    for u in urls:
        try:
            r = requests.get(u, headers=headers, timeout=20)
            if r.ok and "SYMBOL" in r.text:
                df = pd.read_csv(io.StringIO(r.text))
                df.columns = [c.strip().upper() for c in df.columns]
                if "SERIES" in df.columns:
                    df = df[df["SERIES"].astype(str).str.strip().str.upper() == "EQ"]
                syms = [
                    f"{str(s).strip().upper()}.NS"
                    for s in df["SYMBOL"].dropna().unique()
                    if str(s).strip()
                ]
                if len(syms) >= 500:
                    return syms, f"NSE Official EQUITY_L.csv ({len(syms)} EQ stocks)"
        except Exception as e:
            print(f"Failed fetching {u}: {e}")
    raise RuntimeError("Could not fetch official NSE EQUITY_L.csv")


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

    avg_vol = float(v.tail(10).mean()) if len(v) else 0.0
    if avg_vol < 10000:
        return None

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

    rng_pct = ((h - l) / c.replace(0, float("nan"))) * 100.0
    r4 = float(rng_pct.tail(4).mean())
    r16 = float(rng_pct.tail(16).mean())
    squeeze_ratio = (r4 / r16) if (r16 and r16 > 0) else 1.0

    v_avg10 = float(v.iloc[-11:-1].mean()) if len(v) >= 11 else float(v.mean())
    vol_x = (float(v.iloc[-1]) / v_avg10) if (v_avg10 and v_avg10 > 0) else 1.0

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

    score = 45
    if rsi_w is not None:
        if 45 <= rsi_w <= 64:
            score += 18
        elif 38 <= rsi_w < 45:
            score += 10
        elif 64 < rsi_w <= 70:
            score += 6
        elif rsi_w > 72:
            score -= 18
    if -4 <= dist_20 <= 8:
        score += 12
    elif cmp_v > sma20 and ext_50 <= 25:
        score += 8
    elif ext_50 > 32:
        score -= 15
    if squeeze_ratio <= 0.78:
        score += 12
    elif squeeze_ratio <= 0.92:
        score += 6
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
        "AvgWkVol": int(avg_vol),
        "Squeeze": round(squeeze_ratio, 2),
        "Signal": pa_sig,
        "Status": status,
        "Score": score,
    }


from concurrent.futures import ThreadPoolExecutor, as_completed


def mcap_category(mcap_cr):
    if mcap_cr is None:
        return "—"
    if mcap_cr < 500:
        return "Micro Cap"
    if mcap_cr < 5000:
        return "S Cap"
    if mcap_cr < 20000:
        return "M Cap"
    return "L Cap"


def fetch_mcap_cr(symbol: str):
    try:
        fi = yf.Ticker(symbol).fast_info
        mc = fi.get("marketCap") if fi else None
        if mc and mc > 0:
            return round(float(mc) / 1e7, 1)
    except Exception:
        pass
    return None


def main():
    tickers, src_lbl = fetch_all_nse_eq()
    print(f"Loaded {len(tickers)} tickers from {src_lbl}")
    chunk_size = 80
    rows = []
    for i in range(0, len(tickers), chunk_size):
        batch = tickers[i : i + chunk_size]
        print(f"Downloading batch {i // chunk_size + 1}/{(len(tickers) + chunk_size - 1) // chunk_size} ({len(batch)} tickers)...")
        try:
            raw = yf.download(
                batch,
                period="1y",
                interval="1wk",
                group_by="ticker",
                threads=True,
                progress=False,
                auto_adjust=False,
            )
            if raw is not None and not raw.empty:
                for sym in batch:
                    try:
                        sub = raw[sym] if isinstance(raw.columns, pd.MultiIndex) and sym in raw.columns.get_level_values(0) else (raw if len(batch) == 1 else None)
                        r = score_weekly_df(sym, sub)
                        if r:
                            rows.append(r)
                    except Exception:
                        continue
        except Exception as e:
            print(f"Batch error: {e}")
        time.sleep(0.35)

    print(f"Fetching Market Cap (₹ Cr) for {len(rows)} liquid stocks...")
    mcap_map = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(fetch_mcap_cr, r["Ticker"]): r["Ticker"] for r in rows}
        for f in as_completed(futs):
            sym = futs[f]
            try:
                mcap_map[sym] = f.result()
            except Exception:
                mcap_map[sym] = None
    for r in rows:
        mc_cr = mcap_map.get(r["Ticker"])
        r["MCap (Cr)"] = mc_cr
        r["Cap"] = mcap_category(mc_cr)

    rows.sort(key=lambda x: (x["Score"], x["1W %"]), reverse=True)
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    now_ist = datetime.datetime.now(ist).strftime("%d %b %Y, %I:%M %p IST")
    payload = {
        "updated_at": now_ist,
        "source": src_lbl,
        "total_universe": len(tickers),
        "total_liquid": len(rows),
        "rows": rows,
    }
    Path("scan_cache.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"Saved scan_cache.json with {len(rows)} liquid stocks (updated {now_ist})")


if __name__ == "__main__":
    main()
