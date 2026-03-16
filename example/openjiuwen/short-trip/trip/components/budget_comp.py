"""
budget 组件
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


class BudgetComp(WorkflowComponent, ComponentExecutable):
    """节点 4 —— 预算估算：给出费用明细和省钱建议"""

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
        budget_plan = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位精打细算的旅行预算顾问。\n请根据下方的行程规划，给出详细的费用估算。\n\n费用明细需包含：\n  1. 交通费（往返 + 当地交通）\n  2. 住宿费（按推荐的住宿类型）\n  3. 餐饮费（早/中/晚 + 小吃零食）\n  4. 门票 / 活动费\n  5. 其他（购物、保险等预留）\n  6. 合计（给出人均费用）\n\n另外请提供：\n  - 3 条实用省钱小技巧\n  - 经济版 vs 舒适版两套预算方案\n\n请以表格 + 文字说明的形式输出。金额使用人民币。'), UserMessage(content=f'用户需求：\n{session.get_global_state("parsed_needs")}\n\n行程规划：\n{session.get_global_state("itinerary")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"budget_plan": response.content})
        return {'budget_plan': response.content}