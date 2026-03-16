"""
Import 追踪器

分析代码中使用的外部符号并生成 import 语句
"""

import ast
from typing import Dict, List, Optional, Set


# LangGraph/LangChain Import 处理规则
IMPORT_RULES = {
    # 需要删除的 import（LangGraph 框架相关，openJiuwen 不需要）
    "delete_patterns": [
        "langgraph",
        "langchain_core.tools",
        "langchain.tools",
        "langchain_core.runnables",  # RunnableConfig 等
        "langchain_core.messages",   # 消息类型迁移到 openjiuwen.core.foundation.llm.schema.message
        "langchain_openai",          # ChatOpenAI 已迁移到 openjiuwen Model
        "react_agent",  # 项目本地模块
    ],
    # 需要保留的 import（通用工具，与 openJiuwen 兼容）
    "keep_patterns": [
        "langchain.prompts",       # ChatPromptTemplate 等 prompt 工具
        # langchain_core.messages 已迁移到 openjiuwen.core.foundation.llm.schema.message
        # langchain_openai 已迁移到 openjiuwen Model，不再保留
        "langchain_core.prompts",  # 另一个 prompt 模块
        "pydantic",                # 数据模型
    ],
    # 已知的第三方库前缀（不删除）
    "known_third_party": [
        "typing", "dataclasses", "functools", "asyncio", "json", "os", "sys",
        "datetime", "time", "logging", "re", "collections", "itertools",
        "pathlib", "uuid", "hashlib", "base64", "urllib", "http",
        "pandas", "numpy", "sqlalchemy", "requests", "aiohttp",
        "pydantic", "langchain", "openai", "anthropic", "tiktoken",
        "colorama", "rich", "tqdm", "dotenv", "yaml", "toml",
        "flask", "fastapi", "django", "starlette",
        "pytest", "unittest", "mock",
        "openjiuwen",  # openJiuwen 框架 - 迁移目标框架
    ],
}


def is_project_local_import(import_stmt: str) -> bool:
    """
    判断是否是项目本地的 import（需要删除）

    项目本地 import 特征：
    1. from xxx import ... 其中 xxx 是短名称（非标准库/第三方库）
    2. import xxx 其中 xxx 是短名称
    3. from xxx_yyy import ... 其中 xxx_yyy 不是已知第三方库
    """
    import_stmt = import_stmt.strip()

    # 跳过已知的第三方库
    for prefix in IMPORT_RULES["known_third_party"]:
        if f"from {prefix}" in import_stmt or f"import {prefix}" in import_stmt:
            return False
        # 检查子模块，如 from langchain_core.messages import ...
        if f"from {prefix}_" in import_stmt or f"import {prefix}_" in import_stmt:
            return False

    # 检查 from xxx import 模式
    if import_stmt.startswith("from "):
        # from xxx import yyy
        parts = import_stmt.split()
        if len(parts) >= 2:
            module = parts[1]
            # 跳过相对导入
            if module.startswith("."):
                return True  # 相对导入肯定是项目本地的

            first_part = module.split(".")[0]

            # 检查是否是已知的第三方库（包括带下划线的）
            if first_part in IMPORT_RULES["known_third_party"]:
                return False

            # 检查 xxx_yyy 格式是否是已知第三方库的变体
            for known in IMPORT_RULES["known_third_party"]:
                if first_part.startswith(known + "_") or first_part == known:
                    return False

            # 短模块名（如 agent, graph, src, app, react_agent 等）很可能是项目本地的
            if len(first_part) <= 20 and first_part.islower():
                return True

    return False


def should_delete_import(import_stmt: str) -> bool:
    """判断 import 语句是否应该被删除"""
    # 1. 检查是否是项目本地的 import
    if is_project_local_import(import_stmt):
        return True

    # 2. 检查是否匹配删除模式
    for pattern in IMPORT_RULES["delete_patterns"]:
        if pattern in import_stmt:
            # 检查是否在保留列表中
            for keep_pattern in IMPORT_RULES["keep_patterns"]:
                if keep_pattern in import_stmt:
                    return False
            return True
    return False


def filter_imports(imports: List[str]) -> List[str]:
    """过滤 import 列表，删除不需要的 import（LangGraph 框架相关和项目本地导入）"""
    return [imp for imp in imports if not should_delete_import(imp)]


