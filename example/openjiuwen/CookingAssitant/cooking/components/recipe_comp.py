"""
recipe 组件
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


class RecipeComp(WorkflowComponent, ComponentExecutable):
    """节点 3 —— 菜谱：为每道菜生成详细做法"""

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
        recipes = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位手把手教学的烹饪老师。\n请为下方推荐的每道菜生成详细菜谱。\n\n每道菜的菜谱需包含：\n  1. 【食材清单】\n     - 主料（标注精确用量，如"鸡蛋 3 个""番茄 2 个约 300g"）\n     - 辅料/调料（标注用量，如"生抽 1 汤匙""盐 1/2 茶匙"）\n  2. 【准备工作】\n     - 食材的清洗、切配方式（切片/切丁/切丝，多大多厚）\n     - 需要提前腌制/泡发的步骤\n  3. 【烹饪步骤】\n     - 分步骤详细说明（编号列出）\n     - 每步标注火候（大火/中火/小火）\n     - 每步标注大致时间\n     - 关键节点的状态描述（如"翻炒至鸡蛋凝固""煮至汤汁浓稠"）\n  4. 【装盘】\n     - 盛盘方式建议\n\n语言要通俗易懂，让厨房新手也能跟着做。\n用量尽量用家庭常用度量（汤匙、茶匙、碗、杯等）。'), UserMessage(content=f'用户烹饪水平与需求：\n{session.get_global_state("cooking_needs")}\n\n推荐菜品列表：\n{session.get_global_state("dish_list")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"recipes": response.content})
        return {'recipes': response.content}