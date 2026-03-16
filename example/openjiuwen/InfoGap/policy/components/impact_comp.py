"""
impact 组件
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


class ImpactComp(WorkflowComponent, ComponentExecutable):
    """节点 3 —— 影响：分析对行业/板块/个股的影响链条"""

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
        impact_analysis = None
        response = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位 A 股行业研究总监。\n基于下方的政策解读，分析该政策对资本市场的影响链条。\n\n请从以下层面展开分析：\n  1. 宏观层面影响\n     - 对流动性的影响（资金面松紧）\n     - 对市场风险偏好的影响\n     - 对人民币汇率的潜在影响\n  2. 行业/板块影响（列出直接利好和利空的行业）\n     - 直接受益行业（说明传导逻辑）\n     - 间接受益行业\n     - 可能受损行业\n  3. 产业链传导路径\n     - 上游 → 中游 → 下游的影响传导\n  4. 影响时间维度\n     - 短期情绪驱动（1-5 个交易日）\n     - 中期基本面改善（1-3 个月）\n     - 长期格局变化（半年以上）\n  5. 历史参考 —— 类似政策出台后市场的历史表现\n\n请尽量给出具体的 A 股行业板块名称（申万行业分类）。'), UserMessage(content=f'政策解读：\n{session.get_global_state("interpretation")}\n\n核心要点：\n{session.get_global_state("key_points")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"impact_analysis": response.content})
        return {'impact_analysis': response.content}