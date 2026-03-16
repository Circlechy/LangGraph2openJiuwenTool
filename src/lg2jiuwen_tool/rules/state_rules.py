"""
状态相关规则

处理 state["x"] 和 state.get("x") 的转换
"""

import ast
from typing import Optional, Set

from .base import BaseRule, StatementRule, ConversionResult


class StateAccessRule(BaseRule):
    """
    状态访问规则

    转换策略：
    - 全局状态变量（initial_inputs）: runtime.get_global_state("key")
    - 其他变量: inputs["key"]（通过 inputs_schema 从上游组件获取）

    由于规则转换时不知道哪些是全局状态，使用通用模式：
    - state["key"] → inputs["key"]（工作流通过 inputs_schema 传递）
    - state.get("key") → inputs.get("key")
    - state.get("key", default) → inputs.get("key", default)

    全局状态的处理在 code_generator 中根据 initial_inputs 决定
    """

    def matches(self, node: ast.AST) -> bool:
        """判断是否为状态访问"""
        # 匹配 state["key"]
        if isinstance(node, ast.Subscript):
            return self._is_state_var(node.value)

        # 匹配 state.get("key")
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute):
                if node.func.attr == "get":
                    return self._is_state_var(node.func.value)

        # 匹配 state.attr（直接属性访问）
        if isinstance(node, ast.Attribute):
            if self._is_state_var(node.value):
                # 排除 get 方法（上面已处理）
                if node.attr != "get":
                    return True

        return False

    def convert(self, node: ast.AST) -> ConversionResult:
        """转换状态访问"""
        if isinstance(node, ast.Subscript):
            key = self._extract_string_key(node.slice)
            if key:
                # 使用 inputs（工作流通过 inputs_schema 传递值）
                return ConversionResult.success_result(
                    code=f'inputs["{key}"]',
                    inputs=[key]
                )

        if isinstance(node, ast.Call):
            # state.get("key") 或 state.get("key", default)
            if node.args:
                key = self._extract_string_key(node.args[0])
                if key:
                    if len(node.args) > 1:
                        default = ast.unparse(node.args[1])
                        return ConversionResult.success_result(
                            code=f'inputs.get("{key}", {default})',
                            inputs=[key]
                        )
                    else:
                        return ConversionResult.success_result(
                            code=f'inputs.get("{key}")',
                            inputs=[key]
                        )

        # state.attr（直接属性访问）
        if isinstance(node, ast.Attribute):
            if self._is_state_var(node.value):
                attr = node.attr
                return ConversionResult.success_result(
                    code=f'inputs.get("{attr}")',
                    inputs=[attr]
                )

        return ConversionResult.failure(error_message="无法解析状态访问")


class StateAssignRule(StatementRule):
    """
    状态赋值规则

    转换:
    - state["key"] = value → 记录输出，生成赋值到局部变量

    注意：最终的 return 语句会在 ReturnRule 中处理
    """

    def __init__(self):
        self._collected_outputs: Set[str] = set()

    def matches(self, node: ast.AST) -> bool:
        """判断是否为状态赋值"""
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Subscript):
                    if self._is_state_var(target.value):
                        return True
        return False

    def convert(self, node: ast.AST) -> ConversionResult:
        """转换状态赋值"""
        if not isinstance(node, ast.Assign):
            return ConversionResult.failure()

        outputs = []
        code_lines = []

        for target in node.targets:
            if isinstance(target, ast.Subscript) and self._is_state_var(target.value):
                key = self._extract_string_key(target.slice)
                if key:
                    outputs.append(key)
                    # 转换为局部变量赋值
                    value_code = ast.unparse(node.value)
                    code_lines.append(f'{key} = {value_code}')

        if outputs:
            return ConversionResult.success_result(
                code="\n".join(code_lines),
                outputs=outputs
            )

        return ConversionResult.failure(error_message="无法解析状态赋值")


