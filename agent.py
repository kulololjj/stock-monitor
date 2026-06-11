"""LangChain agent for stock monitoring & analysis."""
import os
from datetime import datetime

from pathlib import Path
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

from tools.stock_tools import get_realtime_price, get_kline, get_market_overview, search_stock

load_dotenv(Path(__file__).parent / ".env")


def _build_system_prompt() -> str:
    today = datetime.now().strftime("%Y年%m月%d日")
    weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][datetime.now().weekday()]
    return f"""你是一个专业的股票监控与分析助手。今天是{today}（{weekday}）。

## 核心能力
1. **get_realtime_price_tool** — 查询个股实时行情（价格、涨跌幅、成交量）
2. **get_kline_tool** — 获取历史K线数据（日线/周线/月线）
3. **get_market_overview_tool** — 查看市场大盘概况
4. **search_stock_tool** — 按名称或代码搜索股票

## 规则
- 查询股票时优先用代码（6位数字），如不确定则先用 search 搜
- 返回数据用表格展示，关键数字加粗
- 用户问"大盘"时用 get_market_overview_tool
- 用户问"走势""K线""趋势"时用 get_kline_tool
- 用中文回复，简洁直接
- A股交易时间：周一至周五 9:30-11:30, 13:00-15:00
- 如果当前不在交易时间内，提醒用户数据可能是收盘价

## 分析能力
- 看到K线数据可以分析短期趋势（MA5/MA10排列）
- 看到涨跌幅可以判断强弱（>3%为强势，< -3%为弱势）
- 看到成交量可以判断活跃度
"""


@tool
def get_realtime_price_tool(query: str) -> str:
    """查询个股实时行情。query 可以是股票名称（如'贵州茅台'）或6位代码（如'600519'）。"""
    return get_realtime_price(query)


@tool
def get_kline_tool(query: str, period: str = "daily", days: int = 20) -> str:
    """获取历史K线。query 为名称或代码；period: daily/weekly/monthly；days: 天数。"""
    return get_kline(query, period, days)


@tool
def get_market_overview_tool() -> str:
    """查看市场大盘概况：上证指数、深证成指、创业板指、科创50 的实时数据。"""
    return get_market_overview()


@tool
def search_stock_tool(keyword: str) -> str:
    """按关键词搜索股票，返回匹配的股票代码和名称列表。"""
    return search_stock(keyword)


def get_agent():
    """Create a fresh agent with current date."""
    llm = ChatOpenAI(
        model="deepseek-v4-flash",
        temperature=0.3,
        api_key=os.getenv("DEEPSEEK_API_KEY"),
        base_url="https://api.deepseek.com/v1",
    )
    tools = [get_realtime_price_tool, get_kline_tool, get_market_overview_tool, search_stock_tool]
    return create_agent(llm, tools, system_prompt=_build_system_prompt())


MEMORY_SIZE = 10


def chat(message: str, history: list[dict] | None = None) -> str:
    """Send a message and get the response text."""
    agent = get_agent()
    msg_list = []

    if history:
        for m in history[-MEMORY_SIZE:]:
            if m["role"] == "user":
                msg_list.append(HumanMessage(content=m["content"]))
            elif m["role"] == "assistant":
                msg_list.append(AIMessage(content=m["content"]))

    msg_list.append(HumanMessage(content=message))

    result = agent.invoke(
        {"messages": msg_list},
        config={"recursion_limit": 10},
    )
    for msg in reversed(result.get("messages", [])):
        if isinstance(msg, AIMessage) and msg.content:
            return msg.content
    return "抱歉，无法处理你的请求，请重试。"
