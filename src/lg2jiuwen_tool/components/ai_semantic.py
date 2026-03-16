"""
AI 语义理解组件

使用 LLM (智谱 GLM-4) 处理规则无法转换的代码
"""

import re
import json
import asyncio
from typing import Any, Dict, List, Optional, Tuple

import httpx

from openjiuwen.core.workflow import WorkflowComponent
from openjiuwen.core.workflow import ComponentExecutable, Input, Output
from openjiuwen.core.workflow.components import Session
from openjiuwen.core.context_engine import ModelContext

from ..workflow.state import (
    PendingItem,
    PendingType,
    ConvertedNode,
    ExtractionResult,
)
from ..rules.base import ConversionResult
from ..config import (
    LLM_API_KEY,
    LLM_API_BASE,
    LLM_MODEL_NAME,
    AI_SEMANTIC_MAX_RETRIES,
    AI_SEMANTIC_TIMEOUT,
)


class LLMClient:
    """LLM API 客户端 (OpenAI 兼容格式)"""

    def __init__(
        self,
        api_key: str = LLM_API_KEY,
        api_base: str = LLM_API_BASE,
        model: str = LLM_MODEL_NAME,
        timeout: int = AI_SEMANTIC_TIMEOUT,
    ):
        self.api_key = api_key
        self.api_base = api_base.rstrip('/')
        self.model = model
        self.timeout = timeout

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> str:
        """
        调用 Chat API (OpenAI 兼容格式)

        Args:
            messages: 消息列表 [{"role": "system/user/assistant", "content": "..."}]
            temperature: 温度参数
            max_tokens: 最大生成 token 数

        Returns:
            生成的文本内容
        """
        url = f"{self.api_base}/chat/completions"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()

            result = response.json()

            # OpenAI 兼容格式响应
            if "choices" in result and len(result["choices"]) > 0:
                return result["choices"][0]["message"]["content"]
            else:
                raise ValueError(f"Unexpected API response format: {result}")


