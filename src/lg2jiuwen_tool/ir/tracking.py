"""
迁移完整性追踪模块

提供实例级模式追踪和语句级全覆盖追踪，确保迁移过程中不遗漏任何代码。

核心类：
- PatternInstance / PatternRegistry: 实例级 LangGraph 模式追踪
- StatementInfo / FullStatementTracker: 语句级全覆盖追踪
- CompletenessChecker: 完整性验证器
"""

import ast
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple


class ConversionStatus(Enum):
    """转换状态枚举"""
    PENDING = "pending"       # 待处理
    CONVERTED = "converted"   # 已转换
    PRESERVED = "preserved"   # 原样保留
    DROPPED = "dropped"       # 被丢弃（错误状态）
    FAILED = "failed"         # 转换失败


class StatementCategory(Enum):
    """语句分类枚举 - 确保每条语句都被分类"""
    # LangGraph 相关
    LANGGRAPH_STATE_READ = "lg_state_read"      # state["key"]
    LANGGRAPH_STATE_WRITE = "lg_state_write"    # state["key"] = val
    LANGGRAPH_RETURN = "lg_return"              # return state / return END
    LANGGRAPH_API = "lg_api"                    # add_node, add_edge 等
    LANGGRAPH_ADVANCED = "lg_advanced"          # Command, Send, interrupt

    # LLM/工具相关
    LLM_CALL = "llm_call"                       # llm.invoke()
    TOOL_CALL = "tool_call"                     # tool.invoke()
    TOOL_DEFINITION = "tool_definition"         # @tool 装饰器

    # Python 基础
    PURE_PYTHON = "pure_python"                 # 纯 Python 逻辑
    IMPORT = "import"                           # import 语句
    FUNCTION_DEF = "function_def"               # 函数定义
    CLASS_DEF = "class_def"                     # 类定义
    PASS_STMT = "pass_stmt"                     # pass 语句

    # 外部依赖
    EXTERNAL_CALL = "external_call"             # 外部 API 调用

    # 未知
    UNKNOWN = "unknown"                         # 无法分类


# 定义哪些类别需要转换，哪些需要保留
CATEGORIES_TO_CONVERT = {
    StatementCategory.LANGGRAPH_STATE_READ,
    StatementCategory.LANGGRAPH_STATE_WRITE,
    StatementCategory.LANGGRAPH_RETURN,
    StatementCategory.LANGGRAPH_API,
    StatementCategory.LANGGRAPH_ADVANCED,
    StatementCategory.LLM_CALL,
    StatementCategory.TOOL_CALL,
    StatementCategory.TOOL_DEFINITION,
}

CATEGORIES_TO_PRESERVE = {
    StatementCategory.PURE_PYTHON,
    StatementCategory.IMPORT,
    StatementCategory.FUNCTION_DEF,
    StatementCategory.CLASS_DEF,
    StatementCategory.PASS_STMT,
    StatementCategory.EXTERNAL_CALL,
}


@dataclass
class PatternInstance:
    """
    模式实例 - 追踪每次 LangGraph 模式的出现

    每个 PatternInstance 代表源代码中一次具体的模式使用，
    用于确保所有模式都被正确转换。
    """
    id: str                       # 唯一标识 "file:line:col:type"
    pattern_type: str             # 模式类型 (state_access, add_node, Command 等)
    file_path: str                # 源文件路径
    line: int                     # 行号
    col: int                      # 列号
    original_code: str            # 原始代码片段
    status: ConversionStatus = ConversionStatus.PENDING
    converted_code: Optional[str] = None
    error_message: Optional[str] = None
    rule_used: Optional[str] = None

    def mark_converted(self, converted_code: str, rule: str) -> None:
        """标记为已转换"""
        self.status = ConversionStatus.CONVERTED
        self.converted_code = converted_code
        self.rule_used = rule

    def mark_preserved(self, reason: str = None) -> None:
        """标记为原样保留"""
        self.status = ConversionStatus.PRESERVED
        self.error_message = reason

    def mark_failed(self, error: str) -> None:
        """标记为转换失败"""
        self.status = ConversionStatus.FAILED
        self.error_message = error

    def mark_dropped(self, reason: str) -> None:
        """标记为被丢弃（错误状态）"""
        self.status = ConversionStatus.DROPPED
        self.error_message = reason


