"""Background price monitor — APScheduler + 微信(Server酱) / 邮件通知."""
import os
import smtplib
import subprocess
import time
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv

from tools.stock_tools import _resolve, _curl, EASTMONEY_KLINE

load_dotenv(Path(__file__).parent / ".env")

# ── config ──────────────────────────────────────────────────────
CHECK_INTERVAL_MINUTES = 5
COOLDOWN_HOURS = 2
TRADING_ONLY = True

# Server酱 (微信推送)
SERVERCHAN_KEY = os.getenv("SERVERCHAN_KEY", "")

# SMTP (邮件备用)
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.qq.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")

_scheduler: BackgroundScheduler | None = None


# ── price fetcher ────────────────────────────────────────────────

def _get_current_price(code: str, market: str) -> float | None:
    """Get latest price for a stock."""
    secid = f"{market}.{code}"
    today = datetime.now().strftime("%Y%m%d")
    before = (datetime.now() - timedelta(days=3)).strftime("%Y%m%d")
    url = (f"{EASTMONEY_KLINE}?secid={secid}&klt=101&fqt=1"
           f"&beg={before}&end={today}&lmt=1"
           f"&fields1=f1,f2,f3,f4,f5,f6"
           f"&fields2=f51,f52,f53,f54,f55,f56,f57")
    data = _curl(url)
    if data:
        klines = data.get("data", {}).get("klines", [])
        if klines:
            return float(klines[-1].split(",")[2])
    return None


# ── notification ─────────────────────────────────────────────────

def _send_wechat(title: str, body: str) -> bool:
    """Send via Server酱 (微信推送)."""
    if not SERVERCHAN_KEY:
        return False
    try:
        desp = body.replace("\n", "<br>")
        url = f"https://sctapi.ftqq.com/{SERVERCHAN_KEY}.send"
        r = subprocess.run(
            ["curl", "-s", url, "--data", f"title={title}&desp={desp}",
             "--connect-timeout", "10"],
            capture_output=True, text=True, timeout=15,
        )
        print(f"[monitor] WeChat push: {title} — {r.stdout[:80]}")
        return "success" in r.stdout.lower() or r.returncode == 0
    except Exception as e:
        print(f"[monitor] WeChat failed: {e}")
        return False


def _send_email(to: str, subject: str, body: str) -> bool:
    """Send via SMTP email."""
    if not SMTP_USER or not SMTP_PASS:
        return False
    try:
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = SMTP_USER
        msg["To"] = to

        if SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=10)
        else:
            server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10)
            server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.sendmail(SMTP_USER, [to], msg.as_string())
        server.quit()
        print(f"[monitor] Email sent: {subject}")
        return True
    except Exception as e:
        print(f"[monitor] Email failed: {e}")
        return False


def _notify(title: str, body: str, email: str = "") -> bool:
    """Send notification. Try WeChat first, fallback to email."""
    if _send_wechat(title, body):
        return True
    if email:
        return _send_email(email, title, body)
    return False


# ── check logic ──────────────────────────────────────────────────

def _is_trading_time() -> bool:
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    t = now.hour * 60 + now.minute
    return (570 <= t < 690) or (780 <= t < 900)


def check_all_alerts():
    """Check all active alerts and notify if conditions are met."""
    if TRADING_ONLY and not _is_trading_time():
        return

    from models import get_active_alerts, mark_triggered

    alerts = get_active_alerts()
    if not alerts:
        return

    print(f"[monitor] Checking {len(alerts)} alerts...")
    now = datetime.now()

    for alert in alerts:
        aid = alert["id"]
        code = alert["stock_code"]
        name = alert["stock_name"]
        ctype = alert["condition_type"]
        threshold = alert["threshold"]
        email = alert["email"]

        # cooldown check
        last = alert.get("last_triggered")
        if last:
            try:
                lt = datetime.fromisoformat(last)
                if (now - lt).total_seconds() < COOLDOWN_HOURS * 3600:
                    continue
            except (ValueError, TypeError):
                pass

        # get market
        market = "1" if code.startswith(("6", "9")) else "0"
        price = _get_current_price(code, market)
        if price is None:
            continue

        # evaluate condition
        triggered = False
        direction = ""
        if ctype == "price_above" and price > threshold:
            triggered = True
            direction = "涨破"
        elif ctype == "price_below" and price < threshold:
            triggered = True
            direction = "跌破"
        elif ctype == "change_pct":
            # 取前一天收盘价算涨跌幅
            pre_price = _get_prev_close(code, market)
            if pre_price:
                chg = (price - pre_price) / pre_price * 100
                if abs(chg) > abs(threshold):
                    triggered = True
                    direction = f"涨跌幅超{threshold}%"

        if triggered:
            subject = f"📈 股票提醒: {name}({code}) {direction} ¥{price:.2f}"
            body = (
                f"{name} ({code})\n"
                f"当前价格: ¥{price:.2f}\n"
                f"触发条件: {direction}\n"
                f"目标阈值: ¥{threshold}\n"
                f"触发时间: {now.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"\n—— 股票监控助手"
            )
            _notify(subject, body, email)
            mark_triggered(aid)
            print(f"[monitor] ALERT #{aid}: {name} {direction} ¥{price:.2f}")


def _get_prev_close(code: str, market: str) -> float | None:
    """Get previous close price."""
    secid = f"{market}.{code}"
    before = (datetime.now() - timedelta(days=5)).strftime("%Y%m%d")
    today = datetime.now().strftime("%Y%m%d")
    url = (f"{EASTMONEY_KLINE}?secid={secid}&klt=101&fqt=1"
           f"&beg={before}&end={today}&lmt=2"
           f"&fields1=f1,f2,f3,f4,f5,f6"
           f"&fields2=f51,f52,f53,f54,f55,f56,f57")
    data = _curl(url)
    if data:
        klines = data.get("data", {}).get("klines", [])
        if len(klines) >= 2:
            return float(klines[-2].split(",")[2])
        elif klines:
            return float(klines[0].split(",")[2])
    return None


# ── scheduler ────────────────────────────────────────────────────

def start_monitor():
    """Start background scheduler."""
    global _scheduler
    if _scheduler is not None:
        return

    _scheduler = BackgroundScheduler()
    _scheduler.add_job(
        check_all_alerts,
        "interval",
        minutes=CHECK_INTERVAL_MINUTES,
        id="stock_monitor",
        name="Stock price monitor",
        next_run_time=None,  # start immediately
    )
    _scheduler.start()
    print(f"[monitor] Started — checking every {CHECK_INTERVAL_MINUTES} min")


def stop_monitor():
    """Stop background scheduler."""
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        print("[monitor] Stopped")
