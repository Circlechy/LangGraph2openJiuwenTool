"""
项目检测组件

检测项目类型（单文件/多文件），分析文件依赖关系
"""

import ast
import os
from typing import Any, Dict, List, Set, Tuple

from openjiuwen.core.workflow import WorkflowComponent
from openjiuwen.core.workflow import ComponentExecutable, Input, Output
from openjiuwen.core.workflow.components import Session
from openjiuwen.core.context_engine import ModelContext


class ProjectDetectorComp(WorkflowComponent, ComponentExecutable):
    """
    项目检测组件

    功能：
    - 检测输入是单文件还是目录
    - 扫描目录下所有 Python 文件
    - 分析文件间的 import 依赖关系
    - 按拓扑排序返回处理顺序
    """

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
        # 从 inputs 获取
        source_path = inputs.get("source_path", "")

        # 判断是文件还是目录
        if os.path.isfile(source_path):
            if not source_path.endswith(".py"):
                raise ValueError(f"不支持的文件类型: {source_path}")

            # 检查文件是否有相对导入，如果有则自动扩展为多文件项目
            has_relative_imports = self._has_relative_imports(source_path)

            if has_relative_imports:
                # 使用依赖分析器分析所有相关文件
                from .dependency_analyzer import DependencyAnalyzer

                # 项目根目录是包含该文件的最近的包目录
                project_root = self._find_project_root(source_path)
                analyzer = DependencyAnalyzer(project_root)
                graph = analyzer.analyze([os.path.abspath(source_path)])

                # 获取所有内部依赖文件
                all_files = list(graph.nodes.keys())
                if not all_files:
                    all_files = [os.path.abspath(source_path)]

                # 按依赖顺序排序
                order = graph.get_dependency_order()
                if not order:
                    order = all_files

                return {
                    "is_multi_file": True,
                    "file_list": all_files,
                    "dependency_order": order,
                    "project_root": project_root,
                    "dependency_graph": graph  # 传递依赖图供后续使用
                }
            else:
                # 真正的单文件模式
                return {
                    "is_multi_file": False,
                    "file_list": [source_path],
                    "dependency_order": [source_path],
                    "project_root": os.path.dirname(source_path) or "."
                }
        elif os.path.isdir(source_path):
            # 多文件模式
            files = self._scan_python_files(source_path)
            if not files:
                raise ValueError(f"目录中没有 Python 文件: {source_path}")

            deps = self._analyze_dependencies(files, source_path)
            order = self._topological_sort(deps, files)

            return {
                "is_multi_file": True,
                "file_list": files,
                "dependency_order": order,
                "project_root": source_path
            }
        else:
            raise ValueError(f"路径不存在: {source_path}")

    # 扫描时需要排除的目录
    EXCLUDED_DIRS = {
        "__pycache__", ".venv", "venv", ".env", "env",
        "node_modules", ".git", ".tox", ".mypy_cache",
        ".pytest_cache", "__pypackages__",
    }

    def _scan_python_files(self, directory: str) -> List[str]:
        """扫描目录下所有 Python 文件（包括 __init__.py）"""
        python_files = []
        for root, dirs, files in os.walk(directory):
            # 原地修改 dirs 列表，让 os.walk 跳过排除目录
            dirs[:] = [d for d in dirs if d not in self.EXCLUDED_DIRS]
            for file in files:
                if file.endswith(".py"):
                    full_path = os.path.join(root, file)
                    python_files.append(full_path)
        return sorted(python_files)

    def _file_to_module(self, file_path: str, project_root: str) -> str:
        """将文件路径转换为模块名"""
        rel_path = os.path.relpath(file_path, project_root)
        module = rel_path.replace(os.sep, ".").replace("/", ".")
        if module.endswith(".py"):
            module = module[:-3]
        return module

    def _analyze_dependencies(
        self,
        files: List[str],
        project_root: str
    ) -> Dict[str, List[str]]:
        """
        分析文件间依赖关系

        返回: {file_path: [dependent_file_paths]}
        """
        # 建立模块名到文件路径的映射
        module_to_file: Dict[str, str] = {}
        for file_path in files:
            module = self._file_to_module(file_path, project_root)
            module_to_file[module] = file_path
            # 也记录包名（不带最后一级）
            parts = module.split(".")
            if len(parts) > 1:
                parent = ".".join(parts[:-1])
                if parent not in module_to_file:
                    module_to_file[parent] = file_path

        deps: Dict[str, List[str]] = {f: [] for f in files}

        for file_path in files:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                tree = ast.parse(content)
            except (SyntaxError, UnicodeDecodeError):
                continue

            for node in ast.walk(tree):
                imported_modules = self._get_imported_modules(node)
                for module in imported_modules:
                    # 检查是否为项目内部模块
                    if module in module_to_file:
                        dep_file = module_to_file[module]
                        if dep_file != file_path and dep_file not in deps[file_path]:
                            deps[file_path].append(dep_file)

        return deps

    def _get_imported_modules(self, node: ast.AST) -> List[str]:
        """从 import 语句中提取模块名"""
        modules = []
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                modules.append(node.module)
                # 也添加被导入的名称作为可能的子模块
                for alias in node.names:
                    modules.append(f"{node.module}.{alias.name}")
        return modules

    def _topological_sort(
        self,
        deps: Dict[str, List[str]],
        files: List[str]
    ) -> List[str]:
        """
        拓扑排序

        确保被依赖的文件先处理
        """
        in_degree: Dict[str, int] = {f: 0 for f in files}
        graph: Dict[str, List[str]] = {f: [] for f in files}

        # 构建图：如果 A 依赖 B，则 B -> A
        for file, dependencies in deps.items():
            for dep in dependencies:
                if dep in graph:
                    graph[dep].append(file)
                    in_degree[file] += 1

        # Kahn's algorithm
        queue = [f for f in files if in_degree[f] == 0]
        result = []

        while queue:
            # 按字母顺序处理，保证确定性
            queue.sort()
            node = queue.pop(0)
            result.append(node)

            for neighbor in graph[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        # 如果有循环依赖，添加剩余文件
        if len(result) < len(files):
            remaining = [f for f in files if f not in result]
            result.extend(sorted(remaining))

        return result

    def _has_relative_imports(self, file_path: str) -> bool:
        """检查文件是否有相对导入"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    # 相对导入: from . import xxx 或 from .xxx import yyy
                    if node.level > 0:
                        return True
                    # 检查是否为同目录下的模块
                    if node.module:
                        # 单词模块名（如 .state, .nodes）可能是相对导入
                        first_part = node.module.split('.')[0]
                        if first_part and len(first_part) <= 20 and first_part.islower():
                            # 检查同目录下是否存在对应文件
                            parent_dir = os.path.dirname(file_path)
                            potential_file = os.path.join(parent_dir, f"{first_part}.py")
                            potential_pkg = os.path.join(parent_dir, first_part, "__init__.py")
                            if os.path.exists(potential_file) or os.path.exists(potential_pkg):
                                return True
            return False
        except Exception:
            return False

    def _find_project_root(self, file_path: str) -> str:
        """
        找到项目根目录

        向上遍历，直到找到没有 __init__.py 的目录
        """
        current = os.path.dirname(os.path.abspath(file_path))

        while current != os.path.dirname(current):  # 不是根目录
            init_file = os.path.join(current, "__init__.py")
            if not os.path.exists(init_file):
                # 当前目录没有 __init__.py，说明到达项目根目录
                # 但我们需要包含包目录，所以返回当前目录
                return current

            # 继续向上
            parent = os.path.dirname(current)
            parent_init = os.path.join(parent, "__init__.py")
            if not os.path.exists(parent_init):
                return parent
            current = parent

        return os.path.dirname(os.path.abspath(file_path))
