"""
依赖分析器

追踪项目内部依赖，构建完整依赖图
"""

import ast
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from openjiuwen.core.workflow import WorkflowComponent
from openjiuwen.core.workflow import ComponentExecutable, Input, Output
from openjiuwen.core.workflow.components import Session
from openjiuwen.core.context_engine import ModelContext


@dataclass
class ImportInfo:
    """导入信息"""
    module: str  # 模块名
    names: List[str]  # 导入的名称列表
    is_from_import: bool  # 是否是 from ... import ...
    alias: Optional[str] = None  # 别名
    line: int = 0  # 行号


@dataclass
class DependencyNode:
    """依赖节点"""
    file_path: str  # 文件路径
    imports: List[ImportInfo] = field(default_factory=list)  # 导入列表
    classes: List[str] = field(default_factory=list)  # 定义的类
    functions: List[str] = field(default_factory=list)  # 定义的函数
    global_vars: List[str] = field(default_factory=list)  # 全局变量


@dataclass
class DependencyGraph:
    """依赖图"""
    nodes: Dict[str, DependencyNode] = field(default_factory=dict)
    edges: List[Tuple[str, str]] = field(default_factory=list)  # (from, to)
    external_deps: Set[str] = field(default_factory=set)  # 外部依赖
    missing_deps: Set[str] = field(default_factory=set)  # 找不到的依赖

    def add_node(self, file_path: str, node: DependencyNode):
        self.nodes[file_path] = node

    def add_edge(self, from_file: str, to_file: str):
        if (from_file, to_file) not in self.edges:
            self.edges.append((from_file, to_file))

    def add_external(self, module: str):
        self.external_deps.add(module)

    def add_missing(self, module: str):
        self.missing_deps.add(module)

    def get_all_internal_files(self) -> List[str]:
        """获取所有内部依赖文件"""
        return list(self.nodes.keys())

    def get_dependency_order(self) -> List[str]:
        """获取拓扑排序后的依赖顺序"""
        # 构建邻接表
        in_degree = {f: 0 for f in self.nodes}
        adj = {f: [] for f in self.nodes}

        for from_file, to_file in self.edges:
            if to_file in adj:
                adj[from_file].append(to_file)
                in_degree[to_file] += 1

        # Kahn 算法
        queue = [f for f, d in in_degree.items() if d == 0]
        result = []

        while queue:
            node = queue.pop(0)
            result.append(node)
            for neighbor in adj.get(node, []):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        return result


