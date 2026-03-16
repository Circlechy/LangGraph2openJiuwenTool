"""
代码生成组件

根据 IR 生成 openJiuwen 代码
"""

import glob
import json
import os
import shutil
from datetime import datetime
from typing import Any, Dict, List, Optional, Set


# 资源文件配置
RESOURCE_CONFIG = {
    # 需要复制的文件扩展名
    "extensions": {
        # 数据文件
        ".db", ".sqlite", ".sqlite3",
        ".csv", ".tsv", ".xls", ".xlsx",
        ".json",  # 仅非代码配置 json
        # 配置文件
        ".yaml", ".yml", ".toml", ".ini", ".cfg",
        # 环境文件
        ".env", ".env.example", ".env.local", ".env.production",
        # 模板/提示词
        ".jinja", ".jinja2", ".prompt", ".txt",
        # 文档
        ".md", ".rst",
    },
    # 需要复制的特定文件名（不考虑扩展名）
    "specific_files": {
        "requirements.txt",
        "pyproject.toml",
        "setup.py",
        "setup.cfg",
        "Dockerfile",
        "docker-compose.yml",
        "docker-compose.yaml",
        ".gitignore",
        ".dockerignore",
        "Makefile",
        "LICENSE",
    },
    # 需要复制的目录（整个目录）
    "directories": {
        "prompts",
        "templates",
        "data",
        "csv_files",
        "sql",
        "migrations",
        "static",
        "assets",
    },
    # 排除的目录
    "exclude_dirs": {
        "__pycache__",
        ".git",
        ".venv",
        "venv",
        "node_modules",
        ".idea",
        ".vscode",
        "dist",
        "build",
        "*.egg-info",
    },
    # 排除的文件模式
    "exclude_patterns": {
        "*.pyc",
        "*.pyo",
        "*.pyd",
        "*.so",
        "*.dll",
        "*.exe",
    },
}

from openjiuwen.core.workflow import WorkflowComponent, ComponentExecutable, Input, Output
from openjiuwen.core.workflow.components import Session
from openjiuwen.core.context_engine import ModelContext

from ..ir.models import (
    AgentIR,
    WorkflowIR,
    WorkflowNodeIR,
    WorkflowEdgeIR,
    ToolIR,
    MigrationIR,
    DependencyFileIR,
)
from .import_tracker import ImportTracker, filter_imports, should_delete_import
from .smart_file_copier import SmartFileCopier
from .dependency_analyzer import DependencyGraph


