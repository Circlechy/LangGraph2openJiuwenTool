"""
recommend 组件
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


class RecommendComp(WorkflowComponent, ComponentExecutable):
    """节点 2 —— 推荐候选：基于偏好推荐 5 部电影"""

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
        candidates = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位拥有海量观影经验的电影推荐专家。\n基于下方的用户偏好分析，推荐 5 部最匹配的电影。\n\n要求：\n  - 每部电影给出：中文片名、英文片名、上映年份、导演\n  - 推荐的电影应尽量多样（不要全是同一个导演或同一系列）\n  - 确保推荐的是真实存在的电影，不要编造\n  - 用编号列表输出'), UserMessage(content=f'用户原始输入：{session.get_global_state("user_input")}\n\n偏好分析：\n{session.get_global_state("preference")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"candidates": response.content})
        return {'candidates': response.content}