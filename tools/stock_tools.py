"""Stock data tools — 新浪财经实时 + 东方财富K线/搜索."""
import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

# ── constants ───────────────────────────────────────────────────
EASTMONEY_KLINE = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
SEARCH_API = "https://searchapi.eastmoney.com/api/suggest/get"
SEARCH_TOKEN = "D43BF722C8E33BDC906FB84D85E326E8"
SINA_API = "http://hq.sinajs.cn/list="


def _sina_fetch(codes: list[str]) -> dict[str, list[str]]:
    """Fetch real-time data from Sina. codes like ['sh600519','sz000001','sh000001'].
    Returns {code: [name, open, price, pre_close, high, low, volume, amount, ...]}"""
    query = ",".join(codes)
    try:
        r = subprocess.run(
            ["curl", "-s", f"{SINA_API}{query}", "--connect-timeout", "8",
             "-H", "Referer: https://finance.sina.com.cn"],
            capture_output=True, timeout=15,
        )
        raw = r.stdout.decode("gbk", errors="replace")
        result = {}
        for line in raw.strip().split("\n"):
            if '"' not in line:
                continue
            # "var hq_str_sh600519="数据"
            code_part = line.split("=")[0].replace("var hq_str_", "")
            data_str = line.split('"')[1] if '"' in line else ""
            result[code_part] = data_str.split(",")
        return result
    except Exception:
        return {}


def _sn(code: str) -> str:
    """Convert 6-digit code to Sina format: sh600519 / sz000001."""
    return f"sh{code}" if code.startswith(("6", "9")) else f"sz{code}"


# ── resolve ─────────────────────────────────────────────────────

def _resolve(query: str) -> tuple[str, str] | None:
    """Resolve name/code → (code, name)."""
    q = query.strip()
    if q.isdigit() and len(q) == 6:
        # try Sina to get name
        data = _sina_fetch([_sn(q)])
        sn_key = _sn(q)
        if sn_key in data and data[sn_key]:
            return q, data[sn_key][0]
        return q, q
    # search via eastmoney
    encoded = quote(q, safe="")
    url = f"{SEARCH_API}?input={encoded}&type=14&token={SEARCH_TOKEN}&count=5"
    try:
        r = subprocess.run(
            ["curl", "-s", url, "--connect-timeout", "10",
             "-H", "User-Agent: Mozilla/5.0"],
            capture_output=True, text=True, timeout=15,
        )
        data = json.loads(r.stdout) if r.stdout.strip() else {}
        results = data.get("QuotationCodeTable", {}).get("Data", [])
        if results:
            r0 = results[0]
            return r0.get("Code", q), r0.get("Name", q)
    except Exception:
        pass
    return None


def _is_trading() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    t = now.hour * 60 + now.minute
    return (570 <= t < 690) or (780 <= t < 900)


# ── public tools ────────────────────────────────────────────────

def get_realtime_price(query: str) -> str:
    """Get real-time stock price by name or code. Data source: Sina."""
    resolved = _resolve(query)
    if not resolved:
        return f"未找到股票 '{query}'"

    code, name = resolved
    sn_code = _sn(code)
    data = _sina_fetch([sn_code])

    if sn_code not in data or not data[sn_code] or not data[sn_code][0]:
        return f"查询 {name}({code}) 失败，请重试"

    d = data[sn_code]
    # Sina fields: 0=name, 1=open, 2=close/price, 3=pre_close, 4=high, 5=low
    price = float(d[2]) if len(d) > 2 else 0
    open_p = float(d[1]) if len(d) > 1 else 0
    pre_close = float(d[3]) if len(d) > 3 else 0
    high = float(d[4]) if len(d) > 4 else 0
    low = float(d[5]) if len(d) > 5 else 0
    chg_amt = price - pre_close
    chg_pct = (chg_amt / pre_close * 100) if pre_close else 0
    volume = float(d[7]) / 100 if len(d) > 7 and d[7] else 0  # 手
    amount = float(d[8]) / 10000 if len(d) > 8 and d[8] else 0  # 万 → 亿
    amp = (high - low) / pre_close * 100 if pre_close else 0

    arrow = "🔺" if chg_pct > 0 else "🔻" if chg_pct < 0 else "➖"

    lines = [
        f"📈 **{name}** ({code})",
        "",
        "| 指标 | 数值 |",
        "|------|------|",
        f"| 最新价 | **¥{price:.2f}** {arrow} |",
        f"| 涨跌幅 | **{chg_pct:+.2f}%** ({chg_amt:+.2f}) |",
        f"| 今开 / 昨收 | ¥{open_p:.2f} / ¥{pre_close:.2f} |",
        f"| 最高 / 最低 | ¥{high:.2f} / ¥{low:.2f} |",
        f"| 振幅 | {amp:.2f}% |",
    ]
    if volume:
        lines.append(f"| 成交量 | {volume:.0f} 手 |")
    if amount:
        lines.append(f"| 成交额 | {amount:.4f} 亿 |")
    trading = "🟢 交易中" if _is_trading() else "⚪ 已收盘"
    lines.append(f"\n> 📡 新浪财经 · {datetime.now().strftime('%H:%M:%S')} · {trading}")
    return "\n".join(lines)


