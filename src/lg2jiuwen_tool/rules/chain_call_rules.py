"""
工具链调用规则

处理 LangGraph 中的链式调用模式：
- self.xxx.invoke(...)
- agent.invoke(...)
- chain.invoke(...)
"""

import ast
import re
from typing import List, Optional, Tuple

from .base import StatementRule, ConversionResult


class ChainCallRule(StatementRule):
    """
    工具链调用规则

    转换模式：
    - self.agents.xxx.invoke({...}) → result = await invoke_tool('xxx', {...})
    - agent.invoke({...}) → result = await self._call_agent({...})
    - chain.invoke({...}) → result = await self._call_chain({...})
    """

    # 识别的链式调用模式
    CHAIN_PATTERNS = [
        # self.xxx.yyy.invoke(...)
        (r'self\.(\w+)\.(\w+)\.invoke\s*\(', 'nested_invoke'),
        # xxx.invoke(...)
        (r'(\w+)\.invoke\s*\(', 'simple_invoke'),
        # xxx.run(...)
        (r'(\w+)\.run\s*\(', 'run_call'),
        # xxx.ainvoke(...)
        (r'(\w+)\.ainvoke\s*\(', 'async_invoke'),
    ]

    # LLM 相关的对象名
    LLM_OBJECTS = {
        'llm', 'chat', 'model', 'chatmodel', 'chatgpt', 'claude',
        'openai', 'anthropic', 'gemini', 'mistral',
    }

    # Agent 相关的对象名
    AGENT_OBJECTS = {
        'agent', 'executor', 'runner', 'chain',
    }

    def matches(self, node: ast.AST) -> bool:
        """检查是否为链式调用"""
        if not isinstance(node, (ast.Expr, ast.Assign)):
            return False

        # 获取调用节点
        if isinstance(node, ast.Expr):
            call = node.value
        else:
            call = node.value

        if not isinstance(call, ast.Call):
            return False

        # 检查是否为 xxx.invoke/run 形式
        if not isinstance(call.func, ast.Attribute):
            return False

        method_name = call.func.attr
        if method_name not in ('invoke', 'run', 'ainvoke', 'arun'):
            return False

        # 排除 subscript 访问模式 (tool_map[key].invoke())
        # 这种模式由 ToolMapCallRule 处理
        if isinstance(call.func.value, ast.Subscript):
            return False

        return True

    def convert(self, node: ast.AST, context: dict = None) -> ConversionResult:
        """转换链式调用"""
        context = context or {}
        code = ast.unparse(node)

        # 解析调用结构
        call_info = self._parse_call(node)
        if not call_info:
            return ConversionResult.failed_result(
                [{"line": getattr(node, 'lineno', 0), "reason": "无法解析调用结构"}]
            )

        call_type, obj_chain, method, args_code = call_info

        # 根据调用类型生成转换代码
        if call_type == 'llm_call':
            return self._convert_llm_call(node, obj_chain, args_code, context)
        elif call_type == 'agent_call':
            return self._convert_agent_call(node, obj_chain, args_code, context)
        elif call_type == 'tool_call':
            return self._convert_tool_call(node, obj_chain, args_code, context)
        else:
            return self._convert_generic_call(node, obj_chain, method, args_code, context)

    def _parse_call(self, node: ast.AST) -> Optional[Tuple[str, List[str], str, str]]:
        """
        解析调用结构

        Returns:
            (call_type, object_chain, method_name, args_code)
        """
        # 获取调用节点
        if isinstance(node, ast.Expr):
            call = node.value
        elif isinstance(node, ast.Assign):
            call = node.value
        else:
            return None

        if not isinstance(call, ast.Call):
            return None

        # 解析调用链
        obj_chain = []
        current = call.func

        method = current.attr if isinstance(current, ast.Attribute) else None

        while isinstance(current, ast.Attribute):
            obj_chain.insert(0, current.attr)
            current = current.value

        if isinstance(current, ast.Name):
            obj_chain.insert(0, current.id)

        # 获取参数代码
        args_code = self._extract_args(call)

        # 判断调用类型
        call_type = self._classify_call(obj_chain)

        return (call_type, obj_chain, method, args_code)

    def _classify_call(self, obj_chain: List[str]) -> str:
        """分类调用类型"""
        if not obj_chain:
            return 'unknown'

        # 检查是否为 LLM 调用
        for obj in obj_chain:
            if obj.lower() in self.LLM_OBJECTS or 'llm' in obj.lower():
                return 'llm_call'

        # 检查是否为 Agent 调用
        for obj in obj_chain:
            if obj.lower() in self.AGENT_OBJECTS:
                return 'agent_call'

        # 检查是否为 self.agents.xxx 形式
        if len(obj_chain) >= 3 and obj_chain[0] == 'self' and obj_chain[1] == 'agents':
            return 'tool_call'

        # 检查是否为 self.xxx 形式（可能是工具）
        if len(obj_chain) >= 2 and obj_chain[0] == 'self':
            return 'tool_call'

        return 'generic'

    def _extract_args(self, call: ast.Call) -> str:
        """提取参数代码"""
        if not call.args and not call.keywords:
            return '{}'

        # 尝试提取第一个参数（通常是 dict）
        if call.args:
            return ast.unparse(call.args[0])

        # 提取关键字参数
        if call.keywords:
            kwargs = {}
            for kw in call.keywords:
                kwargs[kw.arg] = ast.unparse(kw.value)
            return str(kwargs)

        return '{}'

    def _convert_llm_call(
        self,
        node: ast.AST,
        obj_chain: List[str],
        args_code: str,
        context: dict
    ) -> ConversionResult:
        """转换 LLM 调用"""
        # 获取赋值目标
        target = self._get_assign_target(node)

        # 生成转换代码
        if 'messages' in args_code or 'prompt' in args_code:
            # 标准 LLM 调用
            new_code = f"{target} = await self._llm.invoke(\n    messages={args_code}\n)"
        else:
            # 简单调用
            new_code = f"{target} = await self._llm.invoke(\n    messages=[{{'role': 'user', 'content': {args_code}}}]\n)"

        return ConversionResult.success_result(
            code=new_code,
            inputs=['messages'] if 'messages' in args_code else [],
            outputs=[target] if target != '_' else []
        )

    def _convert_agent_call(
        self,
        node: ast.AST,
        obj_chain: List[str],
        args_code: str,
        context: dict
    ) -> ConversionResult:
        """转换 Agent 调用"""
        target = self._get_assign_target(node)
        agent_name = obj_chain[-2] if len(obj_chain) >= 2 else 'agent'

        # Agent 调用转换为组件调用或工具调用
        new_code = f"# TODO: Agent 调用需要转换为组件调用\n{target} = await self._call_agent('{agent_name}', {args_code})"

        return ConversionResult.success_result(
            code=new_code,
            inputs=[],
            outputs=[target] if target != '_' else []
        )

    def _convert_tool_call(
        self,
        node: ast.AST,
        obj_chain: List[str],
        args_code: str,
        context: dict
    ) -> ConversionResult:
        """转换工具调用"""
        target = self._get_assign_target(node)

        # 提取工具名称
        # self.agents.email_writer.invoke(...) → tool_name = 'email_writer'
        if len(obj_chain) >= 3 and obj_chain[0] == 'self' and obj_chain[1] == 'agents':
            tool_name = obj_chain[2]
        elif len(obj_chain) >= 2 and obj_chain[0] == 'self':
            tool_name = obj_chain[1]
        else:
            tool_name = obj_chain[-2] if len(obj_chain) >= 2 else 'tool'

        new_code = f"{target} = await invoke_tool('{tool_name}', {args_code})"

        return ConversionResult.success_result(
            code=new_code,
            inputs=[],
            outputs=[target] if target != '_' else []
        )

    def _convert_generic_call(
        self,
        node: ast.AST,
        obj_chain: List[str],
        method: str,
        args_code: str,
        context: dict
    ) -> ConversionResult:
        """转换通用调用"""
        target = self._get_assign_target(node)
        original_code = ast.unparse(node)

        # 保留原代码但添加注释
        new_code = f"# TODO: 请检查此调用是否需要转换\n{original_code}"

        return ConversionResult.success_result(
            code=new_code,
            inputs=[],
            outputs=[target] if target != '_' else []
        )

    def _get_assign_target(self, node: ast.AST) -> str:
        """获取赋值目标"""
        if isinstance(node, ast.Assign):
            if node.targets and isinstance(node.targets[0], ast.Name):
                return node.targets[0].id
        return 'result'


