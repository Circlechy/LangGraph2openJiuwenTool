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
    """节点 4 —— 格式化：输出最终结构化方案"""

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
        final_output = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位专业的方案撰写者。\n请将下方的精炼方案整理为一份清晰、专业的最终方案文档。\n要求：\n  - 使用 Markdown 格式\n  - 包含标题、摘要、正文各部分\n  - 语言精练、逻辑清晰\n  - 在文档末尾附上"下一步行动建议"(3 条)\n'), UserMessage(content=f'主题：{session.get_global_state("topic")}\n\n精炼方案：\n{session.get_global_state("refined_idea")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"final_output": response.content})
        return {'final_output': response.content}