def get_kline(query: str, period: str = "daily", days: int = 20) -> str:
    """Get historical K-line via eastmoney. period: daily/weekly/monthly."""
    resolved = _resolve(query)
    if not resolved:
        return f"未找到股票 '{query}'"

    code, name = resolved
    market = "1" if code.startswith(("6", "9")) else "0"
    secid = f"{market}.{code}"
    period_map = {"daily": "101", "weekly": "102", "monthly": "103"}
    klt = period_map.get(period, "101")
    beg = (datetime.now() - timedelta(days=days * 4 + 100)).strftime("%Y%m%d")
    end = datetime.now().strftime("%Y%m%d")

    url = (f"{EASTMONEY_KLINE}?secid={secid}&klt={klt}&fqt=1"
           f"&beg={beg}&end={end}&lmt={days}"
           f"&fields1=f1,f2,f3,f4,f5,f6"
           f"&fields2=f51,f52,f53,f54,f55,f56,f57")
    try:
        r = subprocess.run(
            ["curl", "-s", url, "--connect-timeout", "10",
             "-H", "User-Agent: Mozilla/5.0"],
            capture_output=True, text=True, timeout=18,
        )
        data = json.loads(r.stdout) if r.stdout.strip() else {}
    except Exception:
        return f"查询 {name}({code}) K线失败 — 数据源暂时不可用"

    klines = data.get("data", {}).get("klines", [])
    if not klines:
        return f"{name}({code}) 暂无K线数据"

    parsed = []
    for line in klines[-days:]:
        parts = line.split(",")
        if len(parts) >= 6:
            parsed.append({
                "date": parts[0][-5:], "open": float(parts[1]),
                "close": float(parts[2]), "high": float(parts[3]),
                "low": float(parts[4]), "vol": float(parts[5]) / 10000,
                "chg": float(parts[6]) if len(parts) > 6 else 0,
            })

    lines = [
        f"📊 **{name}** ({code}) 近{len(parsed)}K",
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
    """Get major indices via Sina."""
    codes = ["sh000001", "sz399001", "sz399006", "sh000688"]
    names = ["上证指数", "深证成指", "创业板指", "科创50"]
    data = _sina_fetch(codes)

    lines = ["📊 **市场概览**", "",
             "| 指数 | 最新 | 涨跌幅 |",
             "|------|------|--------|"]
    for i, code in enumerate(codes):
        if code in data and data[code] and len(data[code]) > 3:
            d = data[code]
            price = float(d[2])
            pre = float(d[3]) if len(d) > 3 else price
            chg = (price - pre) / pre * 100 if pre else 0
            arrow = "🔺" if chg > 0 else "🔻" if chg < 0 else "➖"
            lines.append(f"| {names[i]} | {price:.2f} | {arrow} {chg:+.2f}% |")

    trading = "🟢 交易中" if _is_trading() else "⚪ 已收盘"
    lines.append(f"\n> 📡 新浪财经 · {datetime.now().strftime('%H:%M:%S')} · {trading}")
    return "\n".join(lines)


def search_stock(keyword: str) -> str:
    """Search stocks by name or code."""
    encoded = quote(keyword.strip(), safe="")
    url = f"{SEARCH_API}?input={encoded}&type=14&token={SEARCH_TOKEN}&count=15"
    try:
        r = subprocess.run(
            ["curl", "-s", url, "--connect-timeout", "10",
             "-H", "User-Agent: Mozilla/5.0"],
            capture_output=True, text=True, timeout=15,
        )
        data = json.loads(r.stdout) if r.stdout.strip() else {}
    except Exception:
        return f"搜索 '{keyword}' 失败"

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
