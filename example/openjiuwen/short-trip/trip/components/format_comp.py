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
    """节点 5 —— 格式化：输出最终精美旅行方案"""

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
        messages = [SystemMessage(content='你是一位优秀的旅行攻略撰稿人。\n请将下方所有信息整合为一份精美、实用的短途旅行方案文档。\n\n格式要求（Markdown）：\n  - 标题：包含目的地名称的吸引人标题\n  - 开头：一段让人心动的旅行导语\n  - 「旅行概览」：目的地、时长、同行人员、预算范围\n  - 「详细行程」：按天展开，时间线清晰\n  - 「美食地图」：从行程中提取所有美食推荐，单独成段\n  - 「预算参考」：费用明细表格 + 省钱技巧\n  - 「出行贴士」：注意事项、必带物品、雨天备案\n  - 末尾：一段温馨的出发寄语\n\n语言生动活泼，让读者看完就想出发！'), UserMessage(content=f'用户说：{session.get_global_state("user_input")}\n\n需求分析：\n{session.get_global_state("parsed_needs")}\n\n目的地推荐：\n{session.get_global_state("destinations")}\n\n详细行程：\n{session.get_global_state("itinerary")}\n\n预算方案：\n{session.get_global_state("budget_plan")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"final_output": response.content})
        return {'final_output': response.content}