@dataclass
class PatternRegistry:
    """
    模式注册表 - 管理所有 PatternInstance

    提供注册、查询、更新和验证功能。
    """
    instances: Dict[str, PatternInstance] = field(default_factory=dict)

    def register(self, instance: PatternInstance) -> None:
        """注册新的模式实例"""
        self.instances[instance.id] = instance

    def create_and_register(
        self,
        pattern_type: str,
        file_path: str,
        line: int,
        col: int,
        original_code: str
    ) -> PatternInstance:
        """创建并注册新的模式实例"""
        instance_id = f"{file_path}:{line}:{col}:{pattern_type}"
        instance = PatternInstance(
            id=instance_id,
            pattern_type=pattern_type,
            file_path=file_path,
            line=line,
            col=col,
            original_code=original_code
        )
        self.register(instance)
        return instance

    def get(self, instance_id: str) -> Optional[PatternInstance]:
        """获取指定实例"""
        return self.instances.get(instance_id)

    def mark_converted(self, instance_id: str, converted_code: str, rule: str) -> bool:
        """标记实例为已转换"""
        instance = self.instances.get(instance_id)
        if instance:
            instance.mark_converted(converted_code, rule)
            return True
        return False

    def mark_preserved(self, instance_id: str, reason: str = None) -> bool:
        """标记实例为原样保留"""
        instance = self.instances.get(instance_id)
        if instance:
            instance.mark_preserved(reason)
            return True
        return False

    def mark_failed(self, instance_id: str, error: str) -> bool:
        """标记实例为转换失败"""
        instance = self.instances.get(instance_id)
        if instance:
            instance.mark_failed(error)
            return True
        return False

    def get_all(self) -> List[PatternInstance]:
        """获取所有实例"""
        return list(self.instances.values())

    def get_by_status(self, status: ConversionStatus) -> List[PatternInstance]:
        """按状态获取实例"""
        return [i for i in self.instances.values() if i.status == status]

    def get_pending(self) -> List[PatternInstance]:
        """获取所有待处理实例"""
        return self.get_by_status(ConversionStatus.PENDING)

    def get_converted(self) -> List[PatternInstance]:
        """获取所有已转换实例"""
        return self.get_by_status(ConversionStatus.CONVERTED)

    def get_failed(self) -> List[PatternInstance]:
        """获取所有失败实例"""
        failed = self.get_by_status(ConversionStatus.FAILED)
        dropped = self.get_by_status(ConversionStatus.DROPPED)
        return failed + dropped

    def get_by_type(self, pattern_type: str) -> List[PatternInstance]:
        """按模式类型获取实例"""
        return [i for i in self.instances.values() if i.pattern_type == pattern_type]

    def get_by_file(self, file_path: str) -> List[PatternInstance]:
        """按文件获取实例"""
        return [i for i in self.instances.values() if i.file_path == file_path]

    def get_statistics(self) -> Dict[str, int]:
        """获取统计信息"""
        stats = {status.value: 0 for status in ConversionStatus}
        stats["total"] = len(self.instances)
        for instance in self.instances.values():
            stats[instance.status.value] += 1
        return stats

    def get_type_statistics(self) -> Dict[str, int]:
        """获取按类型的统计信息"""
        stats: Dict[str, int] = {}
        for instance in self.instances.values():
            stats[instance.pattern_type] = stats.get(instance.pattern_type, 0) + 1
        return stats

    def validate_completeness(self) -> Tuple[bool, List[str]]:
        """验证完整性 - 检查是否所有实例都已处理"""
        errors = []
        for instance in self.instances.values():
            if instance.status == ConversionStatus.PENDING:
                errors.append(f"未处理: {instance.id} ({instance.pattern_type})")
            elif instance.status == ConversionStatus.DROPPED:
                errors.append(f"被丢弃: {instance.id} ({instance.pattern_type})")
            elif instance.status == ConversionStatus.FAILED:
                errors.append(f"转换失败: {instance.id} - {instance.error_message}")
        return len(errors) == 0, errors

    def clear(self) -> None:
        """清空所有实例"""
        self.instances.clear()


@dataclass
class StatementInfo:
    """
    语句信息 - 追踪每条语句的处理状态

    用于确保源代码中每条语句都被正确处理（转换或保留）。
    """
    file_path: str
    line: int
    col: int
    code: str
    category: StatementCategory
    action: str = "pending"  # pending/converted/preserved/dropped
    converted_code: Optional[str] = None
    notes: Optional[str] = None

    @property
    def id(self) -> str:
        """生成唯一标识"""
        return f"{self.file_path}:{self.line}:{self.col}"

    def mark_converted(self, converted_code: str = None) -> None:
        """标记为已转换"""
        self.action = "converted"
        self.converted_code = converted_code

    def mark_preserved(self, notes: str = None) -> None:
        """标记为原样保留"""
        self.action = "preserved"
        self.notes = notes

    def mark_dropped(self, reason: str) -> None:
        """标记为被丢弃"""
        self.action = "dropped"
        self.notes = reason


