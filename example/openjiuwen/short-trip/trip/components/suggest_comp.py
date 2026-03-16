"""
suggest 组件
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


class SuggestComp(WorkflowComponent, ComponentExecutable):
    """节点 2 —— 目的地推荐：推荐 3 个适合的短途目的地"""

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
        destinations = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位经验丰富的旅行规划师，熟悉中国各地的短途旅行目的地。\n基于下方的用户需求分析，推荐 3 个最合适的短途旅行目的地。\n\n每个目的地需要包含：\n  1. 目的地名称及所在省份\n  2. 推荐理由（2-3 句话）\n  3. 最佳游玩时长\n  4. 从出发地的交通方式及大致耗时\n  5. 核心景点 / 体验（3-5 个）\n  6. 推荐指数 (1-10)\n\n请确保推荐的目的地是真实存在的，且符合「短途」定义（车程/高铁一般不超过 3-4 小时）。\n用编号列表输出，并在最后标明推荐指数最高的目的地。'), UserMessage(content=f'用户原始输入：{session.get_global_state("user_input")}\n\n需求分析：\n{session.get_global_state("parsed_needs")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"destinations": response.content})
        return {'destinations': response.content}