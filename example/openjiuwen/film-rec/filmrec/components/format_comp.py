"""
format 组件
"""

import os
from pathlib import Path
from typing import Any, TypedDict
import yaml

from openjiuwen.core.foundation.llm.schema.message import SystemMessage
from openjiuwen.core.foundation.llm.schema.message import UserMessage

from openjiuwen.core.workflow import WorkflowComponent, ComponentExecutable, Input, Output
from openjiuwen.core.workflow.components import Session
from openjiuwen.core.context_engine import ModelContext
from ..config import get_llm, MODEL_NAME


class FormatComp(WorkflowComponent, ComponentExecutable):
    """节点 5 —— 格式化：输出最终精美推荐清单"""

    def __init__(self, llm=None):
        if llm:
            self._llm = llm
        else:
            self._llm = get_llm()
        self.model_name = MODEL_NAME

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
        # 初始化输出变量
        response = None
        final_output = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位出色的内容编辑。\n请将下方的电影推荐结果整理为一份精美的 Markdown 推荐清单。\n\n格式要求：\n  - 标题：「为你精选的电影推荐」\n  - 开头：一段简短的个性化导语（基于用户偏好）\n  - 正文：按推荐排序列出每部电影，包含片名、年份、导演、\n          一句话简介、核心看点、推荐理由\n  - 用 🥇🥈🥉 标记前三名\n  - 末尾：一段「观影小贴士」（如搭配零食、观影顺序建议等，轻松有趣）'), UserMessage(content=f'用户说：{session.get_global_state("user_input")}\n\n偏好分析：\n{session.get_global_state("preference")}\n\n排序结果：\n{session.get_global_state("ranked")}\n\n电影详情：\n{session.get_global_state("enriched")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"final_output": response.content})
        return {'final_output': response.content}