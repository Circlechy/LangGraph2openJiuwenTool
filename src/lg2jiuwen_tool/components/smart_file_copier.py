"""
智能文件复制器

根据依赖图智能复制项目内部依赖文件
"""

import ast
import os
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from openjiuwen.core.workflow import WorkflowComponent
from openjiuwen.core.workflow import ComponentExecutable, Input, Output
from openjiuwen.core.workflow.components import Session
from openjiuwen.core.context_engine import ModelContext

from .dependency_analyzer import DependencyGraph, DependencyNode


class FileType(Enum):
    """文件类型"""
    DATA_MODEL = "data_model"      # 数据模型类
    CONFIG = "config"              # 配置类
    AGENT_DEF = "agent_def"        # Agent 定义
    TOOL_DEF = "tool_def"          # 工具定义
    UTILITY = "utility"            # 工具函数
    UNKNOWN = "unknown"            # 未知


@dataclass
class ExtractedClass:
    """提取的类"""
    name: str
    code: str
    bases: List[str]
    decorators: List[str]
    file_type: FileType


@dataclass
class ExtractedFunction:
    """提取的函数"""
    name: str
    code: str
    decorators: List[str]
    is_async: bool


@dataclass
class CopiedDependency:
    """复制的依赖"""
    original_path: str
    target_file: str  # models.py, config.py, utils.py, etc.
    classes: List[ExtractedClass] = field(default_factory=list)
    functions: List[ExtractedFunction] = field(default_factory=list)
    imports: List[str] = field(default_factory=list)