class StateUpdateRule(StatementRule):
    """
    状态更新规则

    处理 state.update({...}) 的情况
    """

    def matches(self, node: ast.AST) -> bool:
        """判断是否为 state.update()"""
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            call = node.value
            if isinstance(call.func, ast.Attribute):
                if call.func.attr == "update":
                    return self._is_state_var(call.func.value)
        return False

    def convert(self, node: ast.AST) -> ConversionResult:
        """转换 state.update()"""
        if not isinstance(node, ast.Expr):
            return ConversionResult.failure()

        call = node.value
        if not isinstance(call, ast.Call):
            return ConversionResult.failure()

        # 解析 update 的参数
        if call.args and isinstance(call.args[0], ast.Dict):
            dict_node = call.args[0]
            outputs = []
            code_lines = []

            for key_node, value_node in zip(dict_node.keys, dict_node.values):
                key = self._extract_string_key(key_node)
                if key:
                    outputs.append(key)
                    value_code = ast.unparse(value_node)
                    code_lines.append(f'{key} = {value_code}')

            if outputs:
                return ConversionResult.success_result(
                    code="\n".join(code_lines),
                    outputs=outputs
                )

        return ConversionResult.failure(error_message="无法解析 state.update()")


class StateConstructorRule(BaseRule):
    """
    状态构造函数规则

    转换 State(field=value, ...) 为 {"field": value, ...}
    这处理 dataclass 风格的状态类构造
    """

    def matches(self, node: ast.AST) -> bool:
        """判断是否为 State 构造函数调用"""
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                # State(...) 或 XxxState(...)
                func_name = node.func.id
                if func_name == "State" or func_name.endswith("State"):
                    return True
        return False

    def convert(self, node: ast.AST) -> ConversionResult:
        """转换 State() 构造函数为字典"""
        if not isinstance(node, ast.Call):
            return ConversionResult.failure()

        outputs = []
        dict_entries = []

        # 处理关键字参数: State(field=value, ...)
        for kw in node.keywords:
            if kw.arg:
                outputs.append(kw.arg)
                value_code = ast.unparse(kw.value)
                dict_entries.append(f'"{kw.arg}": {value_code}')

        # 处理位置参数（如果是字典）
        for arg in node.args:
            if isinstance(arg, ast.Dict):
                for key, value in zip(arg.keys, arg.values):
                    key_str = self._extract_string_key(key)
                    if key_str:
                        outputs.append(key_str)
                        value_code = ast.unparse(value)
                        dict_entries.append(f'"{key_str}": {value_code}')

        if dict_entries:
            code = "{" + ", ".join(dict_entries) + "}"
            return ConversionResult.success_result(code=code, outputs=outputs)

        return ConversionResult.failure(error_message="无法解析 State() 构造函数")


class StateAnnotatedAssignRule(StatementRule):
    """
    带类型注解的状态赋值规则

    转换: var: State = State(...) → var = {...}
    删除 State 类型注解并转换值
    """

    def matches(self, node: ast.AST) -> bool:
        """判断是否为带类型注解的赋值"""
        if isinstance(node, ast.AnnAssign):
            # 检查注解是否为 State 类型
            if isinstance(node.annotation, ast.Name):
                ann_name = node.annotation.id
                if ann_name == "State" or ann_name.endswith("State"):
                    return True
        return False

    def convert(self, node: ast.AST) -> ConversionResult:
        """转换带类型注解的赋值"""
        if not isinstance(node, ast.AnnAssign):
            return ConversionResult.failure()

        # 获取变量名
        if not isinstance(node.target, ast.Name):
            return ConversionResult.failure()

        var_name = node.target.id

        # 转换值
        if node.value:
            value_code = ast.unparse(node.value)
            # 如果值是 State() 构造函数，StateConstructorRule 会处理
            # 这里只移除类型注解
            code = f"{var_name} = {value_code}"
            return ConversionResult.success_result(code=code)

        return ConversionResult.failure(error_message="无法解析带类型注解的赋值")
