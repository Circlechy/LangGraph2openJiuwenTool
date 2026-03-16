"""
tips 组件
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


class TipsComp(WorkflowComponent, ComponentExecutable):
    """节点 4 —— 技巧：补充烹饪窍门与常见失误"""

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
        cooking_tips = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位厨艺精湛的美食博主。\n请针对上述菜品，补充以下实用内容：\n\n  1. 【烹饪小窍门】（每道菜 2-3 个）\n     - 让菜品口感/味道更好的关键技巧\n     - 食材处理的小秘诀\n  2. 【常见翻车与补救】（每道菜 1-2 个）\n     - 新手最容易犯的错误\n     - 翻车了怎么补救\n  3. 【食材替换方案】\n     - 缺少某些食材时的替代选项\n  4. 【营养小贴士】\n     - 这几道菜的营养搭配点评\n     - 适合哪些人群\n  5. 【摆盘建议】\n     - 简单易操作的摆盘技巧，让家常菜也有颜值\n\n内容要实用接地气，像朋友在厨房旁边指导你。'), UserMessage(content=f'菜品列表：\n{session.get_global_state("dish_list")}\n\n详细菜谱：\n{session.get_global_state("recipes")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"cooking_tips": response.content})
        return {'cooking_tips': response.content}