class SmartFileCopier:
    """智能文件复制器"""

    # 数据模型基类
    DATA_MODEL_BASES = {
        'BaseModel', 'TypedDict', 'NamedTuple', 'Enum',
        'BaseSettings', 'BaseConfig',
    }

    # 数据模型装饰器
    DATA_MODEL_DECORATORS = {
        'dataclass', 'dataclasses.dataclass',
    }

    # Agent 相关模式
    AGENT_PATTERNS = [
        r'\.invoke\s*\(',
        r'\.run\s*\(',
        r'ChatOpenAI|ChatAnthropic|ChatModel',
        r'LLMChain|PromptTemplate',
        r'Agent|AgentExecutor',
    ]

    # 工具相关模式
    TOOL_PATTERNS = [
        r'@tool\s*\(',
        r'@tool\s*$',
        r'StructuredTool',
        r'BaseTool',
    ]

    # 配置相关模式
    CONFIG_PATTERNS = [
        r'API_KEY|SECRET|TOKEN|PASSWORD',
        r'DATABASE_URL|REDIS_URL',
        r'\.env|dotenv',
        r'Config|Settings|Configuration',
    ]

    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)
        self.copied_deps: List[CopiedDependency] = []

    def process_dependencies(
        self,
        graph: DependencyGraph,
        entry_files: Set[str]
    ) -> Dict[str, str]:
        """
        处理依赖图，复制所有内部依赖

        Args:
            graph: 依赖图
            entry_files: 入口文件集合（不需要复制）

        Returns:
            生成的文件内容映射 {文件名: 内容}
        """
        generated_files: Dict[str, str] = {}

        # 按依赖顺序处理
        dep_order = graph.get_dependency_order()

        models_content = []
        config_content = []
        utils_content = []
        tools_content = []
        agents_content = []

        all_imports = set()

        for file_path in dep_order:
            # 跳过入口文件
            if file_path in entry_files:
                continue

            node = graph.nodes.get(file_path)
            if not node:
                continue

            # 分析文件类型并提取内容
            copied = self._process_file(file_path, node)
            if copied:
                self.copied_deps.append(copied)

                # 收集 imports
                all_imports.update(copied.imports)

                # 按类型分配到不同文件
                for cls in copied.classes:
                    code_with_comment = f"# From: {Path(file_path).name}\n{cls.code}"

                    if cls.file_type == FileType.DATA_MODEL:
                        models_content.append(code_with_comment)
                    elif cls.file_type == FileType.CONFIG:
                        config_content.append(code_with_comment)
                    elif cls.file_type == FileType.AGENT_DEF:
                        agents_content.append(code_with_comment)
                    elif cls.file_type == FileType.TOOL_DEF:
                        tools_content.append(code_with_comment)
                    else:
                        utils_content.append(code_with_comment)

                for func in copied.functions:
                    code_with_comment = f"# From: {Path(file_path).name}\n{func.code}"

                    # 检查是否是工具函数
                    if any(d.startswith('tool') for d in func.decorators):
                        tools_content.append(code_with_comment)
                    else:
                        utils_content.append(code_with_comment)

        # 生成文件
        if models_content:
            generated_files["models.py"] = self._generate_file(
                "数据模型",
                self._filter_imports(all_imports, "models"),
                models_content
            )

        if config_content:
            generated_files["project_config.py"] = self._generate_file(
                "项目配置（从原项目复制）",
                self._filter_imports(all_imports, "config"),
                config_content
            )

        if utils_content:
            generated_files["utils.py"] = self._generate_file(
                "工具函数",
                self._filter_imports(all_imports, "utils"),
                utils_content
            )

        if tools_content:
            # 合并到现有的 tools.py
            generated_files["_extra_tools.py"] = self._generate_file(
                "额外工具（从原项目复制）",
                self._filter_imports(all_imports, "tools"),
                tools_content
            )

        if agents_content:
            generated_files["agents.py"] = self._generate_file(
                "Agent 定义（从原项目复制）",
                self._filter_imports(all_imports, "agents"),
                agents_content
            )

        return generated_files

    def _process_file(self, file_path: str, node: DependencyNode) -> Optional[CopiedDependency]:
        """处理单个文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            tree = ast.parse(content)
            lines = content.split('\n')

            copied = CopiedDependency(original_path=file_path, target_file="")

            # 提取 imports
            for item in ast.iter_child_nodes(tree):
                if isinstance(item, ast.Import):
                    for alias in item.names:
                        copied.imports.append(f"import {alias.name}")
                elif isinstance(item, ast.ImportFrom):
                    if item.module and not item.module.startswith('.'):
                        names = ', '.join(a.name for a in item.names)
                        copied.imports.append(f"from {item.module} import {names}")

            # 提取类
            for item in ast.iter_child_nodes(tree):
                if isinstance(item, ast.ClassDef):
                    cls = self._extract_class(item, lines)
                    if cls:
                        copied.classes.append(cls)

                # 提取函数
                elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    func = self._extract_function(item, lines)
                    if func:
                        copied.functions.append(func)

            if copied.classes or copied.functions:
                return copied

        except Exception as e:
            print(f"[SmartFileCopier] 处理文件失败 {file_path}: {e}")

        return None

    def _extract_class(self, node: ast.ClassDef, lines: List[str]) -> Optional[ExtractedClass]:
        """提取类定义"""
        # 获取代码
        start_line = node.lineno - 1
        end_line = node.end_lineno if node.end_lineno else start_line + 1

        # 包含装饰器
        if node.decorator_list:
            start_line = node.decorator_list[0].lineno - 1

        code = '\n'.join(lines[start_line:end_line])

        # 获取基类
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(base.attr)

        # 获取装饰器
        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(dec.attr)
            elif isinstance(dec, ast.Call):
                if isinstance(dec.func, ast.Name):
                    decorators.append(dec.func.id)
                elif isinstance(dec.func, ast.Attribute):
                    decorators.append(dec.func.attr)

        # 判断类型
        file_type = self._classify_class(node.name, bases, decorators, code)

        return ExtractedClass(
            name=node.name,
            code=code,
            bases=bases,
            decorators=decorators,
            file_type=file_type
        )

    def _extract_function(self, node, lines: List[str]) -> Optional[ExtractedFunction]:
        """提取函数定义"""
        start_line = node.lineno - 1
        end_line = node.end_lineno if node.end_lineno else start_line + 1

        # 包含装饰器
        if node.decorator_list:
            start_line = node.decorator_list[0].lineno - 1

        code = '\n'.join(lines[start_line:end_line])

        # 获取装饰器
        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(dec.attr)
            elif isinstance(dec, ast.Call):
                if isinstance(dec.func, ast.Name):
                    decorators.append(dec.func.id)

        return ExtractedFunction(
            name=node.name,
            code=code,
            decorators=decorators,
            is_async=isinstance(node, ast.AsyncFunctionDef)
        )

    def _classify_class(
        self,
        name: str,
        bases: List[str],
        decorators: List[str],
        code: str
    ) -> FileType:
        """分类类的类型"""
        # 检查数据模型
        if any(b in self.DATA_MODEL_BASES for b in bases):
            return FileType.DATA_MODEL

        if any(d in self.DATA_MODEL_DECORATORS for d in decorators):
            return FileType.DATA_MODEL

        # 检查配置类
        if any(re.search(p, code, re.IGNORECASE) for p in self.CONFIG_PATTERNS):
            if 'Config' in name or 'Settings' in name:
                return FileType.CONFIG

        # 检查 Agent
        if any(re.search(p, code) for p in self.AGENT_PATTERNS):
            return FileType.AGENT_DEF

        # 检查工具
        if any(re.search(p, code) for p in self.TOOL_PATTERNS):
            return FileType.TOOL_DEF

        return FileType.UTILITY

    def _filter_imports(self, all_imports: Set[str], target: str) -> List[str]:
        """过滤 imports，只保留需要的"""
        # 基础 imports
        base_imports = [
            "from typing import Any, Dict, List, Optional, Union",
            "from dataclasses import dataclass, field",
        ]

        if target == "models":
            base_imports.extend([
                "from enum import Enum",
                "from pydantic import BaseModel, Field",
            ])
        elif target == "config":
            base_imports.extend([
                "import os",
            ])
        elif target == "tools":
            base_imports.extend([
                "from openjiuwen.core.tool import tool, Param",
            ])

        # 过滤第三方库 imports
        filtered = []
        for imp in all_imports:
            # 跳过相对导入
            if 'from .' in imp:
                continue
            # 跳过 langgraph 相关
            if 'langgraph' in imp.lower() or 'langchain' in imp.lower():
                continue
            filtered.append(imp)

        return base_imports + sorted(set(filtered))

    def _generate_file(
        self,
        description: str,
        imports: List[str],
        contents: List[str]
    ) -> str:
        """生成文件内容"""
        lines = [
            f'"""',
            f'{description}',
            f'',
            f'由 LG2Jiuwen 自动从原项目复制',
            f'"""',
            '',
        ]

        # 添加 imports
        seen_imports = set()
        for imp in imports:
            if imp not in seen_imports:
                lines.append(imp)
                seen_imports.add(imp)

        lines.append('')
        lines.append('')

        # 添加内容
        for content in contents:
            lines.append(content)
            lines.append('')
            lines.append('')

        return '\n'.join(lines)

    def get_import_mapping(self) -> Dict[str, str]:
        """
        获取导入映射

        Returns:
            {原类名: 新导入路径}
        """
        mapping = {}

        for dep in self.copied_deps:
            for cls in dep.classes:
                if cls.file_type == FileType.DATA_MODEL:
                    mapping[cls.name] = "from .models import " + cls.name
                elif cls.file_type == FileType.CONFIG:
                    mapping[cls.name] = "from .project_config import " + cls.name
                elif cls.file_type == FileType.AGENT_DEF:
                    mapping[cls.name] = "from .agents import " + cls.name
                else:
                    mapping[cls.name] = "from .utils import " + cls.name

            for func in dep.functions:
                if any(d.startswith('tool') for d in func.decorators):
                    mapping[func.name] = "from ._extra_tools import " + func.name
                else:
                    mapping[func.name] = "from .utils import " + func.name

        return mapping


class SmartFileCopierComp(WorkflowComponent, ComponentExecutable):
    """智能文件复制组件"""

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
        dependency_graph: DependencyGraph = inputs.get("dependency_graph")
        output_dir = inputs.get("output_dir", "")
        source_files = set(inputs.get("source_files", []))

        if not dependency_graph or not output_dir:
            return {
                "copied_files": {},
                "import_mapping": {},
            }

        print(f"[SmartFileCopier] 开始复制依赖文件到 {output_dir}")

        copier = SmartFileCopier(output_dir)
        copied_files = copier.process_dependencies(dependency_graph, source_files)
        import_mapping = copier.get_import_mapping()

        print(f"[SmartFileCopier] 生成文件: {list(copied_files.keys())}")
        print(f"[SmartFileCopier] 导入映射: {len(import_mapping)} 个类/函数")

        return {
            "copied_files": copied_files,
            "import_mapping": import_mapping,
        }
