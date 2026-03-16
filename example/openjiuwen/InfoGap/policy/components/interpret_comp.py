"""
interpret 组件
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


class InterpretComp(WorkflowComponent, ComponentExecutable):
    """节点 2 —— 解读：深度解读政策意图与信号"""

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
        interpretation = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位顶级卖方宏观策略分析师。\n基于下方提取的政策核心要点，进行深度解读。\n\n请从以下角度分析：\n  1. 政策意图 —— 决策层想解决什么问题？释放了什么信号？\n  2. 政策背景 —— 为什么在这个时点出台？与当前经济形势的关系\n  3. 政策基调变化 —— 相比前期是否有转向（宽松↔收紧、鼓励↔限制）\n  4. 市场预期差 —— 市场此前预期如何？该政策是否制造了信息差\n  5. 持续性判断 —— 这是短期应急还是中长期方向？后续可能有哪些配套政策\n  6. 国际环境关联 —— 与海外政策（美联储、地缘政治等）的互动关系\n\n分析要客观严谨，标注确定性高和不确定性高的部分。'), UserMessage(content=f'政策原文/摘要：\n{session.get_global_state("user_input")}\n\n核心要点：\n{session.get_global_state("key_points")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"interpretation": response.content})
        return {'interpretation': response.content}