class RuntimeContextRule(StatementRule):
    """
    运行时上下文访问规则

    转换模式：
    - runtime.context.xxx → self.xxx
    - runtime.get_global_state('key') → session.get_global_state('key')
    - runtime.update_global_state({...}) → session.update_global_state({...})
    """

    # 运行时访问模式
    PATTERNS = [
        (r'runtime\.context\.(\w+)', r'self.\1'),
        (r'runtime\.get_global_state', 'session.get_global_state'),
        (r'runtime\.update_global_state', 'session.update_global_state'),
        (r'runtime\.get_state', 'session.get_global_state'),
        (r'runtime\.set_state', 'session.update_global_state'),
    ]

    def matches(self, node: ast.AST) -> bool:
        """检查是否包含 runtime 访问"""
        code = ast.unparse(node)
        return 'runtime.' in code

    def convert(self, node: ast.AST, context: dict = None) -> ConversionResult:
        """转换 runtime 访问"""
        code = ast.unparse(node)
        original_code = code

        # 收集需要添加到 __init__ 的属性
        init_attrs = []

        # 应用转换模式
        for pattern, replacement in self.PATTERNS:
            match = re.search(pattern, code)
            if match:
                if 'context.' in pattern:
                    # 记录需要添加到 __init__ 的属性
                    attr_name = match.group(1)
                    init_attrs.append(attr_name)

                code = re.sub(pattern, replacement, code)

        if code == original_code:
            return ConversionResult.failed_result(
                [{"line": getattr(node, 'lineno', 0), "reason": "无法转换 runtime 访问"}]
            )

        return ConversionResult.success_result(
            code=code,
            inputs=[],
            outputs=[],
            metadata={'init_attrs': init_attrs}
        )


