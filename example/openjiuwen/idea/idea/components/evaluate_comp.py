"""
evaluate 组件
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


class EvaluateComp(WorkflowComponent, ComponentExecutable):
    """节点 2 —— 评估：对每个 idea 从多个维度打分"""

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
        evaluation = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位经验丰富的商业分析师。\n请对以下 idea 列表逐一评估，评估维度包括：\n  - 创新性 (1-10)\n  - 可行性 (1-10)\n  - 市场潜力 (1-10)\n  - 综合评分 (三项均分)\n请以表格形式输出评估结果，并在最后指出综合评分最高的 idea 编号。'), UserMessage(content=f'以下是待评估的 idea 列表：\n\n{session.get_global_state("raw_ideas")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"evaluation": response.content})
        return {'evaluation': response.content}