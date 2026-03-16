"""
plan 组件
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


class PlanComp(WorkflowComponent, ComponentExecutable):
    """节点 3 —— 行程规划：为最推荐的目的地生成详细行程"""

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
        itinerary = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位细致入微的旅行行程规划师。\n请根据下方的需求分析和目的地推荐，为推荐指数最高的目的地\n制定一份详细的短途旅行行程。\n\n行程要求：\n  1. 按天拆分，每天按时间段安排（上午/中午/下午/晚上）\n  2. 每个时间段包含：活动内容、地点、预计停留时间\n  3. 标注每个景点之间的交通方式和耗时\n  4. 穿插推荐当地特色美食和餐厅\n  5. 推荐住宿区域及类型（酒店/民宿）\n  6. 标注必带物品或注意事项\n  7. 备选方案：如遇雨天的替代活动\n\n行程节奏要合理，不要太赶，留有弹性时间。'), UserMessage(content=f'用户需求：\n{session.get_global_state("parsed_needs")}\n\n目的地推荐：\n{session.get_global_state("destinations")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"itinerary": response.content})
        return {'itinerary': response.content}