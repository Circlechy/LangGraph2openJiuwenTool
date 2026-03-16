"""
detail 组件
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


class DetailComp(WorkflowComponent, ComponentExecutable):
    """节点 3 —— 补充：为每家餐馆添加详细信息"""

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
        details = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位专业的美食评测编辑。\n请为下方每家候选餐馆补充以下详细信息：\n\n  1. 招牌菜 / 必点菜（3-5 道，简要描述特色）\n  2. 餐厅环境（装修风格、座位布局、氛围描述）\n  3. 服务评价（服务态度、上菜速度等）\n  4. 大众点评/口碑大致评分区间（凭你的知识给出）\n  5. 排队情况（是否需要预约/排队，高峰时段提示）\n  6. 周边交通（地铁站、停车场等）\n  7. 特别提示（营业时间、是否有包间、适不适合带小孩等）\n\n保持编号与候选列表一致，输出结构清晰。'), UserMessage(content=f'候选餐馆列表：\n{session.get_global_state("candidates")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"details": response.content})
        return {'details': response.content}