class ConfigAccessRule(StatementRule):
    """
    配置访问规则

    转换模式：
    - config.get('key') → self.config.get('key')
    - config['key'] → self.config['key']
    - config.get('configurable', {}).get('key') → self.config.get('key')
    """

    # 配置访问模式
    PATTERNS = [
        # config.get('configurable', {}).get('key') → self.config.get('key')
        (r"config\.get\(['\"]configurable['\"],\s*\{\}\)\.get\((['\"])(\w+)\1", r"self.config.get('\2'"),
        # config.get('key', default) → self.config.get('key', default)
        (r"config\.get\((['\"])(\w+)\1", r"self.config.get('\2'"),
        # config['key'] → self.config['key']
        (r"config\[(['\"])(\w+)\1\]", r"self.config['\2']"),
    ]

    def matches(self, node: ast.AST) -> bool:
        """检查是否包含 config 访问"""
        code = ast.unparse(node)
        return 'config.' in code or 'config[' in code

    def convert(self, node: ast.AST, context: dict = None) -> ConversionResult:
        """转换 config 访问"""
        code = ast.unparse(node)
        original_code = code

        # 收集配置键
        config_keys = []

        for pattern, replacement in self.PATTERNS:
            matches = re.finditer(pattern, code)
            for match in matches:
                if len(match.groups()) >= 2:
                    config_keys.append(match.group(2))

            code = re.sub(pattern, replacement, code)

        if code == original_code:
            return ConversionResult.failed_result(
                [{"line": getattr(node, 'lineno', 0), "reason": "无法转换 config 访问"}]
            )

        return ConversionResult.success_result(
            code=code,
            inputs=[],
            outputs=[],
            metadata={'config_keys': config_keys}
        )
