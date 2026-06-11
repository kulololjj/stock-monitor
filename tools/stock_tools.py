"""Stock data tools — 东方财富 API (搜索 + K线 + 指数行情)."""
import json
import os
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

# ── constants ───────────────────────────────────────────────────
EASTMONEY_KLINE = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
EASTMONEY_SPOT = "https://push2.eastmoney.com/api/qt/clist/get"
SEARCH_API = "https://searchapi.eastmoney.com/api/suggest/get"
SEARCH_TOKEN = "D43BF722C8E33BDC906FB84D85E326E8"

CURL_CMD = ["curl", "-s", "--connect-timeout", "10", "-H", "User-Agent: Mozilla/5.0"]


def _curl(url: str) -> dict | None:
    """GET url via system curl, return parsed JSON."""
    try:
        r = subprocess.run([*CURL_CMD, url],
                           capture_output=True, text=True, timeout=18)
        if r.returncode == 0 and r.stdout.strip():
            return json.loads(r.stdout)
    except Exception:
        pass
    return None


# ── resolve ─────────────────────────────────────────────────────

def _resolve(query: str) -> tuple[str, str, str] | None:
    """Resolve name/code → (code, name, market). Market: '1'=SH, '0'=SZ."""
    q = query.strip()
    # direct code match
    if q.isdigit() and len(q) == 6:
        market = "1" if q.startswith(("6", "9")) else "0"
        encoded = quote(q, safe="")
        url = f"{SEARCH_API}?input={encoded}&type=14&token={SEARCH_TOKEN}&count=3"
        data = _curl(url)
        if data:
            results = data.get("QuotationCodeTable", {}).get("Data", [])
            for r in results:
                if r.get("Code") == q or r.get("UnifiedCode") == q:
                    return r["Code"], r["Name"], str(r.get("MktNum", market))
        return q, q, market  # fallback: use code as name

    # name search (Chinese / English)
    encoded = quote(q, safe="")
    url = f"{SEARCH_API}?input={encoded}&type=14&token={SEARCH_TOKEN}&count=5"
    data = _curl(url)
    if data:
        results = data.get("QuotationCodeTable", {}).get("Data", [])
        if results:
            r = results[0]
            return r["Code"], r["Name"], str(r.get("MktNum", "1"))
    return None


def _is_trading() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    t = now.hour * 60 + now.minute
    return (570 <= t < 690) or (780 <= t < 900)


# ── public tools ────────────────────────────────────────────────

def get_realtime_price(query: str) -> str:
    """Get real-time stock price. query: code (600519) or name (贵州茅台)."""
    resolved = _resolve(query)
    if not resolved:
        return f"未找到股票 '{query}'，请用6位代码（如 600519）或名称（如 贵州茅台）查询"

    code, name, market = resolved
    secid = f"{market}.{code}"
    today = datetime.now().strftime("%Y%m%d")
    yesterday = (datetime.now() - timedelta(days=5)).strftime("%Y%m%d")

    url = (f"{EASTMONEY_KLINE}?secid={secid}&klt=101&fqt=1"
           f"&beg={yesterday}&end={today}&lmt=2"
           f"&fields1=f1,f2,f3,f4,f5,f6"
           f"&fields2=f51,f52,f53,f54,f55,f56,f57")
    data = _curl(url)
    if not data:
        return f"查询 {name}({code}) 失败，请重试"

    klines = data.get("data", {}).get("klines", [])
    if not klines:
        return f"{name}({code}) 暂无行情数据"

    # latest bar
    parts = klines[-1].split(",")
    open_p, close, high, low = float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])
    volume = float(parts[5])
    amount = float(parts[6]) if len(parts) > 6 else 0

    # prev close
    pre_close = open_p
    if len(klines) >= 2:
        pre_close = float(klines[-2].split(",")[2])

    chg_amt = close - pre_close
    chg_pct = (chg_amt / pre_close * 100) if pre_close else 0

    # amplitude
    amp = (high - low) / pre_close * 100 if pre_close else 0

    arrow = "🔺" if chg_pct > 0 else "🔻" if chg_pct < 0 else "➖"

    lines = [
        f"📈 **{name}** ({code})",
        "",
        "| 指标 | 数值 |",
        "|------|------|",
        f"| 最新价 | **¥{close:.2f}** {arrow} |",
        f"| 涨跌幅 | **{chg_pct:+.2f}%** ({chg_amt:+.2f}) |",
        f"| 今开 / 昨收 | ¥{open_p:.2f} / ¥{pre_close:.2f} |",
        f"| 最高 / 最低 | ¥{high:.2f} / ¥{low:.2f} |",
        f"| 振幅 | {amp:.2f}% |",
        f"| 成交量 | {volume/10000:.0f} 万手 |",
        f"| 成交额 | {amount/1e8:.2f} 亿 |" if amount else "",
    ]
    lines = [l for l in lines if l]
    trading = "🟢 交易中" if _is_trading() else "⚪ 已收盘"
    lines.append(f"\n> 📡 东方财富 · {datetime.now().strftime('%H:%M:%S')} · {trading}")
    return "\n".join(lines)


