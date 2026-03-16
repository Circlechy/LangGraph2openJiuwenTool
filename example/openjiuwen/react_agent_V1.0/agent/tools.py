"""
工具函数
"""

import httpx
from typing import Any, Dict, Optional
from openjiuwen.core.foundation.tool import tool

from .config import *

@tool(name="calculator", description="用于数学加减乘除计算")
def calculator(expression: str) -> str:
    """用于数学加减乘除计算"""
    try:
        result = eval(expression, {'__builtins__': {}}, {})
        return str(result)
    except Exception as e:
        return f'计算失败：{e}'

@tool(name="weather", description="按城市+自然语言日期查天气（使用心知天气API）")
def weather(params: str) -> str:
    """按城市+自然语言日期查天气（使用心知天气API）"""
    try:
        city = params.split(' ')[0]
        date = params.split(' ')[1]
        day_index = {'今天': 0, '明天': 1, '后天': 2}.get(date, 0)
    except IndexError:
        return f'参数错误：params={params}, 缺失日期或城市'
    url = f'https://api.seniverse.com/v3/weather/daily.json?key={SENIVERSE_API_KEY}&location={city}&language=zh-Hans&unit=c&start={day_index}&days=1'
    try:
        resp = httpx.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        result = data['results'][0]
        location = result['location']['name']
        daily = result['daily'][0]
        return f'{location} {daily['date']}: {daily['low']}~{daily['high']}°C, 白天{daily['text_day']}, 夜间{daily['text_night']}'
    except httpx.HTTPStatusError as e:
        return f'天气服务异常：HTTP {e.response.status_code}'
    except (KeyError, IndexError) as e:
        return f'天气数据解析异常：{e}'
    except Exception as e:
        return f'天气服务异常：{e}'

# 工具映射
tool_map = {'Calculator': calculator, 'Weather': weather}


async def invoke_tool(tool_name: str, tool_args = None) -> str:
    """
    调用工具的辅助函数 (openjiuwen v0.1.4)

    openJiuwen 的 @tool 装饰器返回 LocalFunction，
    需要通过 await tool.invoke(inputs) 调用。

    兼容处理：如果 tool_args 是字符串，会尝试转换为 dict。
    """
    if tool_args is None:
        tool_args = {}
    # 兼容 LangGraph 的字符串参数传递方式
    # LangGraph 工具可以接受单个字符串参数，openJiuwen 需要 dict
    if isinstance(tool_args, str):
        # 尝试从工具函数中获取参数名
        tool_func = tool_map.get(tool_name)
        if tool_func is not None:
            # openJiuwen 工具使用 card.input_params 存储参数信息
            try:
                card = getattr(tool_func, "card", None)
                if card and hasattr(card, "input_params"):
                    # 从 input_params 获取参数名
                    props = card.input_params.get("properties", {})
                    if props:
                        first_param = list(props.keys())[0]
                        tool_args = {first_param: tool_args}
                    else:
                        tool_args = {"input": tool_args}
                else:
                    tool_args = {"input": tool_args}
            except Exception:
                tool_args = {"input": tool_args}
        else:
            tool_args = {"input": tool_args}
    tool_func = tool_map.get(tool_name)
    if tool_func is None:
        return f"未知工具: {tool_name}"
    return await tool_func.invoke(tool_args)
