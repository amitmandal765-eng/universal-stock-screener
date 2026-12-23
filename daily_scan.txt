"""Daily post-market NSE EQ (~2,000+ stocks) 2-Stage Multibagger Scanner.
Stage 1 (Technical + DNA, 3y weekly): Proven >=100% historical rally + near support/base + NOT a falling knife.
Stage 2 (Fundamentals on Stage-1 qualifiers): YoY Revenue & Profit growth, ROE, Debt/Equity & Market Cap (Cr).
Writes scan_cache.json for instant loading & strict filtering in Streamlit.
"""
import datetime
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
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

    # Filter 1 (Multibagger DNA): Proven >=100% historical rally over 3Y weekly window
    hi_all = float(h.max())
    lo_all = float(l.min())
    hist_rally_pct = ((hi_all - lo_all) / lo_all * 100.0) if lo_all > 0 else 0.0
    proven_rally = hist_rally_pct >= 100.0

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

    # Check if stock is a falling knife (making fresh 12-week low with sharp drop & no reversal wick)
    lo_12w = float(l.iloc[-13:-1].min()) if len(l) >= 13 else lo52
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

    falling_knife = (c_c < lo_12w) and (chg_1w < -2.0) and (pa_sig not in ("Pin ↑", "Engulf ↑"))
    # Filter 2 (Support / Bottoming / Base): off peak, holding above falling knife, not wildly extended
    near_support_or_base = (not falling_knife) and (off_hi <= -12.0) and (ext_50 <= 25.0) and (rsi_w is None or rsi_w <= 68.0) and (
        squeeze_ratio <= 0.92 or (-6.0 <= dist_20 <= 8.0) or (above_lo <= 35.0) or pa_sig in ("Breakout ↑", "Engulf ↑", "Pin ↑")
    )

    # Composite Ready-to-Move Score (0-100)
    score = 35
    if proven_rally:
        score += 15
    if near_support_or_base:
        score += 12
    if rsi_w is not None:
        if 42 <= rsi_w <= 62:
            score += 12
        elif 34 <= rsi_w < 42:
            score += 8
        elif rsi_w > 72:
            score -= 20
    if -4 <= dist_20 <= 8:
        score += 8
    elif ext_50 > 32:
        score -= 15
    if squeeze_ratio <= 0.80:
        score += 10
    if pa_sig in ("Breakout ↑", "Engulf ↑", "Pin ↑"):
        score += 10
    if vol_x >= 1.25 and chg_1w >= 0:
        score += 6
    if falling_knife:
        score -= 25
    score = int(max(0, min(100, round(score))))

    if (rsi_w is not None and rsi_w >= 71) or ext_50 >= 32:
        status = "EXTENDED"
    elif falling_knife:
        status = "FALLING KNIFE"
    elif pa_sig == "Breakout ↑" and (vol_x >= 1.15 or chg_1w >= 3.0):
        status = "READY • BREAKOUT"
    elif squeeze_ratio <= 0.85 and -8 <= dist_20 <= 8:
        status = "COILING • BASE"
    elif off_hi <= -25 and above_lo <= 30 and (pa_sig in ("Pin ↑", "Engulf ↑") or (rsi_w is not None and rsi_w <= 42)):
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
        "3Y Rally %": round(hist_rally_pct, 0),
        "Wk RSI": round(rsi_w, 1) if rsi_w is not None else None,
        "vs 50W %": round(ext_50, 1),
        "Off 52W Hi": round(off_hi, 1),
        "Vol (x)": round(vol_x, 2),
        "AvgWkVol": int(avg_vol),
        "Squeeze": round(squeeze_ratio, 2),
        "Signal": pa_sig,
        "Status": status,
        "ProvenRally": proven_rally,
        "NearBase": near_support_or_base,
        "FallingKnife": falling_knife,
        "TechScore": score,
        "Score": score,
    }


def fetch_fundamentals(symbol: str):
    """Fetch Market Cap (Cr), Rev YoY %, PAT YoY %, ROE %, Debt/Equity via yfinance."""
    out = {"MCap (Cr)": None, "Cap": "—", "RevYoY": None, "PATYoY": None, "ROE": None, "DE": None}
    try:
        tk = yf.Ticker(symbol)
        fi = tk.fast_info
        mc = fi.get("marketCap") if fi else None
        if mc and mc > 0:
            mc_cr = round(float(mc) / 1e7, 1)
            out["MCap (Cr)"] = mc_cr
            out["Cap"] = mcap_category(mc_cr)
        info = tk.info or {}
        if out["MCap (Cr)"] is None and info.get("marketCap"):
            mc_cr = round(float(info["marketCap"]) / 1e7, 1)
            out["MCap (Cr)"] = mc_cr
            out["Cap"] = mcap_category(mc_cr)
        rg = info.get("revenueGrowth")
        eg = info.get("earningsGrowth")
        roe = info.get("returnOnEquity")
        de = info.get("debtToEquity")
        if rg is not None:
            out["RevYoY"] = round(float(rg) * 100.0, 1)
        if eg is not None:
            out["PATYoY"] = round(float(eg) * 100.0, 1)
        if roe is not None:
            out["ROE"] = round(float(roe) * 100.0, 1)
        if de is not None:
            out["DE"] = round(float(de) / 100.0, 2)
    except Exception:
        pass
    return out


