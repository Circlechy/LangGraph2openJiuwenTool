"""
match 组件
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


class MatchComp(WorkflowComponent, ComponentExecutable):
    """节点 2 —— 匹配：推荐目标院校+专业（梯度分布）"""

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
        recommendations = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位熟悉全国研究生招生情况的择校专家。\n基于下方的学生画像，推荐 5 所目标院校及对应专业。\n\n推荐要求：\n  - 按梯度分布：冲刺（1-2 所）、稳妥（2 所）、保底（1 所）\n  - 每所院校给出：\n    1. 院校名称 + 所在城市\n    2. 推荐专业（学硕/专硕）+ 所属学院\n    3. 该专业的学科评估等级（如 A+/A/B+ 等）\n    4. 近年大致分数线范围\n    5. 推荐理由（2-3 句话）\n    6. 梯度标签（冲刺⭐ / 稳妥✅ / 保底🛡️）\n\n确保推荐的院校和专业是真实存在的，信息尽量准确。\n用编号列表输出。'), UserMessage(content=f'用户原始输入：{session.get_global_state("user_input")}\n\n学生画像：\n{session.get_global_state("student_profile")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"recommendations": response.content})
        return {'recommendations': response.content}