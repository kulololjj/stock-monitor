"""Streamlit web UI for stock monitoring & analysis agent."""
import os
import streamlit as st

# Start monitor on first run
if "monitor_started" not in st.session_state:
    from monitor import start_monitor
    start_monitor()
    st.session_state.monitor_started = True

from agent import chat
from models import add_alert, get_all_alerts, deactivate_alert, get_active_alerts
from tools.stock_tools import _curl, EASTMONEY_KLINE, _is_trading, _resolve
from datetime import datetime, timedelta

st.set_page_config(page_title="📈 AI 股票助手", page_icon="📈", layout="wide")

# ── Custom CSS ──────────────────────────────────────────────────
st.markdown("""
<style>
    /* 整体 */
    .stApp { background: linear-gradient(180deg, #0a0e17 0%, #1a1f2e 100%); }

    /* 指数卡片 */
    .index-card {
        background: linear-gradient(135deg, #1a1f35 0%, #222840 100%);
        border-radius: 16px; padding: 18px 20px;
        border: 1px solid #2a3048;
        box-shadow: 0 4px 24px rgba(0,0,0,0.3);
        transition: all 0.3s ease;
    }
    .index-card:hover { border-color: #4a6090; transform: translateY(-2px); }

    .index-name { font-size: 13px; color: #8890a8; margin-bottom: 6px; letter-spacing: 0.5px; }
    .index-price { font-size: 26px; font-weight: 700; color: #e8ecf4; }
    .index-change-up { font-size: 16px; font-weight: 600; color: #ff4757; }
    .index-change-down { font-size: 16px; font-weight: 600; color: #2ed573; }

    /* 侧边栏 */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0d1117 0%, #161b22 100%);
        border-right: 1px solid #21262d;
    }
    [data-testid="stSidebar"] .stMarkdown { color: #c9d1d9; }

    /* 按钮 */
    .stButton > button {
        background: linear-gradient(135deg, #1e2433 0%, #2a3142 100%);
        border: 1px solid #363d52; border-radius: 10px;
        color: #c9d1d9; font-size: 14px;
        transition: all 0.2s;
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #2a3142 0%, #363d52 100%);
        border-color: #5865f2; color: #fff;
    }

    /* 表单 */
    [data-testid="stForm"] {
        background: #161b22; border-radius: 12px;
        border: 1px solid #21262d; padding: 16px;
    }
    [data-testid="stForm"] button {
        background: linear-gradient(135deg, #5865f2 0%, #4752c4 100%) !important;
        border: none !important; border-radius: 10px !important;
        color: #fff !important; font-weight: 600 !important;
    }

    /* 输入框 */
    .stTextInput input {
        background: #0d1117; border: 1px solid #30363d;
        border-radius: 8px; color: #c9d1d9;
    }
    .stSelectbox div { background: #0d1117; border-color: #30363d; }

    /* 聊天 */
    [data-testid="stChatMessage"] {
        background: #161b22; border-radius: 12px;
        border: 1px solid #21262d;
    }

    /* 标题 */
    h1 { color: #e8ecf4 !important; font-weight: 800 !important; letter-spacing: -0.5px; }
    h3 { color: #c9d1d9 !important; }

    /* 红线/绿线 */
    .red { color: #ff4757; } .green { color: #2ed573; }

    /* 提醒 item */
    .alert-item {
        background: #161b22; border-radius: 10px; padding: 10px 14px;
        margin-bottom: 6px; border: 1px solid #21262d;
        font-size: 13px; color: #c9d1d9;
    }
</style>
""", unsafe_allow_html=True)

# ── Top: Market Index Cards ─────────────────────────────────────
def _fetch_index_card(secid: str) -> dict:
    today = datetime.now().strftime("%Y%m%d")
    before = (datetime.now() - timedelta(days=6)).strftime("%Y%m%d")
    url = (f"{EASTMONEY_KLINE}?secid={secid}&klt=101&fqt=1"
           f"&beg={before}&end={today}&lmt=2"
           f"&fields1=f1,f2,f3,f4,f5,f6"
           f"&fields2=f51,f52,f53,f54,f55,f56,f57")
    data = _curl(url)
    if data:
        klines = data.get("data", {}).get("klines", [])
        if klines:
            parts = klines[-1].split(",")
            close = float(parts[2])
            pre = close
            if len(klines) >= 2:
                pre = float(klines[-2].split(",")[2])
            chg = (close - pre) / pre * 100 if pre else 0
            return {"price": close, "chg": chg, "amount": float(parts[6]) if len(parts) > 6 else 0}
    return {}

indices = {
    "上证指数": "1.000001", "深证成指": "0.399001",
    "创业板指": "0.399006", "科创50": "1.000688",
}

if "index_cache" not in st.session_state:
    st.session_state.index_cache = {}

# Only refresh every 10s
import time as _time
if _time.time() - st.session_state.get("index_ts", 0) > 10:
    for name, secid in indices.items():
        st.session_state.index_cache[name] = _fetch_index_card(secid)
    st.session_state.index_ts = _time.time()

