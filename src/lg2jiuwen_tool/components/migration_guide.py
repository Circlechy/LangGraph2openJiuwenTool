"""
迁移指导文档生成器

分析生成的代码，检测需要手动处理的部分，生成用户友好的迁移指导文档
"""

import ast
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple


@dataclass
class UndefinedReference:
    """未定义的引用"""
    name: str
    file: str
    line: int
    context: str  # 所在代码行
    suggested_action: str


@dataclass
class MigrationIssue:
    """迁移问题"""
    category: str  # 'import', 'undefined_ref', 'langgraph_pattern', 'external_dep'
    severity: str  # 'error', 'warning', 'info'
    file: str
    line: int
    description: str
    original_code: str
    suggested_fix: str


@dataclass
class ComponentAnalysis:
    """组件分析结果"""
    name: str
    file_path: str
    issues: List[MigrationIssue] = field(default_factory=list)
    can_run: bool = True


@dataclass
class MigrationGuide:
    """迁移指导"""
    project_name: str
    components: List[ComponentAnalysis] = field(default_factory=list)
    total_issues: int = 0
    critical_issues: int = 0


class MigrationGuideGenerator:
    """迁移指导文档生成器"""

    # Python 内置名称
    BUILTINS = {
        "abs", "all", "any", "ascii", "bin", "bool", "breakpoint", "bytearray",
        "bytes", "callable", "chr", "classmethod", "compile", "complex",
        "delattr", "dict", "dir", "divmod", "enumerate", "eval", "exec",
        "filter", "float", "format", "frozenset", "getattr", "globals",
        "hasattr", "hash", "help", "hex", "id", "input", "int", "isinstance",
        "issubclass", "iter", "len", "list", "locals", "map", "max",
        "memoryview", "min", "next", "object", "oct", "open", "ord", "pow",
        "print", "property", "range", "repr", "reversed", "round", "set",
        "setattr", "slice", "sorted", "staticmethod", "str", "sum", "super",
        "tuple", "type", "vars", "zip",
        "True", "False", "None", "Ellipsis", "NotImplemented",
        "Exception", "BaseException", "ValueError", "TypeError", "KeyError",
        "IndexError", "AttributeError", "ImportError", "RuntimeError",
        "StopIteration", "AssertionError", "OSError", "FileNotFoundError",
    }

    # openJiuwen 框架提供的名称
    OPENJIUWEN_NAMES = {
        "WorkflowComponent", "ComponentExecutable", "Input", "Output",
        "Session", "ModelContext", "Workflow", "Start", "End",
    }

    # LangGraph 特有模式
    LANGGRAPH_PATTERNS = {
        "state.": "LangGraph 状态访问，需转换为 inputs.get() 或 session",
        "runtime.": "LangGraph 运行时访问，需转换为 session",
        "config.": "LangGraph 配置访问，需转换为组件参数或 context",
        "RunnableConfig": "LangGraph 配置类型，openJiuwen 不需要",
        ".invoke(": "可能是 LangGraph 工具调用，需检查",
        "END": "LangGraph 终止标记，openJiuwen 使用 'end'",
    }

    def __init__(self):
        pass

    def analyze_project(self, output_dir: str, project_name: str) -> MigrationGuide:
        """分析生成的项目，生成迁移指导"""
        guide = MigrationGuide(project_name=project_name)

        # 找到生成的包目录
        agent_dirs = [
            d for d in os.listdir(output_dir)
            if os.path.isdir(os.path.join(output_dir, d))
            and not d.startswith('.')
            and d not in ('resources', '__pycache__')
        ]

        if not agent_dirs:
            return guide

        agent_dir = os.path.join(output_dir, agent_dirs[0])
        comp_dir = os.path.join(agent_dir, 'components')

        if not os.path.exists(comp_dir):
            return guide

        # 分析每个组件
        for comp_file in os.listdir(comp_dir):
            if comp_file.endswith('.py') and comp_file != '__init__.py':
                file_path = os.path.join(comp_dir, comp_file)
                analysis = self._analyze_component(file_path, comp_file)
                guide.components.append(analysis)
                guide.total_issues += len(analysis.issues)
                guide.critical_issues += sum(
                    1 for i in analysis.issues if i.severity == 'error'
                )

        return guide

    def _analyze_component(self, file_path: str, file_name: str) -> ComponentAnalysis:
        """分析单个组件文件"""
        analysis = ComponentAnalysis(
            name=file_name.replace('.py', '').replace('_comp', ''),
            file_path=file_path
        )

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
                lines = content.split('\n')
        except Exception as e:
            analysis.issues.append(MigrationIssue(
                category='file_error',
                severity='error',
                file=file_name,
                line=0,
                description=f"无法读取文件: {e}",
                original_code="",
                suggested_fix="检查文件权限和编码"
            ))
            analysis.can_run = False
            return analysis

        try:
            tree = ast.parse(content)
        except SyntaxError as e:
            analysis.issues.append(MigrationIssue(
                category='syntax_error',
                severity='error',
                file=file_name,
                line=e.lineno or 0,
                description=f"语法错误: {e.msg}",
                original_code=lines[e.lineno - 1] if e.lineno and e.lineno <= len(lines) else "",
                suggested_fix="修复 Python 语法错误"
            ))
            analysis.can_run = False
            return analysis

        # 收集导入的名称
        imported_names = self._collect_imports(tree)

        # 收集定义的名称
        defined_names = self._collect_definitions(tree)

        # 合并已知名称
        known_names = imported_names | defined_names | self.BUILTINS | self.OPENJIUWEN_NAMES

        # 检查未定义的引用
        undefined = self._find_undefined_references(tree, known_names, lines)
        for ref in undefined:
            analysis.issues.append(MigrationIssue(
                category='undefined_ref',
                severity='error',
                file=file_name,
                line=ref.line,
                description=f"未定义的引用: {ref.name}",
                original_code=ref.context,
                suggested_fix=ref.suggested_action
            ))
            analysis.can_run = False

        # 检查 LangGraph 特有模式
        langgraph_issues = self._find_langgraph_patterns(content, lines)
        for issue in langgraph_issues:
            issue.file = file_name
            analysis.issues.append(issue)
            if issue.severity == 'error':
                analysis.can_run = False

        return analysis

    def _collect_imports(self, tree: ast.AST) -> Set[str]:
        """收集导入的名称"""
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    names.add(alias.asname or alias.name.split('.')[0])
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    names.add(alias.asname or alias.name)
        return names

    def _collect_definitions(self, tree: ast.AST) -> Set[str]:
        """收集定义的名称"""
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        names.add(target.id)
            elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                names.add(node.name)
                for arg in node.args.args:
                    names.add(arg.arg)
            elif isinstance(node, ast.ClassDef):
                names.add(node.name)
            elif isinstance(node, ast.For):
                if isinstance(node.target, ast.Name):
                    names.add(node.target.id)
            elif isinstance(node, ast.comprehension):
                if isinstance(node.target, ast.Name):
                    names.add(node.target.id)
        return names

    def _find_undefined_references(
        self, tree: ast.AST, known_names: Set[str], lines: List[str]
    ) -> List[UndefinedReference]:
        """查找未定义的引用"""
        undefined = []

        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                name = node.id
                if name not in known_names and name[0].isupper():
                    line_content = lines[node.lineno - 1] if node.lineno <= len(lines) else ""
                    suggested = self._suggest_fix_for_undefined(name)
                    undefined.append(UndefinedReference(
                        name=name,
                        file="",
                        line=node.lineno,
                        context=line_content.strip(),
                        suggested_action=suggested
                    ))

        # 去重
        seen = set()
        unique = []
        for ref in undefined:
            key = (ref.name, ref.line)
            if key not in seen:
                seen.add(key)
                unique.append(ref)

        return unique

    def _suggest_fix_for_undefined(self, name: str) -> str:
        """为未定义的名称建议修复方案"""
        suggestions = {
            "Configuration": "删除或替换为组件参数配置",
            "Config": "删除或替换为组件参数配置",
            "State": "删除，使用 inputs 参数",
            "Context": "删除或使用 ModelContext",
            "Agents": "需要从原项目复制或重新实现",
            "GmailToolsClass": "需要从原项目复制或重新实现",
            "Console": "添加 'from rich.console import Console'",
            "SQLAlchemy": "添加 'from flask_sqlalchemy import SQLAlchemy'",
        }
        return suggestions.get(name, f"添加对应的 import 或删除此引用")

    def _find_langgraph_patterns(
        self, content: str, lines: List[str]
    ) -> List[MigrationIssue]:
        """查找 LangGraph 特有模式"""
        issues = []

        # 使用 AST 找出所有文档字符串所在的行号
        docstring_lines = self._find_docstring_lines(content)

        for i, line in enumerate(lines, 1):
            # 跳过注释和文档字符串
            if line.strip().startswith('#'):
                continue
            if i in docstring_lines:
                continue

            for pattern, description in self.LANGGRAPH_PATTERNS.items():
                if pattern in line:
                    # 确定严重程度
                    severity = 'error' if pattern in ('state.', 'runtime.') else 'warning'

                    suggested_fix = self._suggest_langgraph_fix(pattern, line)

                    issues.append(MigrationIssue(
                        category='langgraph_pattern',
                        severity=severity,
                        file="",
                        line=i,
                        description=description,
                        original_code=line.strip(),
                        suggested_fix=suggested_fix
                    ))

        return issues

    def _find_docstring_lines(self, content: str) -> Set[int]:
        """找出所有文档字符串所在的行号"""
        docstring_lines = set()

        try:
            tree = ast.parse(content)
        except SyntaxError:
            return docstring_lines

        for node in ast.walk(tree):
            # 检查函数、类、模块的文档字符串
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
                if (node.body and isinstance(node.body[0], ast.Expr) and
                    isinstance(node.body[0].value, (ast.Str, ast.Constant))):
                    docstring_node = node.body[0]
                    # 添加文档字符串的所有行
                    for line_no in range(docstring_node.lineno, docstring_node.end_lineno + 1):
                        docstring_lines.add(line_no)

            # 检查独立的字符串表达式（可能是文档字符串）
            if isinstance(node, ast.Expr) and isinstance(node.value, (ast.Str, ast.Constant)):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    for line_no in range(node.lineno, node.end_lineno + 1):
                        docstring_lines.add(line_no)
                elif isinstance(node.value, ast.Str):
                    for line_no in range(node.lineno, node.end_lineno + 1):
                        docstring_lines.add(line_no)

        return docstring_lines

    def _suggest_langgraph_fix(self, pattern: str, line: str) -> str:
        """为 LangGraph 模式建议修复"""
        if pattern == "state.":
            # 尝试提取字段名
            import re
            match = re.search(r'state\.(\w+)', line)
            if match:
                field = match.group(1)
                return f"替换为 inputs.get('{field}') 或 session.get_global_state('{field}')"
            return "替换为 inputs.get('field') 或 session.get_global_state('field')"

        if pattern == "runtime.":
            return "替换为 session 的对应方法"

        if pattern == "config.":
            return "将配置移到组件 __init__ 参数中"

        if pattern == "END":
            return "替换为 'end' 字符串"

        return "需要根据上下文手动修复"

    def generate_markdown(self, guide: MigrationGuide) -> str:
        """生成 Markdown 格式的迁移指导文档"""
        lines = [
            f"# {guide.project_name} 迁移指导文档",
            "",
            f"本文档由 LG2Jiuwen 自动生成，列出了需要手动处理的迁移问题。",
            "",
            "## 概览",
            "",
            f"- **总问题数**: {guide.total_issues}",
            f"- **严重问题**: {guide.critical_issues}",
            f"- **组件数**: {len(guide.components)}",
            "",
        ]

        if guide.critical_issues == 0:
            lines.extend([
                "✅ **无严重问题，代码应该可以正常运行**",
                "",
            ])
        else:
            lines.extend([
                "⚠️ **存在严重问题，需要手动修复后才能运行**",
                "",
            ])

        # 按组件列出问题
        lines.append("## 组件问题详情")
        lines.append("")

        for comp in guide.components:
            status = "✅" if comp.can_run else "❌"
            lines.append(f"### {status} {comp.name}")
            lines.append("")

            if not comp.issues:
                lines.append("无问题")
                lines.append("")
                continue

            # 按类别分组
            by_category: Dict[str, List[MigrationIssue]] = {}
            for issue in comp.issues:
                if issue.category not in by_category:
                    by_category[issue.category] = []
                by_category[issue.category].append(issue)

            for category, issues in by_category.items():
                category_names = {
                    'undefined_ref': '未定义的引用',
                    'langgraph_pattern': 'LangGraph 模式',
                    'syntax_error': '语法错误',
                    'file_error': '文件错误',
                }
                lines.append(f"#### {category_names.get(category, category)}")
                lines.append("")
                lines.append("| 行号 | 问题 | 原始代码 | 修复建议 |")
                lines.append("|------|------|----------|----------|")

                for issue in issues:
                    severity_icon = "🔴" if issue.severity == 'error' else "🟡"
                    code = issue.original_code[:40] + "..." if len(issue.original_code) > 40 else issue.original_code
                    code = code.replace("|", "\\|")
                    fix = issue.suggested_fix[:50] + "..." if len(issue.suggested_fix) > 50 else issue.suggested_fix
                    lines.append(f"| {issue.line} | {severity_icon} {issue.description[:30]} | `{code}` | {fix} |")

                lines.append("")

        # 添加通用修复指南
        lines.extend([
            "## 通用修复指南",
            "",
            "### 1. 未定义的引用",
            "",
            "这类问题通常是因为原项目的内部模块被过滤掉了。解决方案：",
            "",
            "- **如果是简单类/函数**：从原项目复制到迁移后的项目",
            "- **如果是复杂依赖**：考虑重新实现或使用 openJiuwen 等效功能",
            "- **如果是配置类**：将配置值硬编码或移到 config.py",
            "",
            "### 2. LangGraph 模式转换",
            "",
            "| LangGraph 代码 | openJiuwen 等效代码 |",
            "|----------------|---------------------|",
            "| `state.messages` | `inputs.get('messages')` |",
            "| `state['key']` | `inputs.get('key')` |",
            "| `return {'key': val}` | `return {'key': val}` (保持不变) |",
            "| `runtime.context.xxx` | `session.get_context('xxx')` |",
            "| `END` | `'end'` |",
            "",
            "### 3. 常见第三方库导入",
            "",
            "如果遇到 `NameError: name 'XXX' is not defined`，添加对应的导入：",
            "",
            "```python",
            "from rich.console import Console  # Console",
            "from colorama import Fore, Style  # Fore, Style",
            "from sqlalchemy import create_engine  # SQLAlchemy 相关",
            "from pydantic import BaseModel  # Pydantic 相关",
            "```",
            "",
            "---",
            "",
            "*由 LG2Jiuwen 自动生成*",
        ])

        return '\n'.join(lines)


def generate_migration_guide(output_dir: str, project_name: str) -> Tuple[MigrationGuide, str]:
    """生成迁移指导文档的便捷函数"""
    generator = MigrationGuideGenerator()
    guide = generator.analyze_project(output_dir, project_name)
    markdown = generator.generate_markdown(guide)
    return guide, markdown
