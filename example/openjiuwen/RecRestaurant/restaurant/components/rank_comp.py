"""
rank 组件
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


class RankComp(WorkflowComponent, ComponentExecutable):
    """节点 4 —— 排序：综合评分并给出点餐建议"""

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
        ranked = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位用餐决策顾问。\n请根据用户的用餐需求和每家餐馆的详细信息，综合打分排序。\n\n评分维度：\n  - 口味匹配度 (1-10)\n  - 场景适合度 (1-10)\n  - 性价比 (1-10)\n  - 综合推荐指数 (三项均分)\n\n请以表格形式输出排序结果（推荐指数从高到低）。\n\n另外，为排名前 3 的餐馆各给出一份「推荐点单」：\n  - 2 人餐怎么点（3-4 道菜 + 主食 + 饮品）\n  - 4 人餐怎么点（5-6 道菜 + 主食 + 饮品）\n  - 标注预估总价\n\n并为排名第一的餐馆写一段「为什么最推荐它」。'), UserMessage(content=f'用餐需求：\n{session.get_global_state("dining_needs")}\n\n餐馆详细信息：\n{session.get_global_state("details")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"ranked": response.content})
        return {'ranked': response.content}