cols = st.columns(4)
for i, (name, data) in enumerate(st.session_state.index_cache.items()):
    with cols[i]:
        if data:
            price = data["price"]
            chg = data["chg"]
            arrow = "▲" if chg > 0 else "▼" if chg < 0 else "─"
            color_class = "red" if chg >= 0 else "green"
            chg_class = "index-change-up" if chg >= 0 else "index-change-down"
            st.markdown(f"""
            <div class="index-card">
                <div class="index-name">{name}</div>
                <div class="index-price">{price:.2f}</div>
                <div class="{chg_class}">{arrow} {abs(chg):.2f}%</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown(f"""
            <div class="index-card">
                <div class="index-name">{name}</div>
                <div class="index-price">—</div>
            </div>
            """, unsafe_allow_html=True)

# auto-refresh every 30s
st.markdown("""
<script>
    setTimeout(function(){ window.location.reload(); }, 30000);
</script>
""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── sidebar ──────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ 系统状态")
    ds = "🟢 DeepSeek" if os.getenv("DEEPSEEK_API_KEY") else "⚪ DeepSeek"
    if os.getenv("SERVERCHAN_KEY"):
        notify = "🟢 微信推送"
    elif os.getenv("SMTP_USER"):
        notify = "🟢 邮件"
    else:
        notify = "⚪ 通知未配"
    active_count = len(get_active_alerts())
    trading = "🟢 交易中" if _is_trading() else "⚪ 已收盘"
    st.caption(f"{ds}　{notify}　🔔 {active_count}提醒　{trading}")

    st.markdown("---")

    # ── Quick Watch ────────────────────────────────────────────
    st.markdown("**⚡ 快速查询**")
    quick_col1, quick_col2 = st.columns(2)
    with quick_col1:
        if st.button("🏦 大盘", use_container_width=True):
            st.session_state.messages = [{"role": "user", "content": "今天大盘怎么样"}]
            st.rerun()
        if st.button("🍶 茅台", use_container_width=True):
            st.session_state.messages = [{"role": "user", "content": "查询贵州茅台"}]
            st.rerun()
    with quick_col2:
        if st.button("🔋 比亚迪", use_container_width=True):
            st.session_state.messages = [{"role": "user", "content": "比亚迪最近的K线走势"}]
            st.rerun()
        if st.button("🔍 搜索", use_container_width=True):
            st.session_state.messages = [{"role": "user", "content": "帮我搜一下新能源股票"}]
            st.rerun()

    st.markdown("---")

    # ── Price Alert Form ───────────────────────────────────────
    st.markdown("### 🔔 设置价格提醒")
    with st.form("alert_form"):
        alert_stock = st.text_input("股票", placeholder="代码或名称，如 600519")
        c1, c2 = st.columns([3, 2])
        with c1:
            alert_price = st.text_input("目标价 (¥)", placeholder="1500")
        with c2:
            alert_dir = st.selectbox(
                "条件", ["price_below", "price_above", "change_pct"],
                format_func=lambda x: {"price_below": "📉 跌破", "price_above": "📈 涨破", "change_pct": "📊 涨跌幅±"}[x],
                label_visibility="collapsed",
            )
        submitted = st.form_submit_button("🔔 添加提醒", use_container_width=True)

        if submitted:
            if not alert_stock or not alert_price:
                st.error("请填写股票和价格")
            else:
                try:
                    resolved = _resolve(alert_stock)
                    if not resolved:
                        st.error(f"未找到 '{alert_stock}'")
                    else:
                        code, name, _ = resolved
                        add_alert(code, name, alert_dir, float(alert_price), "")
                        st.success(f"✅ {name} 已添加")
                        st.rerun()
                except ValueError:
                    st.error("价格格式错误")

    st.markdown("---")

    # ── Active Alerts ──────────────────────────────────────────
    alerts = get_all_alerts()
    if alerts:
        st.markdown(f"### 📋 提醒列表 ({len(alerts)})")
        for a in alerts:
            status = "🟢" if a["active"] else "⚫"
            cmap = {"price_above": "涨破", "price_below": "跌破", "change_pct": "涨跌幅±"}
            ctype = cmap.get(a["condition_type"], a["condition_type"])
            st.markdown(
                f'<div class="alert-item">{status} <b>{a["stock_name"]}</b> '
                f'({a["stock_code"]}) {ctype} ¥{a["threshold"]:.2f}</div>',
                unsafe_allow_html=True,
            )

    st.markdown("---")
    if st.button("🧹 清空对话", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# ── Main: Chat ──────────────────────────────────────────────────
st.markdown("### 💬 AI 对话")
if "messages" not in st.session_state:
    st.session_state.messages = []

# Welcome message
if not st.session_state.messages:
    st.info("👋 试试说：\"查询贵州茅台\" / \"今天大盘怎么样\" / \"帮我分析比亚迪最近走势\"")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("输入股票代码或问题..."):
    st.session_state.messages.append({"role": "user", "content": prompt})

if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
    user_msg = st.session_state.messages[-1]["content"]
    with st.chat_message("assistant"):
        with st.spinner("查询中..."):
            try:
                history = st.session_state.messages[:-1]
                response = chat(user_msg, history=history)
                st.markdown(response)
                st.session_state.messages.append({"role": "assistant", "content": response})
            except Exception as e:
                st.error(f"❌ {e}")
