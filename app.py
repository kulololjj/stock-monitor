"""Streamlit web UI for stock monitoring & analysis agent."""
import os
import streamlit as st

if "monitor_started" not in st.session_state:
    from monitor import start_monitor
    start_monitor()
    st.session_state.monitor_started = True

from agent import chat
from models import add_alert, get_all_alerts, deactivate_alert, get_active_alerts
from tools.stock_tools import _sina_fetch, _sn, _is_trading, _resolve

st.set_page_config(page_title="📈 AI 股票助手", page_icon="📈", layout="wide")

# ── Custom CSS: light finance theme + K-line candlestick background ─
st.markdown("""
<style>
    /* 分时图背景 */
    .stApp {
        background:
            url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='900' height='500' viewBox='0 0 900 500'%3E%3Cdefs%3E%3ClinearGradient id='bg' x1='0' y1='0' x2='0' y2='1'%3E%3Cstop offset='0%25' stop-color='%23f8fafc'/%3E%3Cstop offset='60%25' stop-color='%23eef2f7'/%3E%3Cstop offset='100%25' stop-color='%23e2e8f0'/%3E%3C/linearGradient%3E%3C/defs%3E%3Crect width='900' height='500' fill='url(%23bg)'/%3E%3C!-- 网格 --%3E%3Cline x1='0' y1='60' x2='900' y2='60' stroke='%23cbd5e1' stroke-width='0.4'/%3E%3Cline x1='0' y1='140' x2='900' y2='140' stroke='%23cbd5e1' stroke-width='0.4'/%3E%3Cline x1='0' y1='220' x2='900' y2='220' stroke='%23cbd5e1' stroke-width='0.4'/%3E%3Cline x1='0' y1='300' x2='900' y2='300' stroke='%23cbd5e1' stroke-width='0.4'/%3E%3Cline x1='0' y1='380' x2='900' y2='380' stroke='%23cbd5e1' stroke-width='0.4'/%3E%3Cline x1='170' y1='0' x2='170' y2='400' stroke='%23cbd5e1' stroke-width='0.3'/%3E%3Cline x1='340' y1='0' x2='340' y2='400' stroke='%23cbd5e1' stroke-width='0.3'/%3E%3Cline x1='510' y1='0' x2='510' y2='400' stroke='%23cbd5e1' stroke-width='0.3'/%3E%3Cline x1='680' y1='0' x2='680' y2='400' stroke='%23cbd5e1' stroke-width='0.3'/%3E%3Cline x1='850' y1='0' x2='850' y2='400' stroke='%23cbd5e1' stroke-width='0.3'/%3E%3C!-- 时间轴 --%3E%3Ctext x='165' y='415' fill='%2394a3b8' font-size='11' font-family='monospace'%3E09:30%3C/text%3E%3Ctext x='335' y='415' fill='%2394a3b8' font-size='11' font-family='monospace'%3E10:30%3C/text%3E%3Ctext x='505' y='415' fill='%2394a3b8' font-size='11' font-family='monospace'%3E11:30/13:00%3C/text%3E%3Ctext x='675' y='415' fill='%2394a3b8' font-size='11' font-family='monospace'%3E14:00%3C/text%3E%3Ctext x='840' y='415' fill='%2394a3b8' font-size='11' font-family='monospace'%3E15:00%3C/text%3E%3C!-- 昨日收盘线(黄虚线) --%3E%3Cline x1='0' y1='200' x2='900' y2='200' stroke='%23f59e0b' stroke-width='0.8' stroke-dasharray='8,4'/%3E%3Ctext x='855' y='196' fill='%23f59e0b' font-size='10' font-family='monospace'%3E昨收%3C/text%3E%3C!-- 分时价格线(白色蓝边) --%3E%3Cpolyline points='5,195 30,192 55,188 80,175 105,168 130,160 155,165 180,150 205,142 230,145 255,138 280,130 305,125 330,115 355,120 380,110 405,105 430,98 455,102 480,92 505,88 530,95 555,100 580,105 605,115 630,125 655,118 680,112 705,108 730,100 755,95 780,90 805,82 830,78 855,72 880,68 895,65' stroke='%233b82f6' stroke-width='2.2' fill='none' stroke-linejoin='round'/%3E%3Cpolyline points='5,195 30,192 55,188 80,175 105,168 130,160 155,165 180,150 205,142 230,145 255,138 280,130 305,125 330,115 355,120 380,110 405,105 430,98 455,102 480,92 505,88 530,95 555,100 580,105 605,115 630,125 655,118 680,112 705,108 730,100 755,95 780,90 805,82 830,78 855,72 880,68 895,65' stroke='%23fff' stroke-width='4' fill='none' stroke-linejoin='round' opacity='0.5'/%3E%3C!-- 均价线(黄色) --%3E%3Cpolyline points='5,175 80,170 155,165 230,160 305,155 380,150 455,145 530,140 605,135 680,130 755,125 830,120 895,115' stroke='%23f59e0b' stroke-width='1.2' fill='none' stroke-linejoin='round'/%3E%3C!-- 成交量柱(底部) --%3E%3Crect x='5' y='440' width='12' height='30' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='22' y='430' width='12' height='40' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='39' y='445' width='12' height='25' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='56' y='420' width='12' height='50' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='73' y='435' width='12' height='35' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='90' y='410' width='12' height='60' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='107' y='440' width='12' height='30' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='124' y='425' width='12' height='45' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='141' y='450' width='12' height='20' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='158' y='415' width='12' height='55' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='175' y='445' width='12' height='25' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='192' y='405' width='12' height='65' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='209' y='435' width='12' height='35' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='226' y='450' width='12' height='20' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='243' y='428' width='12' height='42' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='260' y='440' width='12' height='30' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='277' y='410' width='12' height='60' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='294' y='448' width='12' height='22' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='311' y='420' width='12' height='50' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='328' y='438' width='12' height='32' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='345' y='442' width='12' height='28' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='362' y='408' width='12' height='62' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='379' y='445' width='12' height='25' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='396' y='418' width='12' height='52' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='413' y='430' width='12' height='40' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='430' y='448' width='12' height='22' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='447' y='405' width='12' height='65' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='464' y='440' width='12' height='30' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='481' y='422' width='12' height='48' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='498' y='438' width='12' height='32' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='515' y='412' width='12' height='58' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='532' y='444' width='12' height='26' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='549' y='418' width='12' height='52' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='566' y='435' width='12' height='35' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='583' y='450' width='12' height='20' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='600' y='408' width='12' height='62' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='617' y='442' width='12' height='28' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='634' y='420' width='12' height='50' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='651' y='448' width='12' height='22' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='668' y='415' width='12' height='55' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='685' y='438' width='12' height='32' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='702' y='444' width='12' height='26' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='719' y='410' width='12' height='60' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='736' y='440' width='12' height='30' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='753' y='425' width='12' height='45' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='770' y='448' width='12' height='22' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='787' y='418' width='12' height='52' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='804' y='438' width='12' height='32' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='821' y='442' width='12' height='28' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='838' y='408' width='12' height='62' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3Crect x='855' y='445' width='12' height='25' fill='%2322c55e' rx='1' opacity='0.7'/%3E%3Crect x='872' y='415' width='12' height='55' fill='%23ef4444' rx='1' opacity='0.7'/%3E%3C/svg%3E") repeat,
            linear-gradient(180deg, #e8f0f6 0%, #dce8f2 25%, #e4ecf5 50%, #d8e4f0 75%, #eaf2f8 100%);
    }

    /* sidebar */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #f5f8fb 0%, #ecf2f8 100%);
        border-right: 1px solid #cddae8;
    }
    [data-testid="stSidebar"] h3 { color: #1e3a5c !important; }
    [data-testid="stSidebar"] .stMarkdown { color: #3d5570; }

    /* index cards */
    .index-card {
        background: linear-gradient(135deg, #ffffff 0%, #fafcfd 100%);
        border-radius: 14px; padding: 16px 18px;
        border: 1px solid #d4e0ed;
        box-shadow: 0 2px 10px rgba(30,60,100,0.06);
        transition: all 0.3s;
    }
    .index-card:hover { box-shadow: 0 4px 18px rgba(30,60,100,0.12); transform: translateY(-1px); }
    .index-name { font-size: 11px; color: #7d94b0; margin-bottom: 2px; letter-spacing: 1px; }
    .index-price { font-size: 22px; font-weight: 700; color: #1a3048; }
    .c-up { font-size: 14px; font-weight: 600; color: #dc2626; }
    .c-down { font-size: 14px; font-weight: 600; color: #16a34a; }

    /* chat */
    [data-testid="stChatMessage"] {
        background: #ffffff; border-radius: 12px;
        border: 1px solid #dce4ef; box-shadow: 0 1px 4px rgba(0,0,0,0.03);
    }

    /* buttons */
    .stButton > button {
        background: #fafcfd; border: 1px solid #cdd8e6; border-radius: 8px;
        color: #3d5570; font-size: 13px; transition: all 0.15s;
    }
    .stButton > button:hover {
        background: #eaf2fa; border-color: #5b8cc9; color: #1a3048;
    }

    /* form */
    [data-testid="stForm"] {
        background: #f4f7fb; border-radius: 12px;
        border: 1px solid #d9e3f0; padding: 12px;
    }
    [data-testid="stForm"] button {
        background: linear-gradient(135deg, #4a90d9 0%, #357abd 100%) !important;
        border: none !important; border-radius: 8px !important;
        color: #fff !important; font-weight: 600 !important;
    }

    /* inputs — match chat message style */
    .stTextInput input, .stSelectbox > div[data-baseweb="select"] > div {
        background: #ffffff !important;
        border: 1px solid #dce4ef !important;
        border-radius: 10px !important;
        color: #1a3048 !important;
        box-shadow: 0 1px 4px rgba(0,0,0,0.03) !important;
    }
    .stTextInput input:focus { border-color: #4a90d9 !important; box-shadow: 0 0 0 2px rgba(74,144,217,0.15) !important; }

    /* 去掉所有点击时的红色/默认聚焦边框 */
    input:focus, textarea:focus, [data-baseweb="input"]:focus, [data-baseweb="textarea"]:focus {
        outline: none !important;
    }
    input:focus-visible, textarea:focus-visible {
        outline: none !important;
    }

    /* 全局透明 */
    body { background: transparent !important; }
    [data-testid="stAppViewContainer"],
    [data-testid="stAppViewContainer"] > section > div {
        background: transparent !important;
    }

    /* 仅聊天消息和输入框是白色 */
    [data-testid="stChatMessage"],
    [data-testid="stChatInput"] textarea {
        background: #ffffff !important;
    }

    /* chat input */
    [data-testid="stChatInput"] textarea {
        border: 1px solid #dce4ef !important;
        border-radius: 12px !important;
        box-shadow: 0 1px 6px rgba(0,0,0,0.04) !important;
        color: #1a3048 !important;
    }
    [data-testid="stChatInput"] textarea:focus {
        border-color: #4a90d9 !important;
        box-shadow: 0 0 0 3px rgba(74,144,217,0.12) !important;
        outline: none !important;
    }
    [data-testid="stChatInput"] textarea:focus-visible {
        outline: none !important;
    }

    /* 干掉 Streamlit BaseWeb 的红色聚焦框 — chat input 外层容器 */
    [data-testid="stChatInput"] [data-baseweb="base-input"]:focus-within,
    [data-testid="stChatInput"] [data-baseweb="base-input"]:focus,
    [data-testid="stChatInput"] [data-baseweb="input"]:focus-within,
    [data-testid="stChatInput"] [data-baseweb="input"]:focus {
        outline: none !important;
        border-color: transparent !important;
        box-shadow: none !important;
    }
    [data-testid="stChatInput"] [data-baseweb="base-input"] {
        border-color: transparent !important;
        box-shadow: none !important;
    }
    [data-testid="stChatInput"] > div {
        outline: none !important;
    }
    [data-testid="stChatInput"] > div:focus-within {
        outline: none !important;
        box-shadow: none !important;
        border-color: transparent !important;
    }

    /* form submit */
    [data-testid="stForm"] button[kind="primary"] {
        box-shadow: 0 2px 8px rgba(74,144,217,0.25) !important;
    }

    /* tables */
    .stMarkdown table { border-collapse: collapse; width: 100%; }
    .stMarkdown th {
        background: linear-gradient(180deg, #4a90d9, #357abd);
        color: #fff; padding: 7px 10px; font-weight: 600; font-size: 13px;
    }
    .stMarkdown td { padding: 7px 10px; border-bottom: 1px solid #e8eef6; font-size: 13px; }

    h1, h2, h3 { color: #1a3048 !important; }
    h1 { font-weight: 800 !important; }

    .alert-item {
        background: #ffffff; border-radius: 8px; padding: 7px 10px;
        margin-bottom: 3px; border: 1px solid #e0e8f2;
        font-size: 12px; color: #3d5570;
    }
    [data-testid="stAlert"] {
        background: #e5eff9; border-radius: 10px; border: 1px solid #c0d6f0;
    }
</style>
""", unsafe_allow_html=True)