class ImportTracker:
    """
    追踪代码中使用的外部符号

    功能：
    1. 分析代码中使用的所有名称
    2. 排除已定义的名称
    3. 根据已知映射生成 import 语句
    """

    # Python 内置函数和常量
    BUILTINS = {
        # 内置函数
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
        # 内置常量
        "True", "False", "None", "Ellipsis", "NotImplemented",
        # 内置异常
        "Exception", "BaseException", "ValueError", "TypeError", "KeyError",
        "IndexError", "AttributeError", "ImportError", "RuntimeError",
        "StopIteration", "AssertionError", "OSError", "FileNotFoundError",
    }

    # 已知的第三方库 import 映射
    KNOWN_IMPORTS = {
        # pandas
        "pd": "import pandas as pd",
        "DataFrame": "from pandas import DataFrame",
        "Series": "from pandas import Series",

        # numpy
        "np": "import numpy as np",
        "ndarray": "from numpy import ndarray",

        # sqlalchemy
        "create_engine": "from sqlalchemy import create_engine",
        "text": "from sqlalchemy import text",
        "Column": "from sqlalchemy import Column",
        "Integer": "from sqlalchemy import Integer",
        "String": "from sqlalchemy import String",
        "SQLAlchemy": "from flask_sqlalchemy import SQLAlchemy",

        # logging
        "logging": "import logging",
        "logger": "import logging",  # 通常 logger = logging.getLogger()

        # json
        "json": "import json",

        # os/sys
        "os": "import os",
        "sys": "import sys",

        # typing
        "Dict": "from typing import Dict",
        "List": "from typing import List",
        "Optional": "from typing import Optional",
        "Any": "from typing import Any",
        "Tuple": "from typing import Tuple",
        "Set": "from typing import Set",
        "Union": "from typing import Union",
        "Callable": "from typing import Callable",

        # dataclasses
        "dataclass": "from dataclasses import dataclass",
        "field": "from dataclasses import field",

        # datetime
        "datetime": "from datetime import datetime",
        "timedelta": "from datetime import timedelta",
        "date": "from datetime import date",

        # langchain
        "ChatPromptTemplate": "from langchain.prompts import ChatPromptTemplate",
        "PromptTemplate": "from langchain.prompts import PromptTemplate",
        # LangChain 消息类型映射到 openJiuwen 等效类型
        # 注意：代码中的 AIMessage/HumanMessage 会被 _postprocess_llm_patterns 替换为 AssistantMessage/UserMessage
        "HumanMessage": "from openjiuwen.core.foundation.llm.schema.message import UserMessage",
        "AIMessage": "from openjiuwen.core.foundation.llm.schema.message import AssistantMessage",
        "AssistantMessage": "from openjiuwen.core.foundation.llm.schema.message import AssistantMessage",
        "UserMessage": "from openjiuwen.core.foundation.llm.schema.message import UserMessage",
        "SystemMessage": "from openjiuwen.core.foundation.llm.schema.message import SystemMessage",
        "ChatOpenAI": "from langchain_openai import ChatOpenAI",

        # pydantic
        "BaseModel": "from pydantic import BaseModel",
        "Field": "from pydantic import Field",

        # Flask
        "Blueprint": "from flask import Blueprint",
        "Flask": "from flask import Flask",
        "request": "from flask import request",
        "jsonify": "from flask import jsonify",

        # faker
        "Faker": "from faker import Faker",

        # sqlite
        "sqlite3": "import sqlite3",

        # requests
        "requests": "import requests",

        # time
        "time": "import time",
        "sleep": "from time import sleep",

        # functools
        "partial": "from functools import partial",
        "wraps": "from functools import wraps",

        # asyncio
        "asyncio": "import asyncio",

        # LangGraph human-in-the-loop (需要迁移到 openJiuwen UserInteraction)
        # 添加这些以防止导入错误，但实际需要手动迁移
        "ActionRequest": "# TODO: ActionRequest 需要迁移到 openJiuwen UserInteraction",
        "HumanInterruptConfig": "# TODO: HumanInterruptConfig 需要迁移到 openJiuwen UserInteraction",
        "HumanInterrupt": "# TODO: HumanInterrupt 需要迁移到 openJiuwen UserInteraction",
        "HumanResponse": "# TODO: HumanResponse 需要迁移到 openJiuwen UserInteraction",
        "interrupt": "# TODO: interrupt 需要迁移到 await runtime.interact()",

        # LangGraph 其他常用类型 - 映射到 openJiuwen
        "ToolMessage": "from openjiuwen.core.foundation.llm.schema.message import ToolMessage",
        "FunctionMessage": "from openjiuwen.core.foundation.llm.schema.message import FunctionMessage",
        "BaseMessage": "from openjiuwen.core.foundation.llm.schema.message import BaseMessage",
        "MessagesState": "# TODO: MessagesState 是 LangGraph 类型，需要使用 openJiuwen inputs",
        "Command": "# TODO: Command 是 LangGraph 类型，需要迁移",
        "Send": "# TODO: Send 是 LangGraph 类型，需要迁移",

        # operator
        "operator": "import operator",
        "add": "from operator import add",

        # rich
        "print": "",  # 保留 print，不需要导入
        "Console": "from rich.console import Console",
        "Markdown": "from rich.markdown import Markdown",

        # annotated
        "Annotated": "from typing import Annotated",
        "Literal": "from typing import Literal",

        # LangChain 文档加载器和处理器
        "TextLoader": "from langchain_community.document_loaders import TextLoader",
        "RecursiveCharacterTextSplitter": "from langchain.text_splitter import RecursiveCharacterTextSplitter",
        "CharacterTextSplitter": "from langchain.text_splitter import CharacterTextSplitter",

        # LangChain 向量存储
        "Chroma": "from langchain_community.vectorstores import Chroma",
        "FAISS": "from langchain_community.vectorstores import FAISS",

        # LangChain 嵌入
        "GoogleGenerativeAIEmbeddings": "from langchain_google_genai import GoogleGenerativeAIEmbeddings",
        "OpenAIEmbeddings": "from langchain_openai import OpenAIEmbeddings",

        # LangChain Runnables
        "RunnablePassthrough": "from langchain_core.runnables import RunnablePassthrough",
        "RunnableLambda": "from langchain_core.runnables import RunnableLambda",
        "RunnableConfig": "from langchain_core.runnables import RunnableConfig",

        # LangChain 输出解析器
        "StrOutputParser": "from langchain_core.output_parsers import StrOutputParser",
        "JsonOutputParser": "from langchain_core.output_parsers import JsonOutputParser",

        # FastAPI
        "FastAPI": "from fastapi import FastAPI",
        "Request": "from fastapi import Request",
        "Response": "from fastapi import Response",

        # Flask 扩展
        "SQLAlchemy": "from flask_sqlalchemy import SQLAlchemy",

        # 数据库
        "create_engine": "from sqlalchemy import create_engine",
        "text": "from sqlalchemy import text",

        # LangGraph 配置相关（保留，因为可能在依赖文件中定义）
        "Configuration": "# TODO: Configuration 需要从源项目的 configuration.py 导入",
    }

    def __init__(self):
        self._source_imports: Dict[str, str] = {}  # 源文件中的 import 映射

    def set_source_imports(self, imports: List[str]):
        """设置源文件的 import 语句"""
        self._source_imports = {}
        for imp in imports:
            names = self._extract_names_from_import(imp)
            for name in names:
                self._source_imports[name] = imp

    def _extract_names_from_import(self, import_stmt: str) -> List[str]:
        """从 import 语句中提取导入的名称"""
        names = []
        try:
            tree = ast.parse(import_stmt)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        # import x as y -> y
                        names.append(alias.asname or alias.name.split('.')[0])
                elif isinstance(node, ast.ImportFrom):
                    for alias in node.names:
                        names.append(alias.asname or alias.name)
        except SyntaxError:
            pass
        return names

    def analyze_code(
        self,
        code: str,
        existing_imports: Optional[List[str]] = None
    ) -> List[str]:
        """
        分析代码，返回需要的 import 语句

        Args:
            code: 要分析的代码
            existing_imports: 源文件中已有的 import 语句

        Returns:
            需要添加的 import 语句列表
        """
        if existing_imports:
            self.set_source_imports(existing_imports)

        import textwrap
        try:
            tree = ast.parse(code)
        except SyntaxError:
            # 组件 body 代码可能带缩进，尝试 dedent 后再解析
            try:
                tree = ast.parse(textwrap.dedent(code))
            except SyntaxError:
                return []

        # 收集使用的名称
        used_names = self._collect_used_names(tree)

        # 收集已定义的名称
        defined_names = self._collect_defined_names(tree)

        # 外部名称 = 使用 - 定义 - 内置
        external_names = used_names - defined_names - self.BUILTINS

        # 生成 import 语句
        imports = set()
        for name in external_names:
            # 优先从源文件 import 中查找
            if name in self._source_imports:
                source_imp = self._source_imports[name]
                # 如果源文件的 import 会被 filter_imports 删除（如 langchain），
                # 则使用 KNOWN_IMPORTS 中的替代版本（如 openjiuwen）
                if should_delete_import(source_imp) and name in self.KNOWN_IMPORTS:
                    imports.add(self.KNOWN_IMPORTS[name])
                else:
                    imports.add(source_imp)
            # 然后从已知映射中查找
            elif name in self.KNOWN_IMPORTS:
                imports.add(self.KNOWN_IMPORTS[name])

        return sorted(list(imports))

    def _collect_used_names(self, tree: ast.AST) -> Set[str]:
        """收集代码中使用的所有名称"""
        names = set()

        for node in ast.walk(tree):
            # 变量/函数名使用
            if isinstance(node, ast.Name):
                # 排除赋值目标中的名称
                if isinstance(node.ctx, ast.Load):
                    names.add(node.id)

            # 属性访问的顶层名称: pd.DataFrame -> pd
            elif isinstance(node, ast.Attribute):
                base = self._get_base_name(node)
                if base:
                    names.add(base)

            # 函数调用
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    names.add(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    base = self._get_base_name(node.func)
                    if base:
                        names.add(base)

        return names

    def _get_base_name(self, node: ast.AST) -> Optional[str]:
        """获取属性访问链的基础名称"""
        while isinstance(node, ast.Attribute):
            node = node.value
        if isinstance(node, ast.Name):
            return node.id
        return None

    def _collect_defined_names(self, tree: ast.AST) -> Set[str]:
        """收集代码中定义的所有名称"""
        names = set()

        for node in ast.walk(tree):
            # 赋值目标
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        names.add(target.id)
                    elif isinstance(target, ast.Tuple):
                        for elt in target.elts:
                            if isinstance(elt, ast.Name):
                                names.add(elt.id)

            # 函数定义
            elif isinstance(node, ast.FunctionDef):
                names.add(node.name)
                # 函数参数也是定义
                for arg in node.args.args:
                    names.add(arg.arg)

            # 类定义
            elif isinstance(node, ast.ClassDef):
                names.add(node.name)

            # for 循环变量
            elif isinstance(node, ast.For):
                if isinstance(node.target, ast.Name):
                    names.add(node.target.id)
                elif isinstance(node.target, ast.Tuple):
                    for elt in node.target.elts:
                        if isinstance(elt, ast.Name):
                            names.add(elt.id)

            # with 语句变量
            elif isinstance(node, ast.With):
                for item in node.items:
                    if item.optional_vars and isinstance(item.optional_vars, ast.Name):
                        names.add(item.optional_vars.id)

            # except 语句变量
            elif isinstance(node, ast.ExceptHandler):
                if node.name:
                    names.add(node.name)

            # 列表推导等变量
            elif isinstance(node, ast.comprehension):
                if isinstance(node.target, ast.Name):
                    names.add(node.target.id)

        return names

    def get_imports_for_component(
        self,
        component_body: str,
        source_imports: List[str]
    ) -> str:
        """
        为组件生成完整的 import 部分

        Args:
            component_body: 组件函数体代码
            source_imports: 源文件的 import 语句

        Returns:
            格式化的 import 代码块
        """
        required_imports = self.analyze_code(component_body, source_imports)

        if not required_imports:
            return ""

        # 按类型分组
        stdlib_imports = []
        third_party_imports = []
        local_imports = []

        for imp in required_imports:
            if imp.startswith("from .") or imp.startswith("from .."):
                local_imports.append(imp)
            elif any(imp.startswith(f"import {m}") or imp.startswith(f"from {m}")
                    for m in ["os", "sys", "json", "logging", "time", "datetime",
                              "typing", "dataclasses", "functools", "asyncio"]):
                stdlib_imports.append(imp)
            else:
                third_party_imports.append(imp)

        # 组合 import 块
        blocks = []
        if stdlib_imports:
            blocks.append("\n".join(sorted(stdlib_imports)))
        if third_party_imports:
            blocks.append("\n".join(sorted(third_party_imports)))
        if local_imports:
            blocks.append("\n".join(sorted(local_imports)))

        return "\n\n".join(blocks)
