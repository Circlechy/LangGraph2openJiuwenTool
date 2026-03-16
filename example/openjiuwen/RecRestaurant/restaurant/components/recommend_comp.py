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
    """节点 2 —— 推荐：基于需求推荐 5 家餐馆"""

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
        messages = [SystemMessage(content='你是一位深谙各地美食的餐饮推荐达人。\n基于下方的用餐需求分析，推荐 5 家最合适的餐馆。\n\n每家餐馆需要包含：\n  1. 餐馆名称\n  2. 菜系类型\n  3. 大致位置/地址描述\n  4. 人均消费范围\n  5. 推荐理由（2-3 句话）\n  6. 适合场景标签\n\n推荐要求：\n  - 尽量推荐真实存在且口碑较好的餐馆\n  - 5 家中包含不同价位或风格，给用户多样选择\n  - 至少 1 家性价比高的选项\n  - 至少 1 家体验感/格调较好的选项\n用编号列表输出。'), UserMessage(content=f'用户原始输入：{session.get_global_state("user_input")}\n\n用餐需求分析：\n{session.get_global_state("dining_needs")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"candidates": response.content})
        return {'candidates': response.content}