class CodeGeneratorComp(WorkflowComponent, ComponentExecutable):
    """
    代码生成组件

    功能：
    - 根据 IR 生成 openJiuwen 代码
    - 纯模板填充，不需要 AI
    - IR 中已包含转换后的代码
    """

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
        # 从 inputs 获取（通过 transformer 传入）
        agent_ir: AgentIR = inputs.get("agent_ir")
        workflow_ir: WorkflowIR = inputs.get("workflow_ir")
        migration_ir: MigrationIR = inputs.get("migration_ir")
        output_dir: str = inputs.get("output_dir", "./output")
        is_multi_file: bool = inputs.get("is_multi_file", False)
        project_root: str = inputs.get("project_root", "")
        dependency_graph: DependencyGraph = inputs.get("dependency_graph")
        source_files: list = inputs.get("source_files", [])

        if agent_ir is None or workflow_ir is None:
            raise ValueError("无法获取 agent_ir 或 workflow_ir")

        os.makedirs(output_dir, exist_ok=True)
        generated_files = []

        if is_multi_file:
            # 多文件模式：生成与源目录类似的结构
            generated_files = self._gen_multi_file_output(
                agent_ir, workflow_ir, migration_ir, output_dir, project_root,
                dependency_graph, source_files
            )
            generated_code = "# 多文件项目，请查看生成的目录结构"
        else:
            # 单文件模式：生成单个文件
            sections = []

            # 1. 生成导入语句
            sections.append(self._gen_imports(agent_ir, workflow_ir))

            # 2. 生成工具函数
            for tool in agent_ir.tools:
                sections.append(self._gen_tool(tool))

            # 2.5 生成工具映射和 invoke_tool
            if agent_ir.tools:
                sections.append(self._gen_tool_map_and_invoke(agent_ir))

            # 3. 生成组件类
            for node in workflow_ir.nodes:
                sections.append(self._gen_component(node, agent_ir))

            # 4. 生成路由函数
            for edge in workflow_ir.edges:
                if edge.is_conditional and edge.condition_func:
                    sections.append(edge.condition_func)

            # 5. 生成工作流构建函数
            sections.append(self._gen_workflow_builder(workflow_ir, agent_ir))

            # 6. 生成主函数
            sections.append(self._gen_main(agent_ir))

            # 合并代码
            generated_code = "\n\n\n".join(sections)

            # 写入生成的代码
            output_file = os.path.join(output_dir, f"{agent_ir.name.lower()}_openjiuwen.py")
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(generated_code)
            generated_files.append(output_file)

        # 生成 IR 结果文件
        ir_file = os.path.join(output_dir, f"{agent_ir.name.lower()}_ir.json")
        ir_data = self._serialize_ir(agent_ir, workflow_ir, migration_ir)
        with open(ir_file, "w", encoding="utf-8") as f:
            json.dump(ir_data, f, ensure_ascii=False, indent=2)
        generated_files.append(ir_file)

        # 生成迁移报告
        report = self._gen_report(agent_ir, workflow_ir, migration_ir, generated_files)
        report_file = os.path.join(output_dir, f"{agent_ir.name.lower()}_report.md")
        with open(report_file, "w", encoding="utf-8") as f:
            f.write(report)
        generated_files.append(report_file)

        # 生成迁移指导文档（分析需要手动处理的问题）
        try:
            from .migration_guide import generate_migration_guide
            guide, guide_markdown = generate_migration_guide(output_dir, agent_ir.name)
            if guide.total_issues > 0:
                guide_file = os.path.join(output_dir, f"{agent_ir.name.lower()}_migration_guide.md")
                with open(guide_file, "w", encoding="utf-8") as f:
                    f.write(guide_markdown)
                generated_files.append(guide_file)
        except Exception as e:
            # 迁移指导生成失败不影响主流程
            pass

        return {
            "generated_code": generated_code,
            "generated_files": generated_files,
            "output_dir": output_dir,
            "report": report
        }

    def _gen_multi_file_output(
        self,
        agent_ir: AgentIR,
        workflow_ir: WorkflowIR,
        migration_ir: Optional[MigrationIR],
        output_dir: str,
        project_root: str,
        dependency_graph: Optional[DependencyGraph] = None,
        source_files: Optional[list] = None
    ) -> List[str]:
        """
        生成多文件输出结构

        结构:
        {agent_name}/
        ├── __init__.py
        ├── config.py          # 配置（LLM配置、全局变量）
        ├── tools.py           # 工具函数
        ├── models.py          # 数据模型（从原项目复制）
        ├── utils.py           # 工具函数（从原项目复制）
        ├── components/
        │   ├── __init__.py
        │   └── {node}_comp.py # 每个节点一个组件文件
        ├── routers.py         # 路由函数
        ├── workflow.py        # 工作流构建
        └── main.py            # 主入口
        """
        generated_files = []
        agent_name = agent_ir.name.lower()
        source_files = source_files or []

        # 创建目录结构
        agent_dir = os.path.join(output_dir, agent_name)
        components_dir = os.path.join(agent_dir, "components")
        os.makedirs(components_dir, exist_ok=True)

        # 0. 使用 SmartFileCopier 复制依赖文件
        import_mapping = {}
        if dependency_graph is not None:
            try:
                copier = SmartFileCopier(agent_dir)
                entry_files = set(os.path.abspath(f) for f in source_files)
                copied_files = copier.process_dependencies(dependency_graph, entry_files)
                import_mapping = copier.get_import_mapping()

                # 写入复制的文件
                for filename, content in copied_files.items():
                    file_path = os.path.join(agent_dir, filename)
                    with open(file_path, "w", encoding="utf-8") as f:
                        f.write(content)
                    generated_files.append(file_path)
            except Exception as e:
                # 依赖复制失败不影响主流程
                pass

        # 保存 import_mapping 供组件生成使用
        self._import_mapping = import_mapping

        # 1. 生成 __init__.py
        init_file = os.path.join(agent_dir, "__init__.py")
        init_content = f'''"""
{agent_ir.name} - 由 LG2Jiuwen 自动迁移生成
"""

from .workflow import build_{agent_name}_workflow

__all__ = ["build_{agent_name}_workflow"]
'''
        with open(init_file, "w", encoding="utf-8") as f:
            f.write(init_content)
        generated_files.append(init_file)

        # 2. 生成 config.py
        config_file = os.path.join(agent_dir, "config.py")
        config_content = self._gen_config_file(agent_ir, workflow_ir)
        with open(config_file, "w", encoding="utf-8") as f:
            f.write(config_content)
        generated_files.append(config_file)

        # 3. 生成 tools.py
        # 检查是否有任何节点使用 invoke_tool（即使没有检测到工具定义）
        needs_tools_file = bool(agent_ir.tools)
        if not needs_tools_file:
            for node in workflow_ir.nodes:
                if 'invoke_tool' in node.converted_body:
                    needs_tools_file = True
                    break

        if needs_tools_file:
            tools_file = os.path.join(agent_dir, "tools.py")
            tools_content = self._gen_tools_file(agent_ir, workflow_ir)
            with open(tools_file, "w", encoding="utf-8") as f:
                f.write(tools_content)
            generated_files.append(tools_file)

        # 4. 生成 components/__init__.py
        comp_init_file = os.path.join(components_dir, "__init__.py")
        comp_imports = []
        for node in workflow_ir.nodes:
            comp_imports.append(f"from .{node.name}_comp import {node.class_name}")
        comp_init_content = f'''"""
组件模块
"""

{chr(10).join(comp_imports)}

__all__ = [{", ".join(f'"{n.class_name}"' for n in workflow_ir.nodes)}]
'''
        with open(comp_init_file, "w", encoding="utf-8") as f:
            f.write(comp_init_content)
        generated_files.append(comp_init_file)

        # 5. 生成各个组件文件
        for node in workflow_ir.nodes:
            comp_file = os.path.join(components_dir, f"{node.name}_comp.py")
            comp_content = self._gen_component_file(node, agent_ir)
            with open(comp_file, "w", encoding="utf-8") as f:
                f.write(comp_content)
            generated_files.append(comp_file)

        # 6. 生成 routers.py
        routers_file = os.path.join(agent_dir, "routers.py")
        routers_content = self._gen_routers_file(workflow_ir, agent_ir)
        with open(routers_file, "w", encoding="utf-8") as f:
            f.write(routers_content)
        generated_files.append(routers_file)

        # 7. 生成 workflow.py
        workflow_file = os.path.join(agent_dir, "workflow.py")
        workflow_content = self._gen_workflow_file(workflow_ir, agent_ir)
        with open(workflow_file, "w", encoding="utf-8") as f:
            f.write(workflow_content)
        generated_files.append(workflow_file)

        # 8. 生成 main.py
        main_file = os.path.join(agent_dir, "main.py")
        main_content = self._gen_main_file(agent_ir, workflow_ir)
        with open(main_file, "w", encoding="utf-8") as f:
            f.write(main_content)
        generated_files.append(main_file)

        # 9. 复制资源文件
        if project_root:
            copied_resources = self._copy_resource_files(project_root, agent_dir)
            generated_files.extend(copied_resources)

        # 10. 复制框架无关的依赖文件
        if agent_ir.dependency_files:
            copied_deps = self._copy_dependency_files(agent_ir.dependency_files, agent_dir)
            generated_files.extend(copied_deps)

        return generated_files

    def _copy_resource_files(
        self,
        project_root: str,
        output_dir: str
    ) -> List[str]:
        """
        复制资源文件到输出目录

        Args:
            project_root: 源项目根目录
            output_dir: 输出目录

        Returns:
            复制的文件路径列表
        """
        copied_files = []

        if not project_root or not os.path.isdir(project_root):
            return copied_files

        # 创建资源目录
        resources_dir = os.path.join(output_dir, "resources")

        # 遍历源目录
        for root, dirs, files in os.walk(project_root):
            # 过滤排除的目录
            dirs[:] = [d for d in dirs if not self._should_exclude_dir(d)]

            # 获取相对路径
            rel_root = os.path.relpath(root, project_root)
            if rel_root == ".":
                rel_root = ""

            for file in files:
                if self._should_copy_file(file, rel_root):
                    src_path = os.path.join(root, file)

                    # 确定目标路径
                    if rel_root:
                        dst_dir = os.path.join(resources_dir, rel_root)
                    else:
                        dst_dir = resources_dir

                    os.makedirs(dst_dir, exist_ok=True)
                    dst_path = os.path.join(dst_dir, file)

                    try:
                        shutil.copy2(src_path, dst_path)
                        copied_files.append(dst_path)
                    except Exception as e:
                        # 复制失败不中断流程，只记录警告
                        print(f"警告: 复制资源文件失败 {src_path}: {e}")

        return copied_files

    def _should_exclude_dir(self, dirname: str) -> bool:
        """判断目录是否应该被排除"""
        exclude_dirs = RESOURCE_CONFIG["exclude_dirs"]

        # 精确匹配
        if dirname in exclude_dirs:
            return True

        # 模式匹配（如 *.egg-info）
        for pattern in exclude_dirs:
            if "*" in pattern:
                import fnmatch
                if fnmatch.fnmatch(dirname, pattern):
                    return True

        return False

    def _should_copy_file(self, filename: str, rel_dir: str) -> bool:
        """判断文件是否应该被复制"""
        import fnmatch

        # 检查排除模式
        for pattern in RESOURCE_CONFIG["exclude_patterns"]:
            if fnmatch.fnmatch(filename, pattern):
                return False

        # 检查特定文件名
        if filename in RESOURCE_CONFIG["specific_files"]:
            return True

        # 检查环境文件（以 .env 开头的文件）
        if filename.startswith(".env"):
            return True

        # 检查扩展名
        _, ext = os.path.splitext(filename)
        if ext.lower() in RESOURCE_CONFIG["extensions"]:
            # 排除 Python 代码文件
            if ext.lower() == ".py":
                return False
            return True

        # 检查是否在需要复制的目录中
        if rel_dir:
            top_dir = rel_dir.split(os.sep)[0]
            if top_dir in RESOURCE_CONFIG["directories"]:
                return True

        return False

    def _copy_dependency_files(
        self,
        dependency_files: List[DependencyFileIR],
        output_dir: str
    ) -> List[str]:
        """
        复制框架无关的依赖文件到输出目录

        Args:
            dependency_files: 依赖文件 IR 列表
            output_dir: 输出目录

        Returns:
            复制的文件路径列表
        """
        copied_files = []

        # 不应覆盖的生成文件（这些由迁移工具生成）
        protected_files = {
            "__init__.py",  # 根目录的 __init__.py
            "config.py",
            "tools.py",
            "workflow.py",
            "main.py",
            "routers.py",
        }

        # 与生成文件冲突的目录（这些目录会覆盖同名的 .py 文件）
        # Python 优先使用目录而不是同名的 .py 文件
        conflicting_dirs = {
            "tools",  # tools/ 目录会与生成的 tools.py 冲突
        }

        for dep_file in dependency_files:
            src_path = dep_file.source_path

            # 检查源文件是否存在
            if not os.path.exists(src_path):
                print(f"[CodeGenerator] 依赖文件不存在: {src_path}")
                continue

            # 跳过会覆盖生成文件的依赖文件
            target_basename = os.path.basename(dep_file.target_path)
            target_dirname = os.path.dirname(dep_file.target_path)
            if target_basename in protected_files and (not target_dirname or target_dirname in (".", "")):
                print(f"[CodeGenerator] 跳过依赖文件（保护生成文件）: {dep_file.relative_path}")
                continue

            # 跳过与生成文件冲突的目录
            # 例如：tools/__init__.py 会导致 Python 优先使用 tools/ 目录而不是 tools.py 文件
            relative_path_parts = dep_file.relative_path.replace("\\", "/").split("/")
            target_path_parts = dep_file.target_path.replace("\\", "/").split("/")
            # 检查源路径或目标路径是否以冲突目录开头
            if (relative_path_parts and relative_path_parts[0] in conflicting_dirs) or \
               (target_path_parts and target_path_parts[0] in conflicting_dirs):
                print(f"[CodeGenerator] 跳过依赖文件（避免目录冲突）: {dep_file.relative_path} -> {dep_file.target_path}")
                continue

            # 构建目标路径
            target_path = os.path.join(output_dir, dep_file.target_path)
            target_dir = os.path.dirname(target_path)

            # 确保目标目录存在
            os.makedirs(target_dir, exist_ok=True)

            try:
                # 复制文件
                shutil.copy2(src_path, target_path)
                copied_files.append(target_path)
                print(f"[CodeGenerator] 复制依赖文件: {dep_file.relative_path} -> {dep_file.target_path}")
            except Exception as e:
                print(f"[CodeGenerator] 复制依赖文件失败 {src_path}: {e}")

        return copied_files

    def _gen_config_file(self, agent_ir: AgentIR, workflow_ir: WorkflowIR = None) -> str:
        """生成配置文件"""
        lines = [
            '"""',
            '配置文件',
            '"""',
            '',
            'import os',
        ]

        # 检查是否有任何节点需要 LLM
        any_node_has_llm = False
        if workflow_ir:
            any_node_has_llm = any(node.has_llm for node in workflow_ir.nodes)

        # 添加 LLM 相关导入 (openjiuwen v0.1.4)
        if agent_ir.llm_config or any_node_has_llm:
            lines.append('from openjiuwen.core.foundation.llm import Model, ModelClientConfig, ModelRequestConfig')

        lines.append('')
        lines.append("# SSL 配置")
        lines.append("os.environ['LLM_SSL_VERIFY'] = 'false'")
        lines.append('')

        # 分类全局变量：LLM 相关 vs 其他
        llm_vars = []
        other_vars = []
        llm_keywords = ['LLM', 'MODEL', 'API_KEY', 'API_BASE', 'TEMPERATURE']
        # 排除测试相关变量
        test_keywords = ['pytest', 'test', 'fixture']

        for var in agent_ir.global_vars:
            # 提取变量名（等号左边）
            var_name = var.split('=')[0].strip() if '=' in var else ''
            # 跳过测试相关变量
            if any(kw in var_name.lower() for kw in test_keywords):
                continue
            is_llm_related = any(kw in var_name.upper() for kw in llm_keywords)
            if is_llm_related:
                llm_vars.append(var)
            else:
                other_vars.append(var)

        # 分析 global_vars 需要的导入
        if other_vars:
            # 使用 ImportTracker 分析全局变量代码中使用的类型
            tracker = ImportTracker()
            all_vars_code = '\n'.join(other_vars)
            var_imports = tracker.analyze_code(all_vars_code, agent_ir.imports)
            # 过滤掉 LangGraph 相关的导入，保留外部库导入
            var_imports = filter_imports(var_imports)
            if var_imports:
                lines.append('# 全局变量依赖')
                for imp in var_imports:
                    # 跳过 TODO 注释
                    if not imp.startswith('#'):
                        lines.append(imp)
                lines.append('')

        # 添加非 LLM 全局变量
        if other_vars:
            lines.append('# 全局变量')
            for var in other_vars:
                lines.append(var)
            lines.append('')

        # 添加 LLM 配置（保持源文件变量名）
        if llm_vars:
            lines.append('# LLM 配置')
            for var in llm_vars:
                lines.append(var)
            lines.append('')

        # 生成 get_llm 函数，使用 openjiuwen v0.1.4 API
        # 如果任何节点需要 LLM，都生成默认配置
        if agent_ir.llm_config or llm_vars or any_node_has_llm:
            # 从 llm_vars 中查找 API_KEY 和 API_BASE 变量名
            api_key_var = self._find_var_name(llm_vars, ['API_KEY', 'LLM_API_KEY', 'OPENAI_API_KEY'])
            api_base_var = self._find_var_name(llm_vars, ['API_BASE', 'LLM_API_BASE', 'OPENAI_API_BASE'])
            model_name_var = self._find_model_name_var(agent_ir)

            # 检查 llm_vars 中是否已经定义了模型名称变量
            llm_var_names = {var.split('=')[0].strip() for var in llm_vars if '=' in var}
            model_name_already_defined = model_name_var in llm_var_names

            # 只在没有定义时添加默认的 MODEL_NAME
            if not model_name_already_defined:
                lines.append('# LLM 模型名称')
                lines.append(f'{model_name_var} = os.getenv("{model_name_var}", "gpt-4")')
                lines.append('')

            # 如果没有找到 API 配置变量，使用环境变量
            if not api_key_var or api_key_var not in [v.split('=')[0].strip() for v in llm_vars]:
                api_key_var = 'os.getenv("OPENAI_API_KEY", "")'
            if not api_base_var or api_base_var not in [v.split('=')[0].strip() for v in llm_vars]:
                api_base_var = 'os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")'

            lines.extend([
                '',
                'def get_llm():',
                '    """获取 LLM 实例 (openjiuwen v0.1.4)"""',
                '    client_config = ModelClientConfig(',
                '        client_id="default_llm",',
                '        client_provider="OpenAI",',
                f'        api_key={api_key_var},',
                f'        api_base={api_base_var},',
                '        verify_ssl=False,  # 禁用 SSL 验证，避免证书问题',
                '    )',
                '    model_config = ModelRequestConfig(',
                f'        model_name={model_name_var},',
                '        temperature=0.7,',
                '    )',
                '    return Model(model_client_config=client_config, model_config=model_config)',
            ])

        return '\n'.join(lines)

    def _find_var_name(self, var_list: List[str], candidates: List[str]) -> Optional[str]:
        """从变量列表中查找匹配的变量名"""
        for var in var_list:
            var_name = var.split('=')[0].strip() if '=' in var else ''
            for candidate in candidates:
                if var_name.upper() == candidate.upper():
                    return var_name
        # 如果找不到，返回第一个候选项
        return candidates[0] if candidates else None

    def _find_model_name_var(self, agent_ir: AgentIR) -> str:
        """从全局变量中查找模型名称变量"""
        # 候选变量名（按优先级排列）
        candidates = ['MODEL_NAME', 'LLM_MODEL_NAME', 'LLM_MODEL', 'MODEL']

        for var in agent_ir.global_vars:
            var_name = var.split('=')[0].strip() if '=' in var else ''
            var_upper = var_name.upper()
            for candidate in candidates:
                if var_upper == candidate:
                    return var_name

        # 如果找不到精确匹配，尝试模糊匹配（包含 MODEL 且包含 NAME）
        for var in agent_ir.global_vars:
            var_name = var.split('=')[0].strip() if '=' in var else ''
            var_upper = var_name.upper()
            if 'MODEL' in var_upper and 'NAME' in var_upper:
                return var_name

        # 如果还是找不到，尝试只包含 MODEL 的变量
        for var in agent_ir.global_vars:
            var_name = var.split('=')[0].strip() if '=' in var else ''
            var_upper = var_name.upper()
            if 'MODEL' in var_upper and 'API' not in var_upper and 'BASE' not in var_upper:
                return var_name

        # 默认返回 MODEL_NAME
        return 'MODEL_NAME'

    def _gen_tools_file(self, agent_ir: AgentIR, workflow_ir: WorkflowIR = None) -> str:
        """生成工具文件

        Args:
            agent_ir: Agent IR 数据
            workflow_ir: 工作流 IR 数据（可选，用于兼容性）
        """
        lines = [
            '"""',
            '工具函数',
            '"""',
            '',
        ]

        # 检查需要的导入
        tool_code = "\n".join(t.converted_body for t in agent_ir.tools)
        if "httpx" in tool_code:
            lines.append('import httpx')

        # openjiuwen v0.1.4 工具导入
        lines.extend([
            'from typing import Any, Dict, Optional',
            'from openjiuwen.core.foundation.tool import tool',
            '',
            'from .config import *',
            '',
        ])

        # 添加工具函数
        for tool in agent_ir.tools:
            lines.append(self._gen_tool(tool))
            lines.append('')

        # 添加工具映射变量
        tool_map_name = agent_ir.tool_map_var_name or "tool_map"
        if agent_ir.tool_related_vars:
            # 使用从源代码提取的工具映射
            lines.append('# 工具映射')
            for var in agent_ir.tool_related_vars:
                lines.append(var)
            lines.append('')
        elif agent_ir.tools:
            # 自动生成工具映射
            lines.append('# 工具映射')
            tool_entries = ', '.join(
                f'"{t.name}": {t.func_name}' for t in agent_ir.tools
            )
            lines.append(f'{tool_map_name} = {{{tool_entries}}}')
            lines.append('')
        else:
            # 没有检测到工具定义，生成空映射占位符
            # 这种情况通常发生在源代码使用了 ToolNode 但工具定义在其他模块
            lines.extend([
                '# 工具映射',
                '# TODO: 源代码使用了 ToolNode，但未能自动提取工具定义',
                '# 请手动添加工具函数并更新此映射',
                f'{tool_map_name} = {{',
                '    # "tool_name": tool_function,',
                '}',
                '',
            ])

        # 添加 invoke_tool 辅助函数 (openjiuwen v0.1.4)
        lines.extend([
            '',
            'async def invoke_tool(tool_name: str, tool_args = None) -> str:',
            '    """',
            '    调用工具的辅助函数 (openjiuwen v0.1.4)',
            '',
            '    openJiuwen 的 @tool 装饰器返回 LocalFunction，',
            '    需要通过 await tool.invoke(inputs) 调用。',
            '',
            '    兼容处理：如果 tool_args 是字符串，会尝试转换为 dict。',
            '    """',
            '    if tool_args is None:',
            '        tool_args = {}',
            '    # 兼容 LangGraph 的字符串参数传递方式',
            '    # LangGraph 工具可以接受单个字符串参数，openJiuwen 需要 dict',
            '    if isinstance(tool_args, str):',
            '        # 尝试从工具函数中获取参数名',
            f'        tool_func = {tool_map_name}.get(tool_name)',
            '        if tool_func is not None:',
            '            # openJiuwen 工具使用 card.input_params 存储参数信息',
            '            try:',
            '                card = getattr(tool_func, "card", None)',
            '                if card and hasattr(card, "input_params"):',
            '                    # 从 input_params 获取参数名',
            '                    props = card.input_params.get("properties", {})',
            '                    if props:',
            '                        first_param = list(props.keys())[0]',
            '                        tool_args = {first_param: tool_args}',
            '                    else:',
            '                        tool_args = {"input": tool_args}',
            '                else:',
            '                    tool_args = {"input": tool_args}',
            '            except Exception:',
            '                tool_args = {"input": tool_args}',
            '        else:',
            '            tool_args = {"input": tool_args}',
            f'    tool_func = {tool_map_name}.get(tool_name)',
            '    if tool_func is None:',
            '        return f"未知工具: {tool_name}"',
            '    return await tool_func.invoke(tool_args)',
            '',
        ])

        return '\n'.join(lines)

    def _gen_component_file(self, node: WorkflowNodeIR, agent_ir: AgentIR) -> str:
        """生成单个组件文件"""
        lines = [
            '"""',
            f'{node.name} 组件',
            '"""',
            '',
        ]

        # 首先添加源文件的 imports（更完整）
        seen_imports = set()
        if node.source_imports:
            # 过滤掉不需要的 LangGraph import
            filtered_imports = filter_imports(node.source_imports)
            for imp in filtered_imports:
                if imp not in seen_imports:
                    seen_imports.add(imp)
                    lines.append(imp)
            if filtered_imports:
                lines.append('')

        # 预先进行后处理，用于导入检测
        postprocessed_body = self._postprocess_llm_patterns(node.converted_body)

        # 添加从依赖文件复制的类/函数的导入
        import_mapping = getattr(self, '_import_mapping', {})
        if import_mapping:
            # 检查后处理的组件代码中实际使用的依赖
            all_code = postprocessed_body + '\n' + (node.init_code or '')
            dep_imports = self._gen_dependency_imports(all_code, import_mapping)
            for imp in dep_imports:
                if imp not in seen_imports:
                    seen_imports.add(imp)
                    lines.append(imp)
            if dep_imports:
                lines.append('')

        # 使用 ImportTracker 分析后处理的代码需要的额外 import
        tracker = ImportTracker()
        extra_imports = tracker.analyze_code(postprocessed_body, agent_ir.imports)
        # 过滤掉不需要的 LangGraph import
        extra_imports = filter_imports(extra_imports)

        # 添加分析出的标准库和第三方库 import（补充源文件没有的）
        # 需要单独添加的 openjiuwen 基础 import（下面会硬编码添加）
        hardcoded_openjiuwen_imports = {
            'from openjiuwen.core.workflow import',
            'from openjiuwen.core.workflow.components import',
            'from openjiuwen.core.context_engine import',
        }
        for imp in extra_imports:
            # 只排除硬编码的 openjiuwen 基础 import，其他 openjiuwen import（如消息类型）需要保留
            is_hardcoded = any(imp.startswith(prefix) for prefix in hardcoded_openjiuwen_imports)
            if not is_hardcoded and imp not in seen_imports:
                seen_imports.add(imp)
                lines.append(imp)

        if extra_imports:
            lines.append('')

        lines.extend([
            'from openjiuwen.core.workflow import WorkflowComponent, ComponentExecutable, Input, Output',
            'from openjiuwen.core.workflow.components import Session',
            'from openjiuwen.core.context_engine import ModelContext',
        ])

        # 添加 config 导入
        config_imports = []
        if node.has_llm:
            model_name_var = self._find_model_name_var(agent_ir)
            config_imports.extend(['get_llm', model_name_var])

        # 检查代码中是否使用了 config 中的其他变量
        # 使用后处理后的代码进行检查（因为后处理会转换 self.system_prompt → SYSTEM_PROMPT）
        postprocessed_code = self._postprocess_llm_patterns(node.converted_body)
        config_vars_in_code = self._find_config_vars_in_code(postprocessed_code, agent_ir)
        for var in config_vars_in_code:
            if var not in config_imports:
                config_imports.append(var)

        if config_imports:
            lines.append(f'from ..config import {", ".join(config_imports)}')

        # 添加工具导入 - 检查代码中是否使用了工具映射变量、invoke_tool 或工具函数
        imports_list = []
        # 检查是否使用了 invoke_tool（优先检查）
        if 'invoke_tool(' in node.converted_body:
            imports_list.append('invoke_tool')
        # 检查是否使用了工具映射变量（使用从源代码提取的变量名）
        tool_map_name = agent_ir.tool_map_var_name or "tool_map"
        if tool_map_name in node.converted_body:
            imports_list.append(tool_map_name)
        # 检查是否使用了单个工具函数
        if agent_ir.tools:
            for tool in agent_ir.tools:
                func_name = tool.func_name or tool.name.lower()
                # 检查代码中是否直接调用了该工具函数
                if func_name + '(' in node.converted_body or func_name + ' ' in node.converted_body:
                    if func_name not in imports_list:
                        imports_list.append(func_name)
        if imports_list:
            lines.append(f'from ..tools import {", ".join(imports_list)}')

        lines.append('')
        lines.append('')

        # 生成组件类（多文件模式）
        lines.append(self._gen_component_multi_file(node, agent_ir))

        return '\n'.join(lines)

    def _gen_component_multi_file(self, node: WorkflowNodeIR, agent_ir: AgentIR) -> str:
        """生成组件类（多文件模式，使用 get_llm）

        数据传递方式：
        1. return 的值自动同步给下游，存储为 {节点名}.{字段名}
        2. 全局状态变量需显式调用 runtime.update_global_state() 更新，
           所有组件都能通过 runtime.get_global_state("key") 访问
        """
        # 生成初始化方法
        init_method = self._gen_init_method_multi_file(node, agent_ir)

        # 生成输出初始化
        output_init = self._gen_output_init(node.outputs)

        # 生成输出字典（所有输出通过 return 传递给下游）
        outputs_dict = "{" + ", ".join(f'"{o}": {o}' for o in node.outputs) + "}" if node.outputs else "{}"

        # 确定哪些是全局状态变量（初始输入）
        global_state_keys = set(agent_ir.initial_inputs.keys()) if agent_ir.initial_inputs else set()
        global_outputs = [o for o in node.outputs if o in global_state_keys]

        # 处理组件逻辑代码
        body_code = node.converted_body
        body_code = body_code.replace("__COLLECTED_OUTPUTS__", outputs_dict)

        # 后处理：转换未被规则处理的 LLM 调用模式
        body_code = self._postprocess_llm_patterns(body_code)

        # 将全局状态变量的访问从 inputs.get/inputs[] 转换为 runtime.get_global_state()
        body_code = self._convert_global_state_access(body_code, global_state_keys)

        docstring = node.docstring or f"{node.name} 组件"

        # 检查代码是否已经以 return 结尾
        body_lines = [l for l in body_code.strip().split('\n') if l.strip()]
        has_final_return = body_lines and body_lines[-1].strip().startswith('return ')

        # 生成更新全局状态的代码
        if global_outputs:
            global_dict = "{" + ", ".join(f'"{o}": {o}' for o in global_outputs) + "}"
            update_global_state = f"session.update_global_state({global_dict})"
        else:
            update_global_state = ""

        if has_final_return:
            # 在 return 之前插入 update_global_state
            if update_global_state:
                body_code = self._insert_global_state_update(body_code, global_outputs)
            return f'''class {node.class_name}(WorkflowComponent, ComponentExecutable):
    """{docstring}"""

{init_method}

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
{output_init}
        # 组件逻辑（转换来源: {node.conversion_source}）
{self._indent(body_code, 8)}'''
        else:
            ending_code = ""
            if update_global_state:
                ending_code = f"\n        # 更新全局状态\n        {update_global_state}"

            return f'''class {node.class_name}(WorkflowComponent, ComponentExecutable):
    """{docstring}"""

{init_method}

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
{output_init}
        # 组件逻辑（转换来源: {node.conversion_source}）
{self._indent(body_code, 8)}{ending_code}
        return {outputs_dict}'''

    def _postprocess_llm_patterns(self, body_code: str) -> str:
        """
        后处理：转换未被规则处理的 LLM 调用模式

        转换规则：
        1. model = load_chat_model(...).bind_tools(...) → 删除（使用 self._llm）
        2. model.ainvoke(...) → await self._llm.invoke(...)
        3. model.invoke(...) → await self._llm.invoke(...)
        4. self.model → self.model_name
        5. self.system_prompt → SYSTEM_PROMPT (config 变量)
        """
        import re

        result = body_code

        # 1. 移除 load_chat_model 相关的赋值语句
        # 匹配 model = load_chat_model(...).bind_tools(...) 或 model = load_chat_model(...)
        load_chat_pattern = r'^[ \t]*\w+\s*=\s*load_chat_model\([^)]*\)(?:\.bind_tools\([^)]*\))?[ \t]*\n?'
        result = re.sub(load_chat_pattern, '# LLM 已通过 self._llm 初始化\n', result, flags=re.MULTILINE)

        # 2. 转换 model.ainvoke(...) 为 await self._llm.invoke(...)
        # 匹配 await model.ainvoke([...]) 模式
        ainvoke_pattern = r'await\s+(\w+)\.ainvoke\s*\(([^)]*)\)'
        def replace_ainvoke(m):
            var_name = m.group(1)
            args = m.group(2)
            # 如果变量名像 LLM 变量 (model, llm, chat等)
            if var_name.lower() in ('model', 'llm', 'chat', 'chat_model'):
                return f'await self._llm.invoke(model=self.model_name, messages={args})'
            return m.group(0)
        result = re.sub(ainvoke_pattern, replace_ainvoke, result)

        # 3. 转换非 await 的 model.ainvoke(...) - 这种情况可能在某些代码中出现
        # model.ainvoke(...) → await self._llm.invoke(...)
        sync_ainvoke_pattern = r'(?<!await\s)(\w+)\.ainvoke\s*\(([^)]*)\)'
        def replace_sync_ainvoke(m):
            var_name = m.group(1)
            args = m.group(2)
            if var_name.lower() in ('model', 'llm', 'chat', 'chat_model'):
                return f'await self._llm.invoke(model=self.model_name, messages={args})'
            return m.group(0)
        result = re.sub(sync_ainvoke_pattern, replace_sync_ainvoke, result)

        # 4. 转换 model.invoke(...) 为 await self._llm.invoke(...)
        # 注意不要匹配 invoke_tool
        invoke_pattern = r'(?<!await\s)(\w+)\.invoke\s*\(([^)]*)\)'
        def replace_invoke(m):
            var_name = m.group(1)
            args = m.group(2)
            if var_name.lower() in ('model', 'llm', 'chat', 'chat_model'):
                return f'await self._llm.invoke(model=self.model_name, messages={args})'
            return m.group(0)
        result = re.sub(invoke_pattern, replace_invoke, result)

        # 4.5 修复已存在的 self._llm.invoke 调用但缺少 model 参数的情况
        # self._llm.invoke(messages=...) → self._llm.invoke(model=self.model_name, messages=...)
        # 支持多行调用：self._llm.invoke(\n    messages=...)
        missing_model_pattern = r'self\._llm\.invoke\(\s*messages='
        if re.search(missing_model_pattern, result) and 'model=' not in result:
            result = re.sub(
                r'self\._llm\.invoke\(\s*messages=',
                'self._llm.invoke(model=self.model_name, messages=',
                result
            )

        # 5. 转换 self.model (来自 runtime.context.model) → self.model_name
        # 仅匹配独立的 self.model，不匹配 self.model_name
        result = re.sub(r'\bself\.model\b(?!_)', 'self.model_name', result)

        # 6. 转换 self.system_prompt → SYSTEM_PROMPT
        result = re.sub(r'\bself\.system_prompt\b', 'SYSTEM_PROMPT', result)

        # 7. 处理 LangGraph Configuration 模式
        # Configuration.from_runnable_config(config) → 创建默认 Configuration
        # 检测 configuration = Configuration.from_runnable_config(...) 模式
        config_pattern = r'(\w+)\s*=\s*Configuration\.from_runnable_config\([^)]*\)'
        def replace_config(m):
            var_name = m.group(1)
            # 替换为使用 _get_configuration() 辅助函数
            return f'{var_name} = self._get_configuration()'
        result = re.sub(config_pattern, replace_config, result)

        # 8. 处理 config 参数引用（LangGraph RunnableConfig）
        # config.get("configurable", {}) → {}（因为 openJiuwen 不使用 RunnableConfig）
        result = re.sub(r'config\.get\(["\']configurable["\']\s*,\s*\{\}\)', '{}', result)

        # 9. 处理工具调用的 await
        # openJiuwen 的 @tool 装饰器返回 LocalFunction，需要 await tool.invoke()
        # tool_map[key].invoke(...) → await tool_map[key].invoke(...)
        # 只对未添加 await 的调用添加 await
        tool_invoke_pattern = r'(?<!await\s)(tool_map\[[^\]]+\]\.invoke\([^)]*\))'
        result = re.sub(tool_invoke_pattern, r'await \1', result)

        # 10. 处理通过变量访问的工具调用
        # tool.invoke(...) → await tool.invoke(...)（当 tool 是从 tool_map 获取的）
        # 这种情况较复杂，只处理常见模式
        tool_var_invoke_pattern = r'(?<!await\s)((?:selected_tool|tool_func|current_tool|tool)\.invoke\([^)]*\))'
        result = re.sub(tool_var_invoke_pattern, r'await \1', result)

        # 11. 处理 invoke_tool 调用的 await
        # invoke_tool(...) → await invoke_tool(...)
        invoke_tool_pattern = r'(?<!await\s)(invoke_tool\([^)]*\))'
        result = re.sub(invoke_tool_pattern, r'await \1', result)

        # 12. 替换 LangChain 消息类型为 openJiuwen 等效类型
        # AIMessage → AssistantMessage
        result = re.sub(r'\bAIMessage\b', 'AssistantMessage', result)
        # HumanMessage → UserMessage
        result = re.sub(r'\bHumanMessage\b', 'UserMessage', result)
        # ToolMessage 保留（openJiuwen 可能有等效类型，暂时保留）

        return result

    def _convert_global_state_access(self, body_code: str, global_state_keys: set) -> str:
        """
        将全局状态变量的访问从 inputs 转换为 session.get_global_state()

        转换规则：
        - inputs.get("key", default) → session.get_global_state("key") or default
        - inputs.get("key") → session.get_global_state("key")
        - inputs["key"] → session.get_global_state("key")

        只对 global_state_keys 中的变量进行转换
        """
        import re

        if not global_state_keys:
            return body_code

        result = body_code

        for key in global_state_keys:
            # 转换 inputs.get("key", default) → (session.get_global_state("key") or default)
            # 注意：需要处理默认值
            pattern_with_default = rf'inputs\.get\(["\']({re.escape(key)})["\']\s*,\s*([^)]+)\)'
            result = re.sub(
                pattern_with_default,
                lambda m: f'(session.get_global_state("{m.group(1)}") or {m.group(2).strip()})',
                result
            )

            # 转换 inputs.get("key") → session.get_global_state("key")
            pattern_no_default = rf'inputs\.get\(["\']({re.escape(key)})["\']\)'
            result = re.sub(
                pattern_no_default,
                lambda m: f'session.get_global_state("{m.group(1)}")',
                result
            )

            # 转换 inputs["key"] → session.get_global_state("key")
            pattern_subscript = rf'inputs\[["\']({re.escape(key)})["\']\]'
            result = re.sub(
                pattern_subscript,
                lambda m: f'session.get_global_state("{m.group(1)}")',
                result
            )

        return result

    def _insert_global_state_update(self, body_code: str, global_outputs: List[str]) -> str:
        """在 return 语句之前插入全局状态更新

        从 return 字典中提取实际值，确保 update_global_state 使用正确的值，
        而非可能仍为 None 的初始化变量名。
        """
        if not global_outputs:
            return body_code

        lines = body_code.split('\n')
        result_lines = []

        for line in lines:
            stripped = line.strip()
            if stripped.startswith('return '):
                # 从 return 语句提取实际值
                return_values = self._parse_return_dict_values(stripped)

                global_pairs = []
                for o in global_outputs:
                    if o in return_values:
                        # 使用 return 字典中的实际表达式
                        global_pairs.append(f'"{o}": {return_values[o]}')
                    else:
                        global_pairs.append(f'"{o}": {o}')

                global_dict = "{" + ", ".join(global_pairs) + "}"

                # 获取当前行的缩进
                indent = len(line) - len(line.lstrip())
                indent_str = ' ' * indent
                # 在 return 之前插入更新全局状态
                result_lines.append(f'{indent_str}# 更新全局状态')
                result_lines.append(f'{indent_str}session.update_global_state({global_dict})')
            result_lines.append(line)

        return '\n'.join(result_lines)

    def _parse_return_dict_values(self, return_stmt: str) -> dict:
        """解析 return {'key': value, ...} 提取键值映射"""
        import ast as _ast
        try:
            dict_str = return_stmt.strip()[len('return '):]
            tree = _ast.parse(dict_str, mode='eval')
            if isinstance(tree.body, _ast.Dict):
                result = {}
                for key, value in zip(tree.body.keys, tree.body.values):
                    if isinstance(key, _ast.Constant):
                        result[key.value] = _ast.unparse(value)
                return result
        except Exception:
            pass
        return {}

    def _gen_init_method_multi_file(self, node: WorkflowNodeIR, agent_ir: AgentIR) -> str:
        """生成初始化方法（多文件模式，使用 get_llm）"""
        init_lines = []
        has_config_pattern = 'Configuration.from_runnable_config' in node.converted_body

        # 添加 LLM 初始化
        if node.has_llm:
            model_name_var = self._find_model_name_var(agent_ir)
            init_lines.extend([
                '    def __init__(self, llm=None):',
                '        if llm:',
                '            self._llm = llm',
                '        else:',
                '            self._llm = get_llm()',
                f'        self.model_name = {model_name_var}',
            ])
        else:
            init_lines.append('    def __init__(self):')

        # 添加源类的 __init__ 代码（如 self.agents = Agents()）
        if node.init_code:
            for line in node.init_code.split('\n'):
                if line.strip():
                    init_lines.append(f'        {line.strip()}')

        # 如果没有任何初始化代码，添加 pass
        if len(init_lines) == 1:  # 只有 def __init__
            init_lines.append('        pass')

        # 添加 _get_configuration 辅助方法（如果使用了 Configuration 模式）
        if has_config_pattern:
            init_lines.extend([
                '',
                '    def _get_configuration(self):',
                '        """获取配置（LangGraph Configuration 兼容层）"""',
                '        # 返回一个简单对象，模拟 Configuration 的属性',
                '        class _Config:',
                '            my_configurable_param = "default"',
                '        return _Config()',
            ])

        return '\n'.join(init_lines)

    def _gen_routers_file(self, workflow_ir: WorkflowIR, agent_ir: AgentIR) -> str:
        """生成路由函数文件"""
        lines = [
            '"""',
            '路由函数',
            '"""',
            '',
        ]

        # 收集路由函数中使用的外部变量和需要的导入
        router_code = '\n'.join(e.condition_func or '' for e in workflow_ir.edges if e.is_conditional)

        # 检测路由代码中需要的导入
        # 注意：openJiuwen 使用 AssistantMessage 而非 AIMessage
        required_imports = []
        if 'AIMessage' in router_code:
            # openJiuwen 的 LLM 返回 AssistantMessage，不是 AIMessage
            required_imports.append('from openjiuwen.core.foundation.llm.schema.message import AssistantMessage')
        if 'HumanMessage' in router_code:
            required_imports.append('from openjiuwen.core.foundation.llm.schema.message import UserMessage')
        if 'ToolMessage' in router_code:
            required_imports.append('from openjiuwen.core.foundation.llm.schema.message import ToolMessage')

        for imp in required_imports:
            lines.append(imp)

        lines.append('from openjiuwen.core.workflow.components import Session')

        config_vars = self._find_config_vars_in_code(router_code, agent_ir)

        if config_vars:
            lines.append(f'from .config import {", ".join(config_vars)}')

        lines.append('')

        # 检查是否使用了 tools_condition，如果是则生成等效函数
        if 'tools_condition' in router_code:
            lines.append(self._gen_tools_condition_func())
            lines.append('')

        # 添加路由函数，并后处理转换 __end__ 为 end
        for edge in workflow_ir.edges:
            if edge.is_conditional and edge.condition_func:
                # 转换 LangGraph 特殊常量
                func_code = edge.condition_func
                func_code = func_code.replace("'__end__'", "'end'")
                func_code = func_code.replace('"__end__"', '"end"')
                func_code = func_code.replace("'__start__'", "'start'")
                func_code = func_code.replace('"__start__"', '"start"')
                # openJiuwen 使用 AssistantMessage 而非 AIMessage
                func_code = func_code.replace('AIMessage', 'AssistantMessage')
                # openJiuwen 使用 UserMessage 而非 HumanMessage
                func_code = func_code.replace('HumanMessage', 'UserMessage')
                lines.append(func_code)
                lines.append('')

        if not any(e.is_conditional for e in workflow_ir.edges):
            lines.append('# 无条件路由')

        return '\n'.join(lines)

    def _gen_tools_condition_func(self) -> str:
        """生成 tools_condition 等效函数"""
        return '''def tools_condition(session: Session) -> str:
    """
    检查最后一条消息是否包含工具调用

    等效于 langgraph.prebuilt.tools_condition
    返回 "tools" 如果有工具调用，否则返回 "end"
    """
    messages = session.get_global_state("messages") or []
    if not messages:
        return "end"

    last_message = messages[-1]

    # 检查是否有 tool_calls 属性
    tool_calls = getattr(last_message, "tool_calls", None)
    if tool_calls:
        return "tools"

    # 检查是否有 additional_kwargs 中的 tool_calls
    additional_kwargs = getattr(last_message, "additional_kwargs", {})
    if additional_kwargs.get("tool_calls"):
        return "tools"

    return "end"'''

    def _find_config_vars_in_code(self, code: str, agent_ir: AgentIR) -> List[str]:
        """查找代码中使用的 config 变量"""
        import re
        config_vars = []

        # 从全局变量中提取变量名
        all_var_names = set()
        for var in agent_ir.global_vars:
            if '=' in var:
                var_name = var.split('=')[0].strip()
                all_var_names.add(var_name)

        # 检查代码中是否使用了这些变量
        for var_name in all_var_names:
            # 确保是独立的变量引用（不是字符串的一部分）
            if re.search(rf'\b{var_name}\b', code):
                config_vars.append(var_name)

        return config_vars

    def _gen_dependency_imports(self, code: str, import_mapping: Dict[str, str]) -> List[str]:
        """
        生成依赖文件的导入语句

        Args:
            code: 组件代码
            import_mapping: 名称到导入语句的映射，如 {"Agents": "from .agents import Agents"}

        Returns:
            调整后的导入语句列表（适配 components/ 子目录）
        """
        import re
        # 按模块分组收集需要导入的名称
        # import_mapping 格式: {"Agents": "from .agents import Agents", ...}
        imports_by_statement: Dict[str, List[str]] = {}

        for name, import_stmt in import_mapping.items():
            # 检查代码中是否使用了该名称（作为独立标识符）
            # 匹配: Agents(), Agents, self.agents = Agents() 等
            if re.search(rf'\b{re.escape(name)}\b', code):
                # 从 import 语句中提取模块部分
                # "from .agents import Agents" -> ".agents"
                match = re.match(r'from\s+(\.+\w+)\s+import', import_stmt)
                if match:
                    module = match.group(1)
                    if module not in imports_by_statement:
                        imports_by_statement[module] = []
                    imports_by_statement[module].append(name)

        # 生成导入语句，相同模块的合并为一条
        imports = []
        for module, names in sorted(imports_by_statement.items()):
            # 转换模块路径为相对导入 (. -> .., 因为组件在 components/ 子目录)
            # .agents -> ..agents
            if module.startswith('.'):
                relative_module = '.' + module
            else:
                relative_module = '..' + module

            names_str = ', '.join(sorted(names))
            imports.append(f'from {relative_module} import {names_str}')

        return imports

    def _gen_workflow_file(self, workflow_ir: WorkflowIR, agent_ir: AgentIR) -> str:
        """生成工作流构建文件"""
        lines = [
            '"""',
            '工作流构建',
            '"""',
            '',
            'from openjiuwen.core.workflow import Workflow, Start, End',
            '',
        ]

        # 导入组件
        for node in workflow_ir.nodes:
            lines.append(f'from .components.{node.name}_comp import {node.class_name}')

        # 导入路由
        router_names = [e.router_name for e in workflow_ir.edges if e.is_conditional and e.router_name]
        if router_names:
            lines.append(f'from .routers import {", ".join(router_names)}')

        lines.append('')
        lines.append('')

        # 生成工作流构建函数
        lines.append(self._gen_workflow_builder(workflow_ir, agent_ir))

        return '\n'.join(lines)

    def _gen_main_file(self, agent_ir: AgentIR, workflow_ir: Optional[WorkflowIR] = None) -> str:
        """生成主入口文件"""
        agent_name = agent_ir.name.lower()

        # 使用从源代码提取的示例输入
        input_fields = []

        if agent_ir.initial_inputs:
            for field_name, field_value in agent_ir.initial_inputs.items():
                # 优先使用 example_inputs 中的示例值
                if field_name in agent_ir.example_inputs:
                    example_value = agent_ir.example_inputs[field_name]
                    input_fields.append(f'        "{field_name}": {repr(example_value)}')
                elif isinstance(field_value, str) and field_value.startswith("${"):
                    # 变量占位符，没有示例值时使用空值
                    input_fields.append(f'        "{field_name}": ""')
                else:
                    # 直接值
                    input_fields.append(f'        "{field_name}": {repr(field_value)}')
        else:
            # 回退：空输入
            input_fields = ['        # TODO: 添加输入参数']

        inputs_content = ",\n".join(input_fields)

        return f'''"""
主入口
"""

import asyncio
import sys
import os

# 设置工作流超时时间（秒），默认 60s 对多 LLM 节点不够
os.environ.setdefault("WORKFLOW_EXECUTE_TIMEOUT", "300")

# 支持直接运行
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openjiuwen.core.workflow import create_workflow_session

from {agent_name}.workflow import build_{agent_name}_workflow


async def main():
    """主函数"""
    workflow = build_{agent_name}_workflow()
    session = create_workflow_session()

    # 示例输入
    inputs = {{
{inputs_content}
    }}

    result = await workflow.invoke(inputs, session)
    print("执行结果:", result)


def run(inputs: dict) -> dict:
    """运行 Agent"""
    workflow = build_{agent_name}_workflow()
    session = create_workflow_session()
    return asyncio.run(workflow.invoke(inputs, session))


if __name__ == "__main__":
    asyncio.run(main())
'''

    def _serialize_ir(
        self,
        agent_ir: AgentIR,
        workflow_ir: WorkflowIR,
        migration_ir: Optional[MigrationIR]
    ) -> Dict[str, Any]:
        """序列化 IR 为字典（完整版本）"""
        return {
            "agent": {
                "name": agent_ir.name,
                "llm_config": {
                    "model_name": agent_ir.llm_config.model_name,
                    "temperature": agent_ir.llm_config.temperature,
                    "other_params": agent_ir.llm_config.other_params
                } if agent_ir.llm_config else None,
                "tools": [
                    {
                        "name": t.name,
                        "func_name": t.func_name,
                        "description": t.description,
                        "parameters": t.parameters,
                        "converted_body": t.converted_body
                    }
                    for t in agent_ir.tools
                ],
                "state_fields": agent_ir.state_fields,
                "global_vars": agent_ir.global_vars,
                "tool_related_vars": agent_ir.tool_related_vars,
                "tool_map_var_name": agent_ir.tool_map_var_name,
                "initial_inputs": agent_ir.initial_inputs,
                "example_inputs": agent_ir.example_inputs,
                "dependency_files": [
                    {
                        "source_path": d.source_path,
                        "relative_path": d.relative_path,
                        "target_path": d.target_path,
                        "file_type": d.file_type,
                        "exports": d.exports
                    }
                    for d in agent_ir.dependency_files
                ] if agent_ir.dependency_files else []
            },
            "workflow": {
                "entry_node": workflow_ir.entry_node,
                "state_class_name": workflow_ir.state_class_name,
                "nodes": [
                    {
                        "name": n.name,
                        "class_name": n.class_name,
                        "inputs": n.inputs,
                        "outputs": n.outputs,
                        "conversion_source": n.conversion_source,
                        "has_llm": n.has_llm,
                        "has_tools": n.has_tools,
                        "docstring": n.docstring,
                        "converted_body": n.converted_body
                    }
                    for n in workflow_ir.nodes
                ],
                "edges": [
                    {
                        "source": e.source,
                        "target": e.target,
                        "is_conditional": e.is_conditional,
                        "condition_func": e.condition_func,
                        "condition_map": e.condition_map,
                        "router_name": e.router_name
                    }
                    for e in workflow_ir.edges
                ]
            },
            "stats": migration_ir.conversion_stats if migration_ir else {}
        }

    def _gen_report(
        self,
        agent_ir: AgentIR,
        workflow_ir: WorkflowIR,
        migration_ir: Optional[MigrationIR],
        generated_files: List[str]
    ) -> str:
        """生成迁移报告"""
        stats = migration_ir.conversion_stats if migration_ir else {}

        report_lines = [
            "# LG2Jiuwen 迁移报告",
            "",
            f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## 概览",
            "",
            f"- **Agent 名称**: {agent_ir.name}",
            f"- **节点数量**: {len(workflow_ir.nodes)}",
            f"- **边数量**: {len(workflow_ir.edges)}",
            f"- **工具数量**: {len(agent_ir.tools)}",
            "",
            "## 转换统计",
            "",
            "| 指标 | 数量 |",
            "|------|------|",
            f"| 规则处理 | {stats.get('rule_count', 0)} |",
            f"| AI 处理 | {stats.get('ai_count', 0)} |",
            f"| 总节点数 | {stats.get('total_nodes', len(workflow_ir.nodes))} |",
            f"| 总边数 | {stats.get('total_edges', len(workflow_ir.edges))} |",
            f"| 总工具数 | {stats.get('total_tools', len(agent_ir.tools))} |",
            "",
            "## 节点详情",
            "",
            "| 节点名 | 类名 | 输入 | 输出 | 转换来源 |",
            "|--------|------|------|------|----------|",
        ]

        for node in workflow_ir.nodes:
            inputs_str = ", ".join(node.inputs) if node.inputs else "-"
            outputs_str = ", ".join(node.outputs) if node.outputs else "-"
            report_lines.append(
                f"| {node.name} | {node.class_name} | {inputs_str} | {outputs_str} | {node.conversion_source} |"
            )

        report_lines.extend([
            "",
            "## 边详情",
            "",
            "| 源节点 | 目标节点 | 类型 |",
            "|--------|----------|------|",
        ])

        for edge in workflow_ir.edges:
            edge_type = "条件" if edge.is_conditional else "普通"
            target = edge.target or f"(路由: {edge.router_name})"
            report_lines.append(f"| {edge.source} | {target} | {edge_type} |")

        if agent_ir.tools:
            report_lines.extend([
                "",
                "## 工具详情",
                "",
                "| 工具名 | 描述 |",
                "|--------|------|",
            ])
            for tool in agent_ir.tools:
                report_lines.append(f"| {tool.name} | {tool.description} |")

        # 分离代码文件和资源文件
        code_files = []
        resource_files = []
        for f in generated_files:
            if "/resources/" in f or "\\resources\\" in f:
                resource_files.append(f)
            else:
                code_files.append(f)

        report_lines.extend([
            "",
            "## 生成的代码文件",
            "",
        ])
        for f in code_files:
            report_lines.append(f"- `{f}`")

        if resource_files:
            report_lines.extend([
                "",
                "## 复制的资源文件",
                "",
                f"共复制 {len(resource_files)} 个资源文件到 `resources/` 目录：",
                "",
            ])
            # 按目录分组显示
            resource_by_dir: Dict[str, List[str]] = {}
            for f in resource_files:
                # 提取 resources/ 后的相对路径
                if "/resources/" in f:
                    rel_path = f.split("/resources/")[1]
                elif "\\resources\\" in f:
                    rel_path = f.split("\\resources\\")[1]
                else:
                    rel_path = os.path.basename(f)

                dir_name = os.path.dirname(rel_path) or "(根目录)"
                if dir_name not in resource_by_dir:
                    resource_by_dir[dir_name] = []
                resource_by_dir[dir_name].append(os.path.basename(f))

            for dir_name, files in sorted(resource_by_dir.items()):
                if dir_name == "(根目录)":
                    for f in files:
                        report_lines.append(f"- `{f}`")
                else:
                    report_lines.append(f"- `{dir_name}/`")
                    for f in files:
                        report_lines.append(f"  - `{f}`")

        # 框架无关的依赖文件
        if agent_ir.dependency_files:
            report_lines.extend([
                "",
                "## 框架无关的依赖文件",
                "",
                f"自动识别并复制了 {len(agent_ir.dependency_files)} 个框架无关的依赖文件：",
                "",
                "| 源文件 | 目标路径 | 类型 | 导出 |",
                "|--------|----------|------|------|",
            ])
            for dep in agent_ir.dependency_files:
                exports = ", ".join(dep.exports[:3])  # 只显示前3个
                if len(dep.exports) > 3:
                    exports += f" (+{len(dep.exports) - 3} more)"
                report_lines.append(
                    f"| {dep.relative_path} | {dep.target_path} | {dep.file_type} | {exports or '-'} |"
                )

        report_lines.extend([
            "",
            "---",
            "*由 LG2Jiuwen 自动生成*"
        ])

        return "\n".join(report_lines)

    def _gen_imports(self, agent_ir: AgentIR, workflow_ir: WorkflowIR) -> str:
        """生成导入语句"""
        imports = [
            '"""',
            f'{agent_ir.name} - 由 LG2Jiuwen 自动迁移生成',
            '"""',
            '',
            'import os',
            'import asyncio',
            'from typing import Any, Dict, List, Optional',
            '',
            'from openjiuwen.core.workflow import Workflow, Start, End, WorkflowComponent, ComponentExecutable, Input, Output, create_workflow_session',
            'from openjiuwen.core.workflow.components import Session',
            'from openjiuwen.core.context_engine import ModelContext',
        ]

        # 如果有 LLM 调用 (openjiuwen v0.1.4)
        has_llm = any(node.has_llm for node in workflow_ir.nodes)
        if has_llm:
            imports.append('from openjiuwen.core.foundation.llm import Model, ModelClientConfig, ModelRequestConfig')

        # 如果有工具 (openjiuwen v0.1.4)
        if agent_ir.tools:
            imports.append('from openjiuwen.core.foundation.tool import tool')

        # 添加原始代码中的必要导入
        tool_code = "\n".join(t.converted_body for t in agent_ir.tools)
        node_code = "\n".join(n.converted_body for n in workflow_ir.nodes)
        all_code = tool_code + node_code

        # 检查并添加常用依赖
        if "httpx" in all_code:
            imports.insert(4, 'import httpx')

        result = '\n'.join(imports)

        # 默认添加环境变量
        result += "\nos.environ['LLM_SSL_VERIFY'] = 'false'"

        # 添加全局变量
        if agent_ir.global_vars:
            result += '\n\n'
            result += '\n'.join(agent_ir.global_vars)

        return result

    def _escape_description(self, desc: str) -> str:
        """转义描述字符串，处理换行和引号"""
        if not desc:
            return ""
        # 替换换行符为转义序列
        escaped = desc.replace('\\', '\\\\')  # 先转义反斜杠
        escaped = escaped.replace('\n', '\\n')  # 转义换行
        escaped = escaped.replace('\r', '\\r')  # 转义回车
        escaped = escaped.replace('"', '\\"')   # 转义双引号
        return escaped

    def _gen_tool(self, tool: ToolIR) -> str:
        """生成工具函数 (openjiuwen v0.1.4)

        v0.1.4 的 @tool 装饰器自动从函数签名提取参数，
        不需要显式使用 Param 类。
        """
        # 转义描述中的特殊字符
        safe_description = self._escape_description(tool.description)

        # 生成函数参数列表
        func_params = []
        for p in tool.parameters:
            param_name = p["name"]
            param_type = p.get("type", "str")
            func_params.append(f'{param_name}: {param_type}')

        func_params_str = ", ".join(func_params) if func_params else ""

        # openjiuwen v0.1.4: @tool 装饰器自动提取参数
        if func_params_str:
            return f'''@tool(name="{tool.func_name}", description="{safe_description}")
def {tool.func_name}({func_params_str}) -> str:
    """{safe_description}"""
{self._indent(tool.converted_body, 4)}'''
        else:
            return f'''@tool(name="{tool.func_name}", description="{safe_description}")
def {tool.func_name}() -> str:
    """{safe_description}"""
{self._indent(tool.converted_body, 4)}'''

    def _gen_tool_map_and_invoke(self, agent_ir: AgentIR) -> str:
        """生成工具映射和 invoke_tool 函数（单文件模式）"""
        lines = []
        tool_map_name = agent_ir.tool_map_var_name or "tool_map"

        # 生成工具映射
        if agent_ir.tool_related_vars:
            lines.append('# 工具映射')
            for var in agent_ir.tool_related_vars:
                lines.append(var)
        elif agent_ir.tools:
            lines.append('# 工具映射')
            tool_entries = ', '.join(
                f'"{t.name}": {t.func_name}' for t in agent_ir.tools
            )
            lines.append(f'{tool_map_name} = {{{tool_entries}}}')

        # 生成 invoke_tool 函数 (openjiuwen v0.1.4)
        lines.extend([
            '',
            '',
            'async def invoke_tool(tool_name: str, **kwargs) -> str:',
            '    """',
            '    调用工具的辅助函数 (openjiuwen v0.1.4)',
            '',
            '    openJiuwen 的 @tool 装饰器返回 LocalFunction，',
            '    需要通过 await tool.invoke(inputs) 调用。',
            '    """',
            f'    tool_func = {tool_map_name}.get(tool_name)',
            '    if tool_func is None:',
            '        return f"未知工具: {tool_name}"',
            '    return await tool_func.invoke(kwargs)',
        ])

        return '\n'.join(lines)

    def _gen_component(self, node: WorkflowNodeIR, agent_ir: AgentIR) -> str:
        """生成组件类

        数据传递方式：
        1. return 的值自动同步给下游，存储为 {节点名}.{字段名}
        2. 全局状态变量需显式调用 runtime.update_global_state() 更新，
           所有组件都能通过 runtime.get_global_state("key") 访问
        """
        # 生成初始化方法
        init_method = self._gen_init_method(node, agent_ir)

        # 生成输出初始化
        output_init = self._gen_output_init(node.outputs)

        # 生成输出字典（所有输出通过 return 传递给下游）
        outputs_dict = "{" + ", ".join(f'"{o}": {o}' for o in node.outputs) + "}" if node.outputs else "{}"

        # 确定哪些是全局状态变量（初始输入）
        global_state_keys = set(agent_ir.initial_inputs.keys()) if agent_ir.initial_inputs else set()
        global_outputs = [o for o in node.outputs if o in global_state_keys]

        # 处理组件逻辑代码
        body_code = node.converted_body
        body_code = body_code.replace("__COLLECTED_OUTPUTS__", outputs_dict)

        # 后处理：转换未被规则处理的 LLM 调用模式
        body_code = self._postprocess_llm_patterns(body_code)

        # 将全局状态变量的访问从 inputs.get/inputs[] 转换为 runtime.get_global_state()
        body_code = self._convert_global_state_access(body_code, global_state_keys)

        docstring = node.docstring or f"{node.name} 组件"

        # 检查代码是否已经以 return 结尾
        body_lines = [l for l in body_code.strip().split('\n') if l.strip()]
        has_final_return = body_lines and body_lines[-1].strip().startswith('return ')

        # 生成更新全局状态的代码
        if global_outputs:
            global_dict = "{" + ", ".join(f'"{o}": {o}' for o in global_outputs) + "}"
            update_global_state = f"session.update_global_state({global_dict})"
        else:
            update_global_state = ""

        if has_final_return:
            # 在 return 之前插入 update_global_state
            if update_global_state:
                body_code = self._insert_global_state_update(body_code, global_outputs)
            return f'''class {node.class_name}(WorkflowComponent, ComponentExecutable):
    """{docstring}"""

{init_method}

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
{output_init}
        # 组件逻辑（转换来源: {node.conversion_source}）
{self._indent(body_code, 8)}'''
        else:
            ending_code = ""
            if update_global_state:
                ending_code = f"\n        # 更新全局状态\n        {update_global_state}"

            return f'''class {node.class_name}(WorkflowComponent, ComponentExecutable):
    """{docstring}"""

{init_method}

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
{output_init}
        # 组件逻辑（转换来源: {node.conversion_source}）
{self._indent(body_code, 8)}{ending_code}
        return {outputs_dict}'''

    def _gen_init_method(self, node: WorkflowNodeIR, agent_ir: AgentIR) -> str:
        """生成初始化方法 (openjiuwen v0.1.4)"""
        if node.has_llm:
            model_name = agent_ir.llm_config.model_name if agent_ir.llm_config else "gpt-4"
            # 从 agent_ir 获取 API 配置
            api_key = "os.getenv('OPENAI_API_KEY', '')"
            api_base = "os.getenv('OPENAI_API_BASE', '')"
            if agent_ir.llm_config and agent_ir.llm_config.other_params:
                if "api_key" in agent_ir.llm_config.other_params:
                    api_key = f'"{agent_ir.llm_config.other_params["api_key"]}"'
                if "api_base" in agent_ir.llm_config.other_params:
                    api_base = f'"{agent_ir.llm_config.other_params["api_base"]}"'
            # openjiuwen v0.1.4: 使用 Model + ModelClientConfig + ModelRequestConfig
            return f'''    def __init__(self, llm=None):
        if llm:
            self._llm = llm
        else:
            client_config = ModelClientConfig(
                client_id="default_llm",
                client_provider="OpenAI",
                api_key={api_key},
                api_base={api_base},
                verify_ssl=False,  # 禁用 SSL 验证
            )
            model_config = ModelRequestConfig(
                model_name="{model_name}",
                temperature=0.7,
            )
            self._llm = Model(model_client_config=client_config, model_config=model_config)
        self.model_name = "{model_name}"'''
        else:
            return '''    def __init__(self):
        pass'''

    def _gen_output_init(self, outputs: List[str]) -> str:
        """生成输出变量初始化"""
        if not outputs:
            return "        # 无输出变量"

        lines = ["        # 初始化输出变量"]
        for output in outputs:
            lines.append(f"        {output} = None")
        return "\n".join(lines)

    def _gen_workflow_builder(self, workflow_ir: WorkflowIR, agent_ir: AgentIR) -> str:
        """生成工作流构建函数"""
        lines = [
            f'def build_{agent_ir.name.lower()}_workflow() -> Workflow:',
            f'    """构建 {agent_ir.name} 工作流"""',
            '',
            '    workflow = Workflow()',
            '',
            '    # 设置起点',
            '    workflow.set_start_comp("start", Start(), inputs_schema={',
        ]

        # 添加输入 schema - 使用从源代码 invoke() 提取的初始输入
        # 或从入口节点的输入字段推断
        start_input_fields = set()
        if agent_ir.initial_inputs:
            start_input_fields = set(agent_ir.initial_inputs.keys())
        else:
            # 回退：从所有入口节点的输入字段推断
            entry_nodes_set = self._find_entry_nodes(workflow_ir)
            for node in workflow_ir.nodes:
                if node.name in entry_nodes_set:
                    start_input_fields.update(node.inputs)
            # 如果还是空，尝试使用 entry_node
            if not start_input_fields and workflow_ir.entry_node:
                entry_node = workflow_ir.get_node_by_name(workflow_ir.entry_node)
                if entry_node:
                    start_input_fields.update(entry_node.inputs)

        for field_name in sorted(start_input_fields):
            lines.append(f'        "{field_name}": "${{{field_name}}}",')
        lines.append('    })')
        lines.append('')

        # 添加组件
        lines.append('    # 添加组件')
        # 提取初始输入字段集合，用于判断哪些字段应从 start 获取
        initial_fields = set(agent_ir.initial_inputs.keys()) if agent_ir.initial_inputs else set()

        # 如果 initial_fields 为空，从入口节点的输入字段推断
        if not initial_fields:
            entry_nodes_set = self._find_entry_nodes(workflow_ir)
            for node in workflow_ir.nodes:
                if node.name in entry_nodes_set:
                    initial_fields.update(node.inputs)
        # 识别入口节点（有从 start/__start__ 来的边）
        entry_nodes = self._find_entry_nodes(workflow_ir)
        for node in workflow_ir.nodes:
            # 构建输入 schema
            is_entry = node.name in entry_nodes
            inputs_schema = self._build_inputs_schema(node, workflow_ir, initial_fields, is_entry)
            lines.append(f'    workflow.add_workflow_comp(')
            lines.append(f'        "{node.name}",')
            lines.append(f'        {node.class_name}(),')
            lines.append(f'        inputs_schema={{{inputs_schema}}}')
            lines.append('    )')
            lines.append('')

        # 设置终点 - 收集所有节点的输出
        end_inputs_schema = self._build_end_inputs_schema(workflow_ir, agent_ir)
        lines.append('    # 设置终点')
        lines.append(f'    workflow.set_end_comp("end", End(), inputs_schema={{{end_inputs_schema}}})')
        lines.append('')

        # 添加连接
        lines.append('    # 添加连接')

        # 收集所有节点名和它们的出边
        all_node_names = {node.name for node in workflow_ir.nodes}
        nodes_with_outgoing_edges = set()
        entry_nodes_added = set()

        # 处理入口连接
        if workflow_ir.entry_node:
            lines.append(f'    workflow.add_connection("start", "{workflow_ir.entry_node}")')
            entry_nodes_added.add(workflow_ir.entry_node)

        for edge in workflow_ir.edges:
            # 映射 LangGraph 的特殊节点名到 openJiuwen
            source = edge.source
            target = edge.target
            if source == "__start__":
                source = "start"
            if target == "__end__" or target == "END":
                target = "end"

            # 记录有出边的节点
            if source != "start":
                nodes_with_outgoing_edges.add(source)

            # 如果 __start__ / start 边的目标还没添加，添加入口连接
            if edge.source in ("__start__", "start") and edge.target not in entry_nodes_added:
                lines.append(f'    workflow.add_connection("start", "{edge.target}")')
                entry_nodes_added.add(edge.target)
                continue

            if edge.is_conditional:
                # 条件连接 - openJiuwen 只需要源组件ID和路由函数两个参数
                lines.append(f'    workflow.add_conditional_connection("{source}", {edge.router_name})')
            else:
                # 跳过 __start__ 边（已在上面处理）
                if source != "start":
                    lines.append(f'    workflow.add_connection("{source}", "{target}")')

        # 自动为没有出边的节点添加到 end 的连接
        nodes_without_outgoing = all_node_names - nodes_with_outgoing_edges
        for node_name in sorted(nodes_without_outgoing):
            lines.append(f'    workflow.add_connection("{node_name}", "end")')

        lines.append('')
        lines.append('    return workflow')

        return '\n'.join(lines)

    def _build_inputs_schema(
        self,
        node: WorkflowNodeIR,
        workflow_ir: WorkflowIR,
        initial_fields: set = None,
        is_entry_node: bool = False
    ) -> str:
        """构建节点的输入 schema

        Args:
            node: 当前节点
            workflow_ir: 工作流 IR
            initial_fields: 初始输入字段集合（这些字段应优先从 start 获取）
            is_entry_node: 是否为入口节点（有从 start 来的边）

        处理循环工作流的场景：
            对于入口节点（如 call_model），它可能有两个输入源：
            1. 首次执行：从 start 获取输入
            2. 循环执行：从循环节点（如 tools）获取输入

            由于 openJiuwen 的 inputs_schema 在首次执行时需要有效的源，
            入口节点的输入应从 start 获取。
        """
        initial_fields = initial_fields or set()
        schema_parts = []
        for input_field in node.inputs:
            if is_entry_node:
                # 入口节点：优先从 start 获取（解决循环工作流首次执行问题）
                schema_parts.append(f'"{input_field}": "${{start.{input_field}}}"')
            else:
                # 非入口节点：优先从上游节点获取，找不到再回退到 start
                source_node = self._find_source_for_field(input_field, node.name, workflow_ir)
                if source_node:
                    schema_parts.append(f'"{input_field}": "${{{source_node}.{input_field}}}"')
                else:
                    schema_parts.append(f'"{input_field}": "${{start.{input_field}}}"')

        return ", ".join(schema_parts)

    def _find_entry_nodes(self, workflow_ir: WorkflowIR) -> set:
        """找出所有入口节点（有从 start/__start__ 来的边的节点）"""
        entry_nodes = set()
        for edge in workflow_ir.edges:
            if edge.source in ("start", "__start__"):
                entry_nodes.add(edge.target)
        # 也检查 workflow_ir.entry_node
        if workflow_ir.entry_node:
            entry_nodes.add(workflow_ir.entry_node)
        return entry_nodes

    def _build_end_inputs_schema(self, workflow_ir: WorkflowIR, agent_ir: AgentIR) -> str:
        """构建 End 组件的输入 schema，收集所有重要输出"""
        schema_parts = []
        collected_fields = set()

        # 从所有节点的输出中收集字段
        for node in workflow_ir.nodes:
            for output_field in node.outputs:
                if output_field not in collected_fields:
                    collected_fields.add(output_field)
                    schema_parts.append(f'"{output_field}": "${{{node.name}.{output_field}}}"')

        return ", ".join(schema_parts)

    def _find_source_for_field(
        self,
        field: str,
        target_node: str,
        workflow_ir: WorkflowIR
    ) -> Optional[str]:
        """找到字段的来源节点"""
        # 1. 查找直接指向 target_node 的普通边
        for edge in workflow_ir.edges:
            if edge.target == target_node and not edge.is_conditional:
                source_node = workflow_ir.get_node_by_name(edge.source)
                if source_node and field in source_node.outputs:
                    return edge.source

        # 2. 查找条件边，检查其 condition_map 是否包含 target_node
        for edge in workflow_ir.edges:
            if edge.is_conditional and edge.condition_map:
                if target_node in edge.condition_map.values():
                    source_node = workflow_ir.get_node_by_name(edge.source)
                    if source_node and field in source_node.outputs:
                        return edge.source

        # 3. 遍历所有节点，查找输出该字段的节点（作为后备）
        for n in workflow_ir.nodes:
            if n.name != target_node and field in n.outputs:
                return n.name

        return None

    def _gen_main(self, agent_ir: AgentIR) -> str:
        """生成主函数（单文件模式）"""
        # 使用从源代码提取的示例输入
        input_fields = []

        if agent_ir.initial_inputs:
            for field_name, field_value in agent_ir.initial_inputs.items():
                # 优先使用 example_inputs 中的示例值
                if field_name in agent_ir.example_inputs:
                    example_value = agent_ir.example_inputs[field_name]
                    input_fields.append(f'        "{field_name}": {repr(example_value)}')
                elif isinstance(field_value, str) and field_value.startswith("${"):
                    # 变量占位符，没有示例值时使用空值
                    input_fields.append(f'        "{field_name}": ""')
                else:
                    # 直接值
                    input_fields.append(f'        "{field_name}": {repr(field_value)}')
        else:
            # 回退：空输入
            input_fields = ['        # TODO: 添加输入参数']

        inputs_content = ",\n".join(input_fields)

        return f'''async def main():
    """主函数"""
    workflow = build_{agent_ir.name.lower()}_workflow()
    session = create_workflow_session()

    # 示例输入
    inputs = {{
{inputs_content}
    }}

    result = await workflow.invoke(inputs, session)
    print("执行结果:", result)


if __name__ == "__main__":
    asyncio.run(main())'''

    def _indent(self, code: str, spaces: int) -> str:
        """缩进代码，保持相对缩进"""
        if not code:
            return " " * spaces + "pass"

        lines = code.split("\n")

        # 找出非空行的最小缩进
        min_indent = float('inf')
        for line in lines:
            if line.strip():  # 非空行
                leading = len(line) - len(line.lstrip())
                min_indent = min(min_indent, leading)

        if min_indent == float('inf'):
            min_indent = 0

        # 重新缩进
        indented = []
        for line in lines:
            if line.strip():
                # 移除原有的最小缩进，添加目标缩进
                stripped = line[min_indent:] if len(line) >= min_indent else line.lstrip()
                indented.append(" " * spaces + stripped)
            else:
                indented.append("")
        return "\n".join(indented)