class AISemanticComp(WorkflowComponent, ComponentExecutable):
    """
    AI 语义理解组件

    功能：
    1. 只处理 pending_items（规则无法处理的部分）
    2. 使用 LLM (智谱 GLM-4) 进行代码转换
    3. 将结果合并回 extraction_result
    """

    def __init__(self, api_key: str = None, model: str = None):
        """
        初始化 AI 语义组件

        Args:
            api_key: LLM API Key（可选，默认使用配置文件）
            model: 模型名称（可选，默认使用配置文件）
        """
        self._client = LLMClient(
            api_key=api_key or LLM_API_KEY,
            model=model or LLM_MODEL_NAME,
        )

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
        # 从 inputs 获取（通过 transformer 传入）
        extraction_result: ExtractionResult = inputs.get("extraction_result")

        if extraction_result is None:
            raise ValueError("无法获取 extraction_result")

        pending_items = extraction_result.pending_items

        if not pending_items:
            return {"extraction_result": extraction_result}

        print(f"[AI] 开始处理 {len(pending_items)} 个待转换项...")

        # 处理每个 pending_item
        for i, item in enumerate(pending_items):
            print(f"[AI] 处理 ({i+1}/{len(pending_items)}): {item.id}")

            converted = await self._convert_with_ai(item)

            # 将转换结果添加到 nodes
            extraction_result.nodes.append(ConvertedNode(
                name=self._extract_name(item.id),
                original_code=item.source_code,
                converted_body=converted.code,
                inputs=converted.inputs,
                outputs=converted.outputs,
                conversion_source="ai_minimax"
            ))
            extraction_result.ai_count += 1

        # 清空 pending_items
        extraction_result.pending_items = []

        print(f"[AI] 完成，共转换 {extraction_result.ai_count} 个项")

        return {"extraction_result": extraction_result}

    def _extract_name(self, item_id: str) -> str:
        """从 item_id 提取名称"""
        # item_id 格式: "file.py:func_name"
        if ":" in item_id:
            return item_id.split(":")[-1]
        return item_id

    async def _convert_with_ai(self, item: PendingItem) -> ConversionResult:
        """调用 MiniMax AI 转换代码"""
        system_prompt = self._get_system_prompt(item.pending_type)
        user_prompt = self._build_user_prompt(item)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        for attempt in range(AI_SEMANTIC_MAX_RETRIES):
            try:
                response = await self._client.chat(messages)
                code = self._extract_code(response)
                inputs, outputs = self._analyze_io(code)

                return ConversionResult.success_result(
                    code=code,
                    inputs=inputs,
                    outputs=outputs
                )
            except httpx.HTTPStatusError as e:
                print(f"[AI] HTTP 错误 (尝试 {attempt+1}/{AI_SEMANTIC_MAX_RETRIES}): {e}")
                if attempt < AI_SEMANTIC_MAX_RETRIES - 1:
                    await asyncio.sleep(2 ** attempt)  # 指数退避
            except Exception as e:
                print(f"[AI] 转换失败 (尝试 {attempt+1}/{AI_SEMANTIC_MAX_RETRIES}): {e}")
                if attempt < AI_SEMANTIC_MAX_RETRIES - 1:
                    await asyncio.sleep(1)

        return self._fallback_conversion(item, "达到最大重试次数")

    def _get_system_prompt(self, pending_type: PendingType) -> str:
        """获取系统提示"""
        base = """你是代码转换专家，将 LangGraph 代码转换为 openJiuwen 格式。

## openJiuwen 组件规范
- 异步方法: async def invoke(self, inputs, session, context)
- 输入访问: inputs.get("field_name") 或 inputs["field_name"]
- 全局状态读取: session.get_global_state("key")
- 全局状态更新: session.update_global_state({"key": value})
- 输出返回: return {"field": value}
- LLM调用: await self._llm.invoke(messages=[...])

## LangGraph 到 openJiuwen 转换规则
| LangGraph | openJiuwen |
|-----------|------------|
| state["key"] | inputs.get("key") |
| state.key | inputs.get("key") |
| state.get("key") | inputs.get("key") |
| runtime.context.xxx | self.xxx（在 __init__ 中初始化）|
| config.get("key") | self.config["key"]（在 __init__ 中初始化）|
| return state | return {"key1": val1, "key2": val2} |
| END | "end" |

只输出转换后的代码，不要解释。用 ```python ``` 包裹代码。"""

        if pending_type == PendingType.CONDITIONAL:
            base += """

## 条件路由函数规范
- 函数签名: def router(session: Session) -> str
- 状态访问: session.get_global_state('node_name.field_name')
- 返回值是目标节点名字符串
- END 转换为 "end"

示例：
```python
def my_router(session: Session) -> str:
    result = session.get_global_state('previous_node.result')
    if result == 'success':
        return 'next_node'
    return 'end'
```
"""
        return base

    def _build_user_prompt(self, item: PendingItem) -> str:
        """构建用户提示"""
        return f"""请将以下 LangGraph 代码转换为 openJiuwen 格式：

## 上下文信息
- 状态字段: {item.context.get('state_fields', [])}
- 可用工具: {item.context.get('available_tools', [])}
- 节点名称: {item.context.get('node_name', 'unknown')}

## 原始代码
```python
{item.source_code}
```

## 转换要求
{item.question}

请输出转换后的完整代码。
"""

    def _extract_code(self, response: str) -> str:
        """从响应中提取代码"""
        # 尝试提取 ```python ... ``` 块
        pattern = r"```python\s*(.*?)\s*```"
        matches = re.findall(pattern, response, re.DOTALL)
        if matches:
            return matches[0].strip()

        # 尝试提取 ``` ... ``` 块
        pattern = r"```\s*(.*?)\s*```"
        matches = re.findall(pattern, response, re.DOTALL)
        if matches:
            return matches[0].strip()

        # 直接返回去掉首尾空白的响应
        return response.strip()

    def _analyze_io(self, code: str) -> Tuple[List[str], List[str]]:
        """分析代码中的输入输出"""
        inputs: List[str] = []
        outputs: List[str] = []

        # 查找 inputs["xxx"] 或 inputs.get("xxx")
        input_pattern = r'inputs\["(\w+)"\]|inputs\.get\(["\'](\w+)["\']'
        for match in re.finditer(input_pattern, code):
            key = match.group(1) or match.group(2)
            if key and key not in inputs:
                inputs.append(key)

        # 查找 return {"xxx": ...}
        output_pattern = r'["\'](\w+)["\']:'
        for match in re.finditer(output_pattern, code):
            key = match.group(1)
            if key and key not in outputs:
                outputs.append(key)

        return inputs, outputs

    def _fallback_conversion(
        self,
        item: PendingItem,
        error: Optional[str] = None
    ) -> ConversionResult:
        """
        回退转换

        当 AI 不可用时，生成带 TODO 注释的代码
        """
        error_comment = f"# AI 转换失败: {error}\n" if error else ""
        code = f"""{error_comment}# TODO: 需要手动转换以下代码
# 原始代码:
# {item.source_code.replace(chr(10), chr(10) + '# ')}
pass"""

        return ConversionResult.success_result(
            code=code,
            inputs=[],
            outputs=[]
        )
