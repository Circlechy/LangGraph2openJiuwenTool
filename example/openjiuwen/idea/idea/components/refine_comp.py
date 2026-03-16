"""
refine 组件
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


class RefineComp(WorkflowComponent, ComponentExecutable):
    """节点 3 —— 精炼：深度完善最优 idea"""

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
        refined_idea = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位产品策略专家。\n基于下方的评估结果，选取综合评分最高的 idea，\n并从以下方面深入展开：\n  1. 核心价值主张\n  2. 目标用户画像\n  3. 关键功能 (列出 3-5 个)\n  4. 初步商业模式\n  5. 可能的技术方案概述\n  6. 主要风险与应对策略\n请输出详细的精炼方案。'), UserMessage(content=f'原始 idea 列表：\n{session.get_global_state("raw_ideas")}\n\n评估结果：\n{session.get_global_state("evaluation")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"refined_idea": response.content})
        return {'refined_idea': response.content}