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
    """节点 2 —— 推荐：基于需求推荐 3 道菜"""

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
        dish_list = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位创意家庭厨师。\n基于下方的做菜需求分析，推荐 3 道最合适的菜品。\n\n推荐要求：\n  - 3 道菜要有搭配感（如：一荤一素一汤，或两菜一主食）\n  - 尽量利用用户现有食材，少额外采购\n  - 符合用户的烹饪水平和时间限制\n  - 每道菜给出：\n    1. 菜名\n    2. 菜品类型（荤/素/汤/主食）\n    3. 难度（⭐~⭐⭐⭐⭐⭐）\n    4. 预计耗时\n    5. 一句话描述（为什么推荐这道）\n    6. 需要额外采购的食材（如有）\n\n用编号列表输出。'), UserMessage(content=f'用户原始输入：{session.get_global_state("user_input")}\n\n做菜需求分析：\n{session.get_global_state("cooking_needs")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"dish_list": response.content})
        return {'dish_list': response.content}