def get_kline(query: str, period: str = "daily", days: int = 20) -> str:
    """Get historical K-line. period: daily/weekly/monthly."""
    resolved = _resolve(query)
    if not resolved:
        return f"未找到股票 '{query}'"

    code, name, market = resolved
    secid = f"{market}.{code}"
    period_map = {"daily": "101", "weekly": "102", "monthly": "103"}
    klt = period_map.get(period, "101")

    beg = (datetime.now() - timedelta(days=days * 4 + 100)).strftime("%Y%m%d")
    end = datetime.now().strftime("%Y%m%d")

    url = (f"{EASTMONEY_KLINE}?secid={secid}&klt={klt}&fqt=1"
           f"&beg={beg}&end={end}&lmt={days}"
           f"&fields1=f1,f2,f3,f4,f5,f6"
           f"&fields2=f51,f52,f53,f54,f55,f56,f57")
    data = _curl(url)
    if not data:
        return f"查询 {name}({code}) K线失败"

    klines = data.get("data", {}).get("klines", [])
    if not klines:
        return f"{name}({code}) 暂无历史数据"

    parsed = []
    for line in klines[-days:]:
        parts = line.split(",")
        if len(parts) >= 6:
            parsed.append({
                "date": parts[0][-5:],
                "open": float(parts[1]), "close": float(parts[2]),
                "high": float(parts[3]), "low": float(parts[4]),
                "vol": float(parts[5]) / 10000,
                "chg": float(parts[6]) if len(parts) > 6 else 0,
            })

    lines = [
        f"📊 **{name}** ({code}) 近{len(parsed)}根K线",
        "",
        "| 日期 | 开盘 | 收盘 | 最高 | 最低 | 涨跌幅 | 成交量(万) |",
        "|------|------|------|------|------|--------|------------|",
    ]
    closes = []
    for d in parsed:
        closes.append(d["close"])
        sign = "+" if d["chg"] > 0 else ""
        lines.append(
            f"| {d['date']} | {d['open']:.2f} | {d['close']:.2f} | "
            f"{d['high']:.2f} | {d['low']:.2f} | {sign}{d['chg']:.2f}% | {d['vol']:.0f} |")

    if len(closes) >= 5:
        ma5 = sum(closes[-5:]) / 5
        lines.append(f"\n> MA5: ¥{ma5:.2f}")
        if len(closes) >= 10:
            ma10 = sum(closes[-10:]) / 10
            pos = "🔺 多头排列" if ma5 > ma10 else "🔻 空头排列"
            lines.append(f"> MA10: ¥{ma10:.2f} · {pos}")
        last = closes[-1]
        lines.append(f"> 最新 vs MA5: {'🟢 站上' if last > ma5 else '🔴 下方'}")
    lines.append(f"> 📡 {datetime.now().strftime('%Y-%m-%d')}")
    return "\n".join(lines)


def get_market_overview() -> str:
    """Get major indices: 上证, 深成指, 创业板, 科创50."""
    indices = [
        ("上证指数", "1.000001"),
        ("深证成指", "0.399001"),
        ("创业板指", "0.399006"),
        ("科创50", "1.000688"),
    ]
    today = datetime.now().strftime("%Y%m%d")
    yesterday = (datetime.now() - timedelta(days=6)).strftime("%Y%m%d")

    results = []
    for name, secid in indices:
        url = (f"{EASTMONEY_KLINE}?secid={secid}&klt=101&fqt=1"
               f"&beg={yesterday}&end={today}&lmt=2"
               f"&fields1=f1,f2,f3,f4,f5,f6"
               f"&fields2=f51,f52,f53,f54,f55,f56,f57")
        data = _curl(url)
        if data:
            klines = data.get("data", {}).get("klines", [])
            if klines:
                parts = klines[-1].split(",")
                close = float(parts[2])
                amount = float(parts[6]) if len(parts) > 6 else 0
                pre_close = close
                if len(klines) >= 2:
                    pre_close = float(klines[-2].split(",")[2])
                chg_pct = (close - pre_close) / pre_close * 100 if pre_close else 0
                arrow = "🔺" if chg_pct > 0 else "🔻" if chg_pct < 0 else "➖"
                results.append({
                    "name": name,
                    "price": f"{close:.2f}",
                    "chg": f"{arrow} {chg_pct:+.2f}%",
                    "amount": f"{amount/1e8:.0f}亿" if amount else "N/A",
                })

    if not results:
        return "查询市场数据失败，请重试"

    lines = ["📊 **市场概览**", "",
             "| 指数 | 最新 | 涨跌幅 | 成交额 |",
             "|------|------|--------|--------|"]
    for r in results:
        lines.append(f"| {r['name']} | {r['price']} | {r['chg']} | {r['amount']} |")
    trading = "🟢 交易中" if _is_trading() else "⚪ 已收盘"
    lines.append(f"\n> 📡 东方财富 · {datetime.now().strftime('%H:%M:%S')} · {trading}")
    return "\n".join(lines)


def search_stock(keyword: str) -> str:
    """Search stocks by name or code."""
    encoded = quote(keyword.strip(), safe="")
    url = f"{SEARCH_API}?input={encoded}&type=14&token={SEARCH_TOKEN}&count=15"
    data = _curl(url)
    if not data:
        return f"搜索 '{keyword}' 失败，请重试"

    results = data.get("QuotationCodeTable", {}).get("Data", [])
    if not results:
        return f"未找到包含 '{keyword}' 的股票"

    lines = [f"🔍 搜索 '{keyword}' 结果:", ""]
    for r in results[:15]:
        code = r.get("Code", "N/A")
        name = r.get("Name", "N/A")
        mkt = r.get("SecurityTypeName", "")
        lines.append(f"- **{code}** — {name} ({mkt})")
    lines.append(f"\n> 共 {len(results)} 条")
    return "\n".join(lines)