class DependencyAnalyzer:
    """依赖分析器"""

    # 已知的第三方库前缀
    KNOWN_EXTERNAL = {
        'langchain', 'langgraph', 'openai', 'anthropic', 'pydantic',
        'fastapi', 'flask', 'django', 'sqlalchemy', 'redis', 'celery',
        'numpy', 'pandas', 'scipy', 'sklearn', 'torch', 'tensorflow',
        'requests', 'httpx', 'aiohttp', 'asyncio', 'typing', 'dataclasses',
        'json', 'os', 'sys', 'pathlib', 're', 'datetime', 'collections',
        'functools', 'itertools', 'logging', 'unittest', 'pytest',
        'colorama', 'rich', 'click', 'typer', 'dotenv', 'yaml', 'toml',
        'openjiuwen', 'transformers', 'huggingface', 'tiktoken',
        'chromadb', 'pinecone', 'weaviate', 'milvus', 'qdrant',
        'boto3', 'google', 'azure', 'firebase',
    }

    def __init__(self, project_root: str):
        self.project_root = Path(project_root).resolve()

    def analyze(self, entry_files: List[str]) -> DependencyGraph:
        """
        从入口文件出发，构建完整依赖图

        Args:
            entry_files: 入口文件列表

        Returns:
            依赖图
        """
        graph = DependencyGraph()
        queue = [str(Path(f).resolve()) for f in entry_files]
        visited = set()

        while queue:
            file_path = queue.pop(0)
            if file_path in visited:
                continue
            visited.add(file_path)

            if not os.path.exists(file_path):
                continue

            # 解析文件
            node = self._parse_file(file_path)
            graph.add_node(file_path, node)

            # 分析每个 import
            for imp in node.imports:
                resolved = self._resolve_import(imp, file_path)

                if resolved is None:
                    # 外部依赖
                    graph.add_external(imp.module)
                elif resolved == "MISSING":
                    # 找不到的内部依赖
                    graph.add_missing(imp.module)
                else:
                    # 内部依赖
                    graph.add_edge(file_path, resolved)
                    if resolved not in visited:
                        queue.append(resolved)

        return graph

    def _parse_file(self, file_path: str) -> DependencyNode:
        """解析单个文件"""
        node = DependencyNode(file_path=file_path)

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            tree = ast.parse(content)

            for item in ast.walk(tree):
                # 收集 import
                if isinstance(item, ast.Import):
                    for alias in item.names:
                        node.imports.append(ImportInfo(
                            module=alias.name,
                            names=[alias.name],
                            is_from_import=False,
                            alias=alias.asname,
                            line=item.lineno
                        ))

                elif isinstance(item, ast.ImportFrom):
                    if item.module:
                        names = [a.name for a in item.names]
                        # 处理相对导入
                        module = ('.' * item.level) + (item.module or '')
                        node.imports.append(ImportInfo(
                            module=module,
                            names=names,
                            is_from_import=True,
                            line=item.lineno
                        ))

                # 收集类定义
                elif isinstance(item, ast.ClassDef):
                    node.classes.append(item.name)

                # 收集函数定义
                elif isinstance(item, ast.FunctionDef) or isinstance(item, ast.AsyncFunctionDef):
                    # 只收集顶层函数
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        node.functions.append(item.name)

                # 收集全局变量
                elif isinstance(item, ast.Assign):
                    for target in item.targets:
                        if isinstance(target, ast.Name):
                            node.global_vars.append(target.id)

        except Exception as e:
            print(f"[DependencyAnalyzer] 解析文件失败 {file_path}: {e}")

        return node

    def _resolve_import(self, imp: ImportInfo, from_file: str) -> Optional[str]:
        """
        解析 import 路径

        Returns:
            - 文件路径: 内部依赖
            - None: 外部依赖
            - "MISSING": 找不到的内部依赖
        """
        module = imp.module

        # 相对导入
        if module.startswith('.'):
            return self._resolve_relative_import(module, from_file)

        # 检查是否为已知外部库
        first_part = module.split('.')[0]
        if first_part in self.KNOWN_EXTERNAL:
            return None

        # 检查是否为标准库
        if self._is_stdlib(first_part):
            return None

        # 尝试解析为项目内部模块
        resolved = self._resolve_absolute_import(module)
        if resolved:
            return resolved

        # 可能是外部依赖（未在列表中）
        # 检查是否看起来像项目内部模块
        if self._looks_like_internal(module):
            return "MISSING"

        return None

    def _resolve_relative_import(self, module: str, from_file: str) -> Optional[str]:
        """解析相对导入"""
        # 计算基础目录
        from_dir = Path(from_file).parent
        level = len(module) - len(module.lstrip('.'))

        # 向上 level-1 级（from . 是当前目录）
        base_dir = from_dir
        for _ in range(level - 1):
            base_dir = base_dir.parent

        # 解析模块路径
        remaining = module.lstrip('.')
        if remaining:
            module_path = remaining.replace('.', '/')
        else:
            module_path = ""

        # 尝试不同的文件形式
        candidates = []
        if module_path:
            candidates = [
                base_dir / f"{module_path}.py",
                base_dir / module_path / "__init__.py",
            ]
        else:
            candidates = [
                base_dir / "__init__.py",
            ]

        for candidate in candidates:
            if candidate.exists():
                return str(candidate.resolve())

        return "MISSING"

    def _resolve_absolute_import(self, module: str) -> Optional[str]:
        """解析绝对导入（项目内部）"""
        module_path = module.replace('.', '/')

        # 从项目根目录开始查找
        candidates = [
            self.project_root / f"{module_path}.py",
            self.project_root / module_path / "__init__.py",
        ]

        # 也检查 src 目录
        src_dir = self.project_root / "src"
        if src_dir.exists():
            candidates.extend([
                src_dir / f"{module_path}.py",
                src_dir / module_path / "__init__.py",
            ])

        for candidate in candidates:
            if candidate.exists():
                return str(candidate.resolve())

        return None

    def _is_stdlib(self, module: str) -> bool:
        """检查是否为标准库"""
        stdlib_modules = {
            'abc', 'aifc', 'argparse', 'array', 'ast', 'asyncio',
            'atexit', 'base64', 'bdb', 'binascii', 'binhex', 'bisect',
            'builtins', 'bz2', 'calendar', 'cgi', 'cgitb', 'chunk',
            'cmath', 'cmd', 'code', 'codecs', 'codeop', 'collections',
            'colorsys', 'compileall', 'concurrent', 'configparser',
            'contextlib', 'contextvars', 'copy', 'copyreg', 'cProfile',
            'crypt', 'csv', 'ctypes', 'curses', 'dataclasses', 'datetime',
            'dbm', 'decimal', 'difflib', 'dis', 'distutils', 'doctest',
            'email', 'encodings', 'enum', 'errno', 'faulthandler',
            'fcntl', 'filecmp', 'fileinput', 'fnmatch', 'fractions',
            'ftplib', 'functools', 'gc', 'getopt', 'getpass', 'gettext',
            'glob', 'graphlib', 'grp', 'gzip', 'hashlib', 'heapq',
            'hmac', 'html', 'http', 'idlelib', 'imaplib', 'imghdr',
            'imp', 'importlib', 'inspect', 'io', 'ipaddress', 'itertools',
            'json', 'keyword', 'lib2to3', 'linecache', 'locale', 'logging',
            'lzma', 'mailbox', 'mailcap', 'marshal', 'math', 'mimetypes',
            'mmap', 'modulefinder', 'multiprocessing', 'netrc', 'nis',
            'nntplib', 'numbers', 'operator', 'optparse', 'os', 'ossaudiodev',
            'pathlib', 'pdb', 'pickle', 'pickletools', 'pipes', 'pkgutil',
            'platform', 'plistlib', 'poplib', 'posix', 'posixpath', 'pprint',
            'profile', 'pstats', 'pty', 'pwd', 'py_compile', 'pyclbr',
            'pydoc', 'queue', 'quopri', 'random', 're', 'readline',
            'reprlib', 'resource', 'rlcompleter', 'runpy', 'sched',
            'secrets', 'select', 'selectors', 'shelve', 'shlex', 'shutil',
            'signal', 'site', 'smtpd', 'smtplib', 'sndhdr', 'socket',
            'socketserver', 'spwd', 'sqlite3', 'ssl', 'stat', 'statistics',
            'string', 'stringprep', 'struct', 'subprocess', 'sunau',
            'symtable', 'sys', 'sysconfig', 'syslog', 'tabnanny', 'tarfile',
            'telnetlib', 'tempfile', 'termios', 'test', 'textwrap', 'threading',
            'time', 'timeit', 'tkinter', 'token', 'tokenize', 'trace',
            'traceback', 'tracemalloc', 'tty', 'turtle', 'turtledemo',
            'types', 'typing', 'unicodedata', 'unittest', 'urllib', 'uu',
            'uuid', 'venv', 'warnings', 'wave', 'weakref', 'webbrowser',
            'winreg', 'winsound', 'wsgiref', 'xdrlib', 'xml', 'xmlrpc',
            'zipapp', 'zipfile', 'zipimport', 'zlib', '_thread',
        }
        return module in stdlib_modules

    def _looks_like_internal(self, module: str) -> bool:
        """判断模块是否看起来像项目内部模块"""
        first_part = module.split('.')[0]

        # 短名称且全小写，可能是内部模块
        if len(first_part) <= 20 and first_part.islower():
            # 排除一些常见的外部库命名模式
            if first_part.startswith(('py', 'lib')):
                return False
            return True

        return False

    def get_framework_free_files(self, graph: DependencyGraph, main_files: List[str]) -> List[Dict]:
        """
        识别框架无关的文件（可直接复制的依赖文件）

        框架无关的标准：
        1. 不是主文件（不包含 add_node/StateGraph 等）
        2. 不导入 langgraph 或 langchain_core
        3. 是项目内部文件

        Args:
            graph: 依赖图
            main_files: 主文件列表（包含 LangGraph 核心逻辑的文件）

        Returns:
            框架无关文件列表
        """
        # LangGraph/LangChain 框架相关模块
        FRAMEWORK_MODULES = {
            'langgraph', 'langchain', 'langchain_core', 'langchain_community',
            'langchain_openai', 'langchain_anthropic', 'langchain_google',
        }

        framework_free_files = []
        main_file_set = set(str(Path(f).resolve()) for f in main_files)

        for file_path, node in graph.nodes.items():
            # 跳过主文件
            if file_path in main_file_set:
                continue

            # 检查是否导入框架模块
            has_framework_import = False
            for imp in node.imports:
                module_root = imp.module.lstrip('.').split('.')[0]
                if module_root in FRAMEWORK_MODULES:
                    has_framework_import = True
                    break

            if not has_framework_import:
                # 确定文件类型
                file_type = self._classify_file(node)

                # 计算相对路径
                try:
                    rel_path = str(Path(file_path).relative_to(self.project_root))
                except ValueError:
                    rel_path = os.path.basename(file_path)

                framework_free_files.append({
                    'source_path': file_path,
                    'relative_path': rel_path,
                    'file_type': file_type,
                    'exports': node.classes + node.functions,
                    'is_framework_free': True,
                })

        return framework_free_files

    def _classify_file(self, node: DependencyNode) -> str:
        """根据文件内容分类文件类型"""
        file_name = os.path.basename(node.file_path).lower()

        # 根据文件名判断
        if 'config' in file_name:
            return 'config'
        if 'model' in file_name or 'schema' in file_name or 'state' in file_name:
            return 'model'
        if 'tool' in file_name:
            return 'tool'
        if 'util' in file_name or 'helper' in file_name:
            return 'util'

        # 根据内容判断
        if node.classes and not node.functions:
            # 主要是类定义，可能是数据模型
            return 'model'
        if node.functions and not node.classes:
            # 主要是函数定义，可能是工具
            return 'util'

        return 'other'


class DependencyAnalyzerComp(WorkflowComponent, ComponentExecutable):
    """依赖分析组件"""

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
        source_files = inputs.get("source_files", [])
        project_root = inputs.get("project_root", "")

        if not source_files or not project_root:
            return {"dependency_graph": DependencyGraph()}

        print(f"[DependencyAnalyzer] 分析项目依赖: {project_root}")
        print(f"[DependencyAnalyzer] 入口文件: {len(source_files)} 个")

        analyzer = DependencyAnalyzer(project_root)
        graph = analyzer.analyze(source_files)

        print(f"[DependencyAnalyzer] 发现内部依赖: {len(graph.nodes)} 个文件")
        print(f"[DependencyAnalyzer] 外部依赖: {len(graph.external_deps)} 个")
        print(f"[DependencyAnalyzer] 缺失依赖: {len(graph.missing_deps)} 个")

        if graph.missing_deps:
            print(f"[DependencyAnalyzer] 缺失的依赖: {graph.missing_deps}")

        return {"dependency_graph": graph}
