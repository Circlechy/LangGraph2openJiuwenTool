"""
边和返回规则

处理 return 语句和边定义的转换
"""

import ast
from typing import Any, Dict, List, Optional

from .base import BaseRule, StatementRule, ConversionResult


class ReturnRule(StatementRule):
    """
    返回语句规则

    转换:
    - return state → return {"key1": key1, "key2": key2, ...}
    - return END → return "end"
    - return {"key": value} → return {"key": value}
    - return "node_name" → return "node_name"
    """

    def matches(self, node: ast.AST) -> bool:
        """判断是否为返回语句"""
        return isinstance(node, ast.Return)

    def convert(self, node: ast.AST) -> ConversionResult:
        """转换返回语句"""
        if not isinstance(node, ast.Return):
            return ConversionResult.failure()

        if node.value is None:
            return ConversionResult.success_result(code="return {}")

        # return END
        if isinstance(node.value, ast.Name) and node.value.id == "END":
            return ConversionResult.success_result(code='return "end"')

        # return state (变量名)
        if isinstance(node.value, ast.Name):
            var_name = node.value.id
            if var_name.lower() in ("state", "state_"):
                # 使用占位符，code_generator 会替换为实际的输出字典
                return ConversionResult.success_result(
                    code='return __COLLECTED_OUTPUTS__',
                    outputs=[]
                )
            else:
                # 可能是路由返回
                return ConversionResult.success_result(
                    code=f'return {ast.unparse(node.value)}'
                )

        # return {"key": value}
        if isinstance(node.value, ast.Dict):
            outputs = []
            for key in node.value.keys:
                if isinstance(key, ast.Constant) and isinstance(key.value, str):
                    outputs.append(key.value)
                elif isinstance(key, ast.Str):
                    outputs.append(key.s)

            return ConversionResult.success_result(
                code=f'return {ast.unparse(node.value)}',
                outputs=outputs
            )

        # return "string" (路由返回)
        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            value = node.value.value
            # END 转换为 "end"
            if value == "END":
                return ConversionResult.success_result(code='return "end"')
            return ConversionResult.success_result(code=f'return "{value}"')

        # 条件表达式: return END if condition else "node"
        if isinstance(node.value, ast.IfExp):
            return self._convert_conditional_return(node.value)

        # 其他情况
        return ConversionResult.success_result(
            code=f'return {ast.unparse(node.value)}'
        )

    def _convert_conditional_return(self, node: ast.IfExp) -> ConversionResult:
        """转换条件返回"""
        # 转换条件
        test_code = self._convert_condition(node.test)

        # 转换 body (if 分支)
        body_code = self._convert_return_value(node.body)

        # 转换 orelse (else 分支)
        orelse_code = self._convert_return_value(node.orelse)

        return ConversionResult.success_result(
            code=f'return {body_code} if {test_code} else {orelse_code}'
        )

    def _convert_condition(self, node: ast.AST) -> str:
        """转换条件表达式"""
        # state.get("key") → inputs.get("key")
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr == "get":
                if isinstance(node.func.value, ast.Name):
                    if node.func.value.id.lower() in ("state",):
                        if node.args:
                            key = ast.unparse(node.args[0])
                            return f'inputs.get({key})'

        # state["key"] → inputs["key"]
        if isinstance(node, ast.Subscript):
            if isinstance(node.value, ast.Name):
                if node.value.id.lower() in ("state",):
                    return f'inputs[{ast.unparse(node.slice)}]'

        return ast.unparse(node)

    def _convert_return_value(self, node: ast.AST) -> str:
        """转换返回值"""
        if isinstance(node, ast.Name) and node.id == "END":
            return '"end"'
        if isinstance(node, ast.Constant) and node.value == "END":
            return '"end"'
        return ast.unparse(node)


class EdgeExtractor:
    """
    边提取器

    从 AST 中提取边定义（不是规则，是提取器）
    """

    def extract_edges(self, tree: ast.AST) -> List[Dict[str, Any]]:
        """提取所有边定义"""
        edges = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "add_edge":
                    parsed_edges = self._parse_simple_edge(node)
                    if parsed_edges:
                        edges.extend(parsed_edges)
                elif node.func.attr == "add_conditional_edges":
                    edge = self._parse_conditional_edge(node)
                    if edge:
                        edges.append(edge)
        return edges

    def _parse_simple_edge(self, node: ast.Call) -> Optional[List[Dict[str, Any]]]:
        """
        解析简单边

        支持:
        - add_edge("from", "to") -> 单条边
        - add_edge(["node1", "node2"], "target") -> 多条边（展开）
        - add_edge(START, "node") -> 从起点开始
        - add_edge("node", END) -> 到终点结束

        注意：只接受字符串常量和 LangGraph 的 START/END 常量
        不接受任意变量名（如 start_node, end_node），这些是动态图构建的变量
        """
        if len(node.args) < 2:
            return None

        # 获取目标节点 - 只接受字符串常量或 START/END
        target = self._get_edge_node_value(node.args[1])
        if not target:
            return None

        # 检查第一个参数是否为列表（多源边）
        if isinstance(node.args[0], ast.List):
            edges = []
            for elt in node.args[0].elts:
                source = self._get_edge_node_value(elt)
                if source:
                    edges.append({
                        "source": source,
                        "target": target,
                        "is_conditional": False
                    })
            return edges if edges else None
        else:
            source = self._get_edge_node_value(node.args[0])

            if source and target:
                return [{
                    "source": source,
                    "target": target,
                    "is_conditional": False
                }]
            return None

    def _get_edge_node_value(self, node: ast.AST) -> Optional[str]:
        """
        获取边的节点值

        只接受:
        1. 字符串常量（如 "Supervisor", "think"）
        2. LangGraph 特殊常量（START -> "start", END -> "end"）

        不接受任意变量名（如 start_node, end_node），这些是动态构建的
        """
        # 首先尝试字符串常量
        string_val = self._get_string_value(node)
        if string_val is not None:
            # 处理字符串形式的 END
            if string_val == "END":
                return "end"
            return string_val

        # 只接受 LangGraph 的特殊常量 START/END
        if isinstance(node, ast.Name):
            if node.id == "START":
                return "start"
            elif node.id == "END":
                return "end"
            # 其他变量名不接受（如 start_node, end_node）
            return None

        return None

    def _parse_conditional_edge(self, node: ast.Call) -> Optional[Dict[str, Any]]:
        """解析条件边"""
        if len(node.args) < 2:
            return None

        # 只接受字符串常量作为源节点
        source = self._get_string_value(node.args[0])
        if not source:
            return None

        # 第二个参数是路由函数
        router_func = None
        if isinstance(node.args[1], ast.Name):
            router_func = node.args[1].id

        # 第三个参数是映射
        condition_map = {}
        if len(node.args) >= 3 and isinstance(node.args[2], ast.Dict):
            for key, value in zip(node.args[2].keys, node.args[2].values):
                # 使用 _get_edge_node_value 确保只接受有效的节点名
                k = self._get_edge_node_value(key)
                v = self._get_edge_node_value(value)
                if k and v:
                    condition_map[k] = v

        return {
            "source": source,
            "target": None,
            "is_conditional": True,
            "router_func": router_func,
            "condition_map": condition_map
        }

    def _get_string_value(self, node: ast.AST) -> Optional[str]:
        """获取字符串值"""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Str):
            return node.s
        return None

    def _get_name_value(self, node: ast.AST) -> Optional[str]:
        """获取名称值"""
        if isinstance(node, ast.Name):
            return node.id
        return None
