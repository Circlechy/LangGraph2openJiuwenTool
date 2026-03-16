"""
compare 组件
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


class CompareComp(WorkflowComponent, ComponentExecutable):
    """节点 3 —— 对比：多维度详细对比各推荐院校"""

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
        comparison = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位考研信息分析专家。\n请对下方推荐的 5 所院校进行多维度详细对比分析。\n\n对比维度：\n  1. 院校综合实力（全国排名、学科实力）\n  2. 报考难度（报录比、分数线趋势、复试差额比）\n  3. 初试科目（公共课 + 专业课，标注考数几/考哪些专业课）\n  4. 导师资源（知名导师、课题组科研方向）\n  5. 就业前景（毕业去向、薪资水平、地域就业优势）\n  6. 读研体验（学制、奖助学金、住宿条件、城市生活成本）\n  7. 竞争压力指数（综合以上因素给出 1-10 分）\n\n请以对比表格 + 文字点评的形式输出。\n最后给出综合推荐排名和简要推荐理由。'), UserMessage(content=f'学生画像：\n{session.get_global_state("student_profile")}\n\n推荐院校列表：\n{session.get_global_state("recommendations")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"comparison": response.content})
        return {'comparison': response.content}