# ── Top: Market Index Cards (Sina API) ──────────────────────────

indices = {
    "上证指数": "sh000001", "深证成指": "sz399001",
    "创业板指": "sz399006", "科创50": "sh000688",
}

sina_data = _sina_fetch(list(indices.values()))

cols = st.columns(4)
for i, (name, code) in enumerate(indices.items()):
    with cols[i]:
        if code in sina_data and sina_data[code] and len(sina_data[code]) > 3:
            d = sina_data[code]
            price = float(d[2])
            pre = float(d[3])
            chg = (price - pre) / pre * 100 if pre else 0
            arrow = "▲" if chg > 0 else "▼" if chg < 0 else "─"
            sign = "+" if chg >= 0 else ""
            cls = "c-up" if chg >= 0 else "c-down"
            st.markdown(f"""
            <div class="index-card">
                <div class="index-name">{name}</div>
                <div class="index-price">{price:.2f}</div>
                <div class="{cls}">{arrow} {sign}{chg:.2f}%</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown(f"""
            <div class="index-card">
                <div class="index-name">{name}</div>
                <div class="index-price" style="font-size:16px;color:#99a8bb">—</div>
            </div>
            """, unsafe_allow_html=True)

trading = _is_trading()
st.caption(f"⏱ 刷新页面获取最新数据 · {'🟢 交易中' if trading else '⚪ 已收盘'} · 新浪财经")

st.markdown("<br>", unsafe_allow_html=True)

# ── sidebar ──────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ 状态")
    ds = "🟢 DeepSeek" if os.getenv("DEEPSEEK_API_KEY") else "⚪ DeepSeek"
    if os.getenv("SERVERCHAN_KEY"):
        notify = "🟢 微信"
    else:
        notify = "⚪ 通知未配"
    st.caption(f"{ds}　{notify}　🔔 {len(get_active_alerts())} 提醒")

    st.markdown("---")
    st.markdown("**⚡ 快速查询**")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("🏦 大盘", use_container_width=True):
            st.session_state.messages = [{"role": "user", "content": "今天大盘怎么样"}]; st.rerun()
        if st.button("🔋 比亚迪", use_container_width=True):
            st.session_state.messages = [{"role": "user", "content": "比亚迪最近的K线走势"}]; st.rerun()
    with c2:
        if st.button("🍶 茅台", use_container_width=True):
            st.session_state.messages = [{"role": "user", "content": "查询贵州茅台"}]; st.rerun()
        if st.button("🔍 搜索", use_container_width=True):
            st.session_state.messages = [{"role": "user", "content": "帮我搜一下新能源股票"}]; st.rerun()

    st.markdown("---")
    st.markdown("### 🔔 设置提醒")
    with st.form("alert_form"):
        alert_stock = st.text_input("股票", placeholder="代码/名称, 如 600519")
        c1, c2 = st.columns(2)
        with c1:
            alert_price = st.text_input("价格", placeholder="目标价", label_visibility="collapsed")
        with c2:
            alert_dir = st.selectbox("条件",
                ["price_below", "price_above", "change_pct"],
                format_func=lambda x: {"price_below": "📉跌破", "price_above": "📈涨破", "change_pct": "📊涨跌±%"}[x],
                label_visibility="collapsed")
        if st.form_submit_button("🔔 添加提醒", use_container_width=True):
            if not alert_stock or not alert_price:
                st.error("请填写完整")
            else:
                try:
                    r = _resolve(alert_stock)
                    if not r:
                        st.error(f"未找到 '{alert_stock}'")
                    else:
                        add_alert(r[0], r[1], alert_dir, float(alert_price), "")
                        st.success(f"✅ {r[1]} 已添加"); st.rerun()
                except ValueError:
                    st.error("价格格式错误")

    alerts = get_all_alerts()
    if alerts:
        st.markdown("---")
        st.markdown(f"### 📋 提醒列表")
        for a in alerts:
            s = "🟢" if a["active"] else "⚫"
            cm = {"price_above": "涨破", "price_below": "跌破", "change_pct": "涨跌幅±"}
            ct = cm.get(a["condition_type"], a["condition_type"])
            st.markdown(
                f'<div class="alert-item">{s} <b>{a["stock_name"]}</b> '
                f'({a["stock_code"]}) {ct} ¥{a["threshold"]:.2f}</div>',
                unsafe_allow_html=True,
            )

    st.markdown("---")
    if st.button("🧹 清空对话", use_container_width=True):
        st.session_state.messages = []; st.rerun()

# ── Main: Chat ──────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []

if not st.session_state.messages:
    st.info("👋 试试说：\"查询贵州茅台\" / \"今天大盘怎么样\" / \"帮我分析比亚迪走势\"")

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
                response = chat(user_msg, history=st.session_state.messages[:-1])
                st.markdown(response)
                st.session_state.messages.append({"role": "assistant", "content": response})
            except Exception as e:
                st.error(f"❌ {e}")