class FullStatementTracker:
    """
    全语句追踪器 - 确保 100% 代码覆盖

    扫描并分类所有语句，追踪每条语句的处理状态。
    """

    # LangGraph 相关的模块和函数
    LANGGRAPH_MODULES = {"langgraph", "langchain", "langchain_core", "langchain_openai"}
    LANGGRAPH_CLASSES = {"StateGraph", "MessageGraph", "Command", "Send"}
    LANGGRAPH_FUNCTIONS = {"add_node", "add_edge", "add_conditional_edges", "interrupt"}

    # LLM 相关的调用
    LLM_METHODS = {"invoke", "ainvoke", "stream", "astream", "bind_tools", "with_structured_output"}

    def __init__(self):
        self.statements: Dict[str, StatementInfo] = {}
        self._file_context: Dict[str, set] = {}  # 文件级上下文（导入的模块等）

    def scan_file(self, ast_tree: ast.AST, file_path: str, source_code: str = None) -> None:
        """扫描文件中的所有语句"""
        # 首先收集文件上下文（导入等）
        self._collect_file_context(ast_tree, file_path)

        # 然后扫描所有语句
        self._scan_statements(ast_tree, file_path, source_code)

    def _collect_file_context(self, ast_tree: ast.AST, file_path: str) -> None:
        """收集文件上下文信息"""
        context = set()
        for node in ast.walk(ast_tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    context.add(alias.name.split('.')[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    context.add(node.module.split('.')[0])
        self._file_context[file_path] = context

    def _scan_statements(self, ast_tree: ast.AST, file_path: str, source_code: str = None) -> None:
        """扫描所有语句"""
        source_lines = source_code.split('\n') if source_code else None

        for node in ast.walk(ast_tree):
            if isinstance(node, ast.stmt) and hasattr(node, 'lineno'):
                stmt_id = f"{file_path}:{node.lineno}:{node.col_offset}"

                # 获取代码片段
                try:
                    code = ast.unparse(node)
                except Exception:
                    if source_lines and node.lineno <= len(source_lines):
                        code = source_lines[node.lineno - 1].strip()
                    else:
                        code = "<unparseable>"

                # 分类语句
                category = self._classify_statement(node, file_path)

                self.statements[stmt_id] = StatementInfo(
                    file_path=file_path,
                    line=node.lineno,
                    col=node.col_offset,
                    code=code[:200] if len(code) > 200 else code,  # 限制长度
                    category=category
                )

    def _classify_statement(self, node: ast.stmt, file_path: str) -> StatementCategory:
        """分类语句"""
        # Import 语句
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return StatementCategory.IMPORT

        # 函数定义
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return StatementCategory.FUNCTION_DEF

        # 类定义
        if isinstance(node, ast.ClassDef):
            return StatementCategory.CLASS_DEF

        # Pass 语句
        if isinstance(node, ast.Pass):
            return StatementCategory.PASS_STMT

        # 表达式语句
        if isinstance(node, ast.Expr):
            return self._classify_expression(node.value, file_path)

        # 赋值语句
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            return self._classify_assignment(node, file_path)

        # Return 语句
        if isinstance(node, ast.Return):
            return self._classify_return(node, file_path)

        # Raise 语句（可能是 NodeInterrupt）
        if isinstance(node, ast.Raise):
            return self._classify_raise(node)

        # 其他语句默认为纯 Python
        return StatementCategory.PURE_PYTHON

    def _classify_expression(self, node: ast.expr, file_path: str) -> StatementCategory:
        """分类表达式语句"""
        if isinstance(node, ast.Call):
            return self._classify_call(node, file_path)
        return StatementCategory.PURE_PYTHON

    def _classify_call(self, node: ast.Call, file_path: str) -> StatementCategory:
        """分类函数调用"""
        func = node.func

        # 方法调用 (obj.method())
        if isinstance(func, ast.Attribute):
            method_name = func.attr

            # LangGraph API 调用
            if method_name in self.LANGGRAPH_FUNCTIONS:
                return StatementCategory.LANGGRAPH_API

            # LLM 调用
            if method_name in self.LLM_METHODS:
                return StatementCategory.LLM_CALL

            # 工具调用 (tool.invoke())
            if method_name == "invoke" and isinstance(func.value, ast.Name):
                return StatementCategory.TOOL_CALL

        # 直接函数调用
        if isinstance(func, ast.Name):
            func_name = func.id

            # interrupt() 调用
            if func_name == "interrupt":
                return StatementCategory.LANGGRAPH_ADVANCED

            # Command, Send 等
            if func_name in self.LANGGRAPH_CLASSES:
                return StatementCategory.LANGGRAPH_ADVANCED

        return StatementCategory.PURE_PYTHON

    def _classify_assignment(self, node: ast.stmt, file_path: str) -> StatementCategory:
        """分类赋值语句"""
        # 检查右侧是否是 LangGraph 相关调用
        if isinstance(node, ast.Assign):
            value = node.value
            if isinstance(value, ast.Call):
                call_category = self._classify_call(value, file_path)
                if call_category != StatementCategory.PURE_PYTHON:
                    return call_category

            # 检查左侧是否是 state 访问
            for target in node.targets:
                if self._is_state_access(target):
                    return StatementCategory.LANGGRAPH_STATE_WRITE

        elif isinstance(node, ast.AugAssign):
            if self._is_state_access(node.target):
                return StatementCategory.LANGGRAPH_STATE_WRITE

        return StatementCategory.PURE_PYTHON

    def _classify_return(self, node: ast.Return, file_path: str) -> StatementCategory:
        """分类 return 语句"""
        if node.value is None:
            return StatementCategory.PURE_PYTHON

        # return Command(...) 或 return [Send(...)]
        if isinstance(node.value, ast.Call):
            if isinstance(node.value.func, ast.Name):
                if node.value.func.id in ("Command", "Send"):
                    return StatementCategory.LANGGRAPH_ADVANCED

        # return [Send(...) for ...] 列表推导
        if isinstance(node.value, ast.ListComp):
            elt = node.value.elt
            if isinstance(elt, ast.Call) and isinstance(elt.func, ast.Name):
                if elt.func.id == "Send":
                    return StatementCategory.LANGGRAPH_ADVANCED

        # return state 或 return END
        if isinstance(node.value, ast.Name):
            if node.value.id in ("state", "END"):
                return StatementCategory.LANGGRAPH_RETURN

        # return {"key": val} 字典返回
        if isinstance(node.value, ast.Dict):
            return StatementCategory.LANGGRAPH_RETURN

        return StatementCategory.PURE_PYTHON

    def _classify_raise(self, node: ast.Raise) -> StatementCategory:
        """分类 raise 语句"""
        if node.exc and isinstance(node.exc, ast.Call):
            if isinstance(node.exc.func, ast.Name):
                if node.exc.func.id == "NodeInterrupt":
                    return StatementCategory.LANGGRAPH_ADVANCED
        return StatementCategory.PURE_PYTHON

    def _is_state_access(self, node: ast.expr) -> bool:
        """检查是否是 state 访问"""
        if isinstance(node, ast.Subscript):
            if isinstance(node.value, ast.Name):
                if node.value.id in ("state", "State"):
                    return True
        return False

    def mark_handled(self, stmt_id: str, action: str, converted_code: str = None) -> bool:
        """标记语句已处理"""
        if stmt_id in self.statements:
            stmt = self.statements[stmt_id]
            if action == "converted":
                stmt.mark_converted(converted_code)
            elif action == "preserved":
                stmt.mark_preserved()
            elif action == "dropped":
                stmt.mark_dropped(converted_code or "dropped")
            return True
        return False

    def get_unhandled(self) -> List[StatementInfo]:
        """获取未处理的语句"""
        return [s for s in self.statements.values() if s.action == "pending"]

    def get_by_category(self, category: StatementCategory) -> List[StatementInfo]:
        """按类别获取语句"""
        return [s for s in self.statements.values() if s.category == category]

    def get_by_file(self, file_path: str) -> List[StatementInfo]:
        """按文件获取语句"""
        return [s for s in self.statements.values() if s.file_path == file_path]

    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = {
            "total": len(self.statements),
            "by_action": {"pending": 0, "converted": 0, "preserved": 0, "dropped": 0},
            "by_category": {}
        }

        for stmt in self.statements.values():
            stats["by_action"][stmt.action] = stats["by_action"].get(stmt.action, 0) + 1
            cat_name = stmt.category.value
            stats["by_category"][cat_name] = stats["by_category"].get(cat_name, 0) + 1

        return stats

    def validate_full_coverage(self) -> Tuple[bool, Dict[str, Any]]:
        """验证完整覆盖"""
        stats = self.get_statistics()
        issues = []

        for stmt in self.statements.values():
            if stmt.action == "pending":
                issues.append(f"未处理: {stmt.id} [{stmt.category.value}] {stmt.code[:50]}")
            elif stmt.action == "dropped":
                issues.append(f"被丢弃: {stmt.id} [{stmt.category.value}] {stmt.notes}")

        total = stats["total"]
        converted = stats["by_action"]["converted"]
        preserved = stats["by_action"]["preserved"]

        coverage_rate = (converted + preserved) / total if total > 0 else 1.0
        success = stats["by_action"]["pending"] == 0 and stats["by_action"]["dropped"] == 0

        return success, {
            "statistics": stats,
            "coverage_rate": coverage_rate,
            "issues": issues
        }

    def clear(self) -> None:
        """清空所有语句"""
        self.statements.clear()
        self._file_context.clear()


class CompletenessChecker:
    """
    完整性检查器

    整合 PatternRegistry 和 FullStatementTracker，
    提供全面的完整性验证。
    """

    def __init__(
        self,
        pattern_registry: PatternRegistry,
        statement_tracker: FullStatementTracker
    ):
        self.patterns = pattern_registry
        self.statements = statement_tracker

    def run_checks(self) -> Dict[str, Any]:
        """运行所有检查"""
        results = {
            "pattern_check": self._check_patterns(),
            "statement_check": self._check_statements(),
            "cross_check": self._cross_validate()
        }

        # 计算总体结果
        results["overall_passed"] = all(
            r.get("passed", False) for r in results.values()
        )

        # 汇总错误
        all_errors = []
        for key, result in results.items():
            if key != "overall_passed":
                errors = result.get("errors", result.get("issues", []))
                all_errors.extend(errors)
        results["all_errors"] = all_errors

        return results

    def _check_patterns(self) -> Dict[str, Any]:
        """检查模式完整性"""
        passed, errors = self.patterns.validate_completeness()
        stats = self.patterns.get_statistics()
        return {
            "passed": passed,
            "statistics": stats,
            "errors": errors
        }

    def _check_statements(self) -> Dict[str, Any]:
        """检查语句完整性"""
        passed, details = self.statements.validate_full_coverage()
        return {
            "passed": passed,
            **details
        }

    def _cross_validate(self) -> Dict[str, Any]:
        """交叉验证 - 确保 pattern 和 statement 状态一致"""
        issues = []

        for instance in self.patterns.instances.values():
            stmt_id = f"{instance.file_path}:{instance.line}:{instance.col}"

            if stmt_id in self.statements.statements:
                stmt = self.statements.statements[stmt_id]

                # 检查状态一致性
                if instance.status == ConversionStatus.CONVERTED:
                    if stmt.action not in ("converted", "preserved"):
                        issues.append(
                            f"状态不一致: {stmt_id} - "
                            f"pattern={instance.status.value}, stmt={stmt.action}"
                        )
                elif instance.status == ConversionStatus.PRESERVED:
                    if stmt.action != "preserved":
                        issues.append(
                            f"状态不一致: {stmt_id} - "
                            f"pattern={instance.status.value}, stmt={stmt.action}"
                        )

        return {
            "passed": len(issues) == 0,
            "issues": issues
        }

    def get_summary(self) -> Dict[str, Any]:
        """获取检查摘要"""
        results = self.run_checks()

        pattern_stats = self.patterns.get_statistics()
        stmt_stats = self.statements.get_statistics()

        return {
            "overall_passed": results["overall_passed"],
            "pattern_summary": {
                "total": pattern_stats["total"],
                "converted": pattern_stats["converted"],
                "pending": pattern_stats["pending"],
                "failed": pattern_stats["failed"] + pattern_stats["dropped"]
            },
            "statement_summary": {
                "total": stmt_stats["total"],
                "converted": stmt_stats["by_action"]["converted"],
                "preserved": stmt_stats["by_action"]["preserved"],
                "pending": stmt_stats["by_action"]["pending"],
                "dropped": stmt_stats["by_action"]["dropped"]
            },
            "error_count": len(results["all_errors"])
        }