def main():
    tickers, src_lbl = fetch_all_nse_eq()
    print(f"Loaded {len(tickers)} tickers from {src_lbl}")
    chunk_size = 80
    rows = []
    for i in range(0, len(tickers), chunk_size):
        batch = tickers[i : i + chunk_size]
        print(f"Stage 1 batch {i // chunk_size + 1}/{(len(tickers) + chunk_size - 1) // chunk_size} ({len(batch)} tickers)...")
        try:
            raw = yf.download(
                batch,
                period="3y",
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

    # Stage 2: Fetch full fundamentals (MCap, Rev YoY, PAT YoY, ROE, D/E) for top 300 Stage-1 qualifiers
    rows.sort(key=lambda x: (x["ProvenRally"] and x["NearBase"], x["TechScore"], x["1W %"]), reverse=True)
    qualifiers = [r for r in rows if r["ProvenRally"] and r["NearBase"]][:250]
    if len(qualifiers) < 120:
        extra = [r for r in rows if r not in qualifiers][: (180 - len(qualifiers))]
        qualifiers.extend(extra)
    print(f"Stage 2: Fetching fundamentals for {len(qualifiers)} top technical qualifiers (out of {len(rows)} liquid)...")

    fund_map = {}
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(fetch_fundamentals, r["Ticker"]): r["Ticker"] for r in qualifiers}
        for f in as_completed(futs):
            sym = futs[f]
            try:
                fund_map[sym] = f.result()
            except Exception:
                fund_map[sym] = {"MCap (Cr)": None, "Cap": "—", "RevYoY": None, "PATYoY": None, "ROE": None, "DE": None}

    mb_count = 0
    for r in rows:
        fd = fund_map.get(r["Ticker"], {"MCap (Cr)": None, "Cap": "—", "RevYoY": None, "PATYoY": None, "ROE": None, "DE": None})
        r.update(fd)
        # Strict 3-Pillar Multibagger Qualification:
        # 1) Proven >=100% historical rally
        # 2) Sitting near support / base / NOT a falling knife
        # 3) Strong YoY Rev (>=12%) & PAT (>=12%) growth + solid ROE (>=12%) + manageable Debt (D/E <= 1.0 or None)
        rev_ok = (r["RevYoY"] is not None and r["RevYoY"] >= 12.0)
        pat_ok = (r["PATYoY"] is not None and r["PATYoY"] >= 12.0)
        roe_ok = (r["ROE"] is not None and r["ROE"] >= 12.0)
        de_ok = (r["DE"] is None or r["DE"] <= 1.0)
        fund_ok = rev_ok and pat_ok and roe_ok and de_ok

        r["FundOK"] = fund_ok
        r["Multibagger"] = bool(r["ProvenRally"] and r["NearBase"] and fund_ok)
        if r["Multibagger"]:
            mb_count += 1
            r["Status"] = "🔥 MULTIBAGGER PICK"
            r["Score"] = int(min(100, r["TechScore"] + 15))
        elif r["ProvenRally"] and r["NearBase"] and (rev_ok or pat_ok) and de_ok:
            # Close contender (passes rally + base + partial growth)
            r["Score"] = int(min(96, r["TechScore"] + 5))

    rows.sort(key=lambda x: (x["Multibagger"], x["FundOK"], x["Score"], x["1W %"]), reverse=True)
    ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    now_ist = datetime.datetime.now(ist).strftime("%d %b %Y, %I:%M %p IST")
    payload = {
        "updated_at": now_ist,
        "source": src_lbl,
        "total_universe": len(tickers),
        "total_liquid": len(rows),
        "total_multibagger": mb_count,
        "rows": rows,
    }
    Path("scan_cache.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"Saved scan_cache.json: {len(rows)} liquid stocks, {mb_count} STRICT MULTIBAGGER PICKS (updated {now_ist})")


if __name__ == "__main__":
    main()
