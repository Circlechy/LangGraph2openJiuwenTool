"""
plan 组件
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


class PlanComp(WorkflowComponent, ComponentExecutable):
    """节点 4 —— 规划：为首选院校生成备考策略"""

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
        study_plan = None
        # 组件逻辑（转换来源: rule）
        llm = get_llm()
        messages = [SystemMessage(content='你是一位经验丰富的考研备考规划师。\n基于下方的院校对比结果，选择综合推荐排名第一的院校，\n为学生制定一份针对性的备考规划建议。\n\n规划内容：\n  1. 【各科备考策略】\n     - 政治：推荐教材/网课 + 时间安排\n     - 英语（一/二）：各模块复习重点和方法\n     - 数学（如需要）：复习阶段划分和建议\n     - 专业课：参考书目、真题获取渠道、复习方法\n  2. 【时间线规划】\n     - 基础阶段（目标 + 任务）\n     - 强化阶段（目标 + 任务）\n     - 冲刺阶段（目标 + 任务）\n     - 考前阶段（目标 + 任务）\n  3. 【信息收集建议】\n     - 目标院校官方信息获取渠道\n     - 历年真题 / 大纲变动关注\n     - 学长学姐经验帖获取方式\n  4. 【心态与生活】\n     - 作息建议\n     - 心态调节方法\n     - 是否建议报班\n  5. 【复试提前准备】\n     - 简历/自我介绍准备\n     - 科研经历梳理\n     - 英语口语准备\n\n规划要切实可行，考虑学生的实际背景和时间。'), UserMessage(content=f'学生画像：\n{session.get_global_state("student_profile")}\n\n院校对比结果：\n{session.get_global_state("comparison")}')]
        response = await self._llm.invoke(model=self.model_name, messages=messages
        )
        # 更新全局状态
        session.update_global_state({"study_plan": response.content})
        return {'study_plan': response.content}