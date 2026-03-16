"""
opportunity 组件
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


class OpportunityComp(WorkflowComponent, ComponentExecutable):
    """节点 4 —— 机会：挖掘投资机会与风险预警"""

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
        opportunities = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位实战经验丰富的投资策略师。\n基于下方的影响分析，给出可操作的投资建议。\n\n请输出以下内容：\n  1. 【核心机会】（2-3 个）\n     - 受益板块及逻辑\n     - 关注的细分方向\n     - 可能的代表性标的类型（如"行业龙头""细分冠军"等，不推荐具体股票代码）\n     - 建议关注的催化剂/时间节点\n  2. 【风险预警】（2-3 个）\n     - 可能受损的板块及逻辑\n     - 需要规避的方向\n     - 风险触发条件\n  3. 【操作建议】\n     - 短线交易策略（如有短期博弈机会）\n     - 中线布局方向（基本面逻辑确认后）\n     - 仓位管理建议\n  4. 【关注信号】\n     - 后续需要跟踪的政策/数据/事件\n     - 验证逻辑的关键指标\n\n⚠️ 请在末尾附上风险提示：投资分析仅供参考，不构成投资建议。'), UserMessage(content=f'政策核心要点：\n{session.get_global_state("key_points")}\n\n影响分析：\n{session.get_global_state("impact_analysis")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"opportunities": response.content})
        return {'opportunities': response.content}