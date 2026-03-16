"""
规则提取器组件

核心组件：提取 LangGraph 结构并转换代码
"""

import ast
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from openjiuwen.core.workflow import WorkflowComponent
from openjiuwen.core.workflow import ComponentExecutable, Input, Output
from openjiuwen.core.workflow.components import Session
from openjiuwen.core.context_engine import ModelContext

from ..workflow.state import (
    PendingType,
    PendingItem,
    ConvertedNode,
    ExtractionResult,
    StateField,
    EdgeInfo,
    ToolInfo,
    LLMConfig,
    NodeReference,
    RouterReference,
    HelperFunction,
    DependencyFile,
)
from ..rules.base import RuleChain, ConversionResult, PassthroughRule
from .dependency_analyzer import DependencyAnalyzer, DependencyGraph


class RuleExtractorComp(WorkflowComponent, ComponentExecutable):
    """
    规则提取器组件

    功能：
    1. 提取 LangGraph 结构（状态、节点、边、工具）
    2. 尝试用规则转换函数体
    3. 无法处理的生成 pending_item
    """

    def __init__(self):
        # 延迟导入规则，避免循环依赖
        self._rule_chain: Optional[RuleChain] = None
        self._tool_call_rule: Optional["ToolCallRule"] = None

    def _get_rule_chain(self) -> RuleChain:
        """获取规则链"""
        if self._rule_chain is None:
            from ..rules.state_rules import (
                StateAccessRule, StateAssignRule,
                StateConstructorRule, StateAnnotatedAssignRule
            )
            from ..rules.llm_rules import LLMInvokeRule
            from ..rules.tool_rules import ToolCallRule, ToolMapCallRule
            from ..rules.edge_rules import ReturnRule
            from ..rules.chain_call_rules import ChainCallRule, RuntimeContextRule, ConfigAccessRule

            self._tool_call_rule = ToolCallRule()
            self._rule_chain = RuleChain([
                # Phase 2 新规则
                RuntimeContextRule(),   # runtime.context.xxx → self.xxx
                ConfigAccessRule(),     # config.get() → self.config[]
                ChainCallRule(),        # xxx.invoke() → invoke_tool()
                # 状态相关规则
                StateAnnotatedAssignRule(),  # var: State = ... → var = ...
                StateConstructorRule(),      # State(...) → {...}
                StateAccessRule(),           # state["x"], state.x → inputs[...]
                StateAssignRule(),           # state["x"] = v → x = v
                # LLM 和工具规则
                LLMInvokeRule(),
                self._tool_call_rule,
                ToolMapCallRule(),  # 处理 tool_map[key].run() 模式
                ReturnRule(),
                PassthroughRule(),  # fallback: 保持原样
            ])
        return self._rule_chain

    def _update_tool_names(self, tool_names: List[str]):
        """更新工具名列表到 ToolCallRule"""
        # 确保规则链已初始化
        self._get_rule_chain()
        if self._tool_call_rule is not None:
            self._tool_call_rule.set_tool_names(tool_names)

    def _unwrap_value(self, value):
        """解包可能被 openJiuwen 包装的值"""
        if isinstance(value, dict) and "" in value and len(value) == 1:
            return value[""]
        return value

    def _decode_path(self, path: str) -> str:
        """解码文件路径"""
        return path.replace("__DOT__", ".")

    async def invoke(
        self,
        inputs: Input,
        session: Session,
        context: ModelContext
    ) -> Output:
        # 从 inputs 获取并解包
        ast_map_raw = self._unwrap_value(inputs.get("ast_map", {}))
        dependency_order_raw = self._unwrap_value(inputs.get("dependency_order", []))

        # 解码文件路径
        ast_map: Dict[str, ast.AST] = {}
        if isinstance(ast_map_raw, dict):
            for encoded_path, tree in ast_map_raw.items():
                decoded_path = self._decode_path(encoded_path)
                ast_map[decoded_path] = tree

        dependency_order: List[str] = []
        if isinstance(dependency_order_raw, list):
            dependency_order = [self._decode_path(p) for p in dependency_order_raw]

        # 验证数据类型
        if not isinstance(ast_map, dict):
            raise TypeError(f"ast_map 应为 dict，实际为 {type(ast_map)}")

        result = ExtractionResult()

        # 第一遍：收集所有文件中的信息
        global_func_to_node: Dict[str, str] = {}
        global_func_defs: Dict[str, ast.FunctionDef] = {}
        global_class_defs: Dict[str, ast.ClassDef] = {}  # 类定义
        global_instance_map: Dict[str, str] = {}  # 实例变量 -> 类名
        global_node_refs: Dict[str, NodeReference] = {}  # 完整节点引用
        file_imports: Dict[str, List[str]] = {}  # 文件 -> import 语句列表
        class_to_file: Dict[str, str] = {}  # 类名 -> 文件路径
        func_to_file: Dict[str, str] = {}  # 函数名 -> 文件路径

        for file_path in dependency_order:
            if file_path not in ast_map:
                continue
            tree = ast_map[file_path]

            # 收集节点引用（add_node 调用）- 旧接口兼容
            func_to_node = self._find_node_references(tree)
            global_func_to_node.update(func_to_node)

            # 收集完整节点引用
            node_refs = self._find_node_references_full(tree)
            global_node_refs.update(node_refs)

            # 收集文件的 import 语句
            imports = self._collect_file_imports(tree)
            file_imports[file_path] = imports

            # 收集所有函数定义（用于跨文件查找路由函数）
            for node in ast.walk(tree):
                # 同时支持普通函数和异步函数
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    global_func_defs[node.name] = node
                    func_to_file[node.name] = file_path
                # 收集类定义
                elif isinstance(node, ast.ClassDef):
                    global_class_defs[node.name] = node
                    class_to_file[node.name] = file_path

            # 收集实例变量映射: nodes = Nodes() -> {"nodes": "Nodes"}
            self._collect_instance_map(tree, global_instance_map)

        # 第二遍：按依赖顺序处理文件（提取基础信息）
        for file_path in dependency_order:
            if file_path not in ast_map:
                continue
            tree = ast_map[file_path]

            # 1. 提取导入语句和全局变量
            self._extract_imports_and_globals(tree, result)

            # 2. 提取状态类
            self._extract_states(tree, result)

            # 3. 提取 LLM 配置
            self._extract_llm_configs(tree, result)

            # 4. 提取工具（使用全局函数定义映射支持跨文件查找）
            self._extract_tools(tree, result, file_path, global_func_defs)

            # 5. 提取初始输入（从 invoke() 调用）
            self._extract_initial_inputs(tree, result)

        # 更新工具名列表到规则链
        tool_names = [t.name for t in result.tools]
        self._update_tool_names(tool_names)

        # 第三遍：提取节点和边（只执行一次，避免重复）
        # 使用第一个包含 add_node 调用的文件作为主文件
        main_file = dependency_order[0] if dependency_order else ""
        for file_path in dependency_order:
            if file_path in ast_map:
                tree = ast_map[file_path]
                # 检查是否包含 add_node 调用
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                        if node.func.attr == "add_node":
                            main_file = file_path
                            break

        # 提取并转换节点（只执行一次）
        self._extract_and_convert_nodes_full(
            ast_map.get(main_file, ast.Module(body=[])), result, main_file,
            global_node_refs, global_func_defs, global_class_defs, global_instance_map,
            file_imports, class_to_file, func_to_file
        )

        # 提取边（处理所有包含边定义的文件）
        # 注意：某些项目可能有多个文件包含边定义（如主 agent 和 infrastructure 文件）
        # 我们需要处理所有文件，因为有些文件的边可能因使用变量而被过滤掉
        for file_path in dependency_order:
            if file_path in ast_map:
                tree = ast_map[file_path]
                # 检查是否包含 add_edge 或 add_conditional_edges 调用
                has_edges = False
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                        if node.func.attr in ("add_edge", "add_conditional_edges"):
                            has_edges = True
                            break
                if has_edges:
                    edges_before = len(result.edges)
                    self._extract_edges_full(
                        tree, result, global_func_defs, global_class_defs, global_instance_map
                    )
                    # 如果这个文件成功提取了边，记录日志
                    edges_added = len(result.edges) - edges_before
                    if edges_added > 0:
                        # 继续处理其他文件，收集所有有效边
                        pass

        # 7.5. 回退：如果没有从 invoke/ainvoke 提取到初始输入，从 State 类字段推导
        if not result.initial_inputs and result.states:
            self._derive_inputs_from_state(result)

        # 8. 分类全局变量：识别工具相关的变量
        self._classify_global_vars(result)

        # 9. 识别框架无关的依赖文件
        self._collect_dependency_files(
            result, dependency_order, ast_map, main_file,
            inputs.get("project_root", "")
        )

        return {"extraction_result": result}

    def _classify_global_vars(self, result: ExtractionResult):
        """分类全局变量，将工具相关的变量移到 tool_related_vars"""
        # 收集工具函数名
        tool_func_names = set()
        for tool in result.tools:
            tool_func_names.add(tool.name)
            tool_func_names.add(tool.name.lower())
            if tool.func_name:
                tool_func_names.add(tool.func_name)

        # 需要排除的模式（LangGraph 特有，不需要迁移）
        exclude_patterns = [
            '.compile()',
            'graph.compile',
            'StateGraph(',
        ]

        new_global_vars = []
        for var in result.global_vars:
            # 检查是否需要完全排除
            should_exclude = any(pattern in var for pattern in exclude_patterns)
            if should_exclude:
                continue

            # 检查是否引用了工具函数
            is_tool_related = False
            for func_name in tool_func_names:
                # 检查变量值中是否引用了工具函数名
                if f': {func_name}' in var or f':{func_name}' in var or f'= {func_name}' in var:
                    is_tool_related = True
                    break

            if is_tool_related:
                result.tool_related_vars.append(var)
                # 提取工具映射变量名（从 "var_name = {...}" 中提取 var_name）
                if result.tool_map_var_name is None:
                    var_name = self._extract_var_name(var)
                    if var_name:
                        result.tool_map_var_name = var_name
            else:
                new_global_vars.append(var)

        result.global_vars = new_global_vars

    def _extract_var_name(self, var_def: str) -> Optional[str]:
        """从变量定义中提取变量名（如从 'tool_map = {...}' 中提取 'tool_map'）"""
        if '=' in var_def:
            # 取等号左边部分并去除空格
            left_part = var_def.split('=')[0].strip()
            # 验证是有效的变量名（不包含特殊字符）
            if left_part.isidentifier():
                return left_part
        return None

    def _extract_initial_inputs(self, tree: ast.AST, result: ExtractionResult):
        """
        提取初始输入（从 app.invoke()/ainvoke() 或 graph.invoke()/ainvoke() 调用）

        分析源代码中的 invoke/ainvoke 调用，提取初始输入字段
        例如: app.invoke({"input": input_text, "is_end": False, "loop_count": 0})
        例如: graph.ainvoke({"changeme": "some_val"})

        同时提取 main 函数中的示例输入值
        例如: input_text = "100加200等于多少？"
        """
        # 收集 main 块中的变量赋值（示例值）
        main_vars = {}
        self._extract_main_example_vars(tree, main_vars)

        # 也收集 await 表达式前的变量赋值（测试文件中常见）
        self._extract_function_local_vars(tree, main_vars)

        for node in ast.walk(tree):
            # 查找 invoke/ainvoke 调用
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and node.func.attr in ("invoke", "ainvoke"):
                    # 检查调用对象是否为已知的图变量
                    if isinstance(node.func.value, ast.Name):
                        var_name = node.func.value.id
                        if var_name in ("app", "graph", "workflow", "agent"):
                            # 提取第一个参数（应该是输入字典）
                            if node.args:
                                self._extract_dict_inputs(node.args[0], result, main_vars)

    def _extract_main_example_vars(self, tree: ast.AST, main_vars: Dict[str, Any]):
        """提取 main 块中的变量赋值作为示例值"""
        for node in ast.walk(tree):
            # 查找 if __name__ == "__main__": 块
            if isinstance(node, ast.If):
                # 检查是否为 if __name__ == "__main__":
                if self._is_main_check(node.test):
                    # 遍历 main 块中的语句
                    for stmt in node.body:
                        if isinstance(stmt, ast.Assign):
                            # 简单赋值: input_text = "..."
                            for target in stmt.targets:
                                if isinstance(target, ast.Name):
                                    value = self._extract_value(stmt.value)
                                    main_vars[target.id] = value

    def _extract_function_local_vars(self, tree: ast.AST, main_vars: Dict[str, Any]):
        """提取函数内部的变量赋值作为示例值（用于测试文件等场景）"""
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for stmt in node.body:
                    if isinstance(stmt, ast.Assign):
                        for target in stmt.targets:
                            if isinstance(target, ast.Name):
                                value = self._extract_value(stmt.value)
                                # 只添加不冲突的变量（main 块优先）
                                if target.id not in main_vars:
                                    main_vars[target.id] = value

    def _derive_inputs_from_state(self, result: ExtractionResult):
        """
        从 State 类字段推导初始输入（回退方案）

        当无法从 invoke()/ainvoke() 调用中提取输入时，
        使用 State 类的字段定义和默认值作为初始输入。
        """
        default_values = {
            "str": '""',
            "int": "0",
            "float": "0.0",
            "bool": "False",
            "list": "[]",
            "dict": "{}",
            "List": "[]",
            "Dict": "{}",
            "Optional": "None",
            "Sequence": "[]",
        }

        for field in result.states:
            # 使用字段的默认值（如果有）
            if field.default is not None:
                try:
                    # 尝试 eval 默认值
                    val = eval(field.default, {"__builtins__": {}}, {"True": True, "False": False, "None": None})
                    result.initial_inputs[field.name] = val
                    result.example_inputs[field.name] = val
                except Exception:
                    result.initial_inputs[field.name] = field.default
                    result.example_inputs[field.name] = field.default
            else:
                # 根据类型提供合理的默认值
                type_hint = field.type_hint or "Any"
                base_type = type_hint.split("[")[0].strip()
                if base_type in default_values:
                    try:
                        val = eval(default_values[base_type], {"__builtins__": {}}, {"True": True, "False": False, "None": None})
                        result.initial_inputs[field.name] = val
                        result.example_inputs[field.name] = val
                    except Exception:
                        result.initial_inputs[field.name] = ""
                        result.example_inputs[field.name] = ""
                else:
                    result.initial_inputs[field.name] = ""
                    result.example_inputs[field.name] = ""

    def _is_main_check(self, test: ast.AST) -> bool:
        """检查是否为 if __name__ == "__main__" 条件"""
        if isinstance(test, ast.Compare):
            if isinstance(test.left, ast.Name) and test.left.id == "__name__":
                if test.ops and isinstance(test.ops[0], ast.Eq):
                    if test.comparators and isinstance(test.comparators[0], ast.Constant):
                        return test.comparators[0].value == "__main__"
        return False

    def _extract_dict_inputs(
        self, node: ast.AST, result: ExtractionResult, main_vars: Optional[Dict[str, Any]] = None
    ):
        """从字典节点提取输入字段"""
        main_vars = main_vars or {}

        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if key is not None and isinstance(key, ast.Constant):
                    field_name = key.value
                    # 提取值（尝试解析为 Python 值）
                    field_value = self._extract_value(value)
                    result.initial_inputs[field_name] = field_value

                    # 如果是变量引用，尝试从 main_vars 获取示例值
                    if isinstance(field_value, str) and field_value.startswith("${"):
                        var_name = field_value[2:-1]  # 去掉 ${ 和 }
                        if var_name in main_vars:
                            result.example_inputs[field_name] = main_vars[var_name]
                    elif not isinstance(field_value, str) or not field_value.startswith("${"):
                        # 直接值也作为示例
                        result.example_inputs[field_name] = field_value

    def _extract_value(self, node: ast.AST) -> Any:
        """从 AST 节点提取值"""
        if isinstance(node, ast.Constant):
            return node.value
        elif isinstance(node, ast.Name):
            # 变量引用，返回占位符
            if node.id in ("True", "False"):
                return node.id == "True"
            elif node.id == "None":
                return None
            else:
                return f"${{{node.id}}}"  # 变量占位符
        elif isinstance(node, ast.List):
            return [self._extract_value(elt) for elt in node.elts]
        elif isinstance(node, ast.Dict):
            return {
                self._extract_value(k): self._extract_value(v)
                for k, v in zip(node.keys, node.values)
                if k is not None
            }
        else:
            # 回退：返回代码字符串
            return ast.unparse(node)

    def _collect_file_imports(self, tree: ast.AST) -> List[str]:
        """收集文件的 import 语句"""
        imports = []
        for node in ast.iter_child_nodes(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                try:
                    imports.append(ast.unparse(node))
                except:
                    pass
        return imports

    def _extract_class_init_code(
        self,
        class_name: str,
        class_defs: Dict[str, ast.ClassDef]
    ) -> Optional[str]:
        """提取类的 __init__ 方法中的 self.xxx = yyy 语句"""
        if class_name not in class_defs:
            return None

        class_node = class_defs[class_name]
        for item in class_node.body:
            if isinstance(item, ast.FunctionDef) and item.name == "__init__":
                init_lines = []
                for stmt in item.body:
                    if isinstance(stmt, ast.Assign):
                        for target in stmt.targets:
                            if (isinstance(target, ast.Attribute) and
                                isinstance(target.value, ast.Name) and
                                target.value.id == "self"):
                                try:
                                    init_lines.append(ast.unparse(stmt))
                                except:
                                    pass
                return "\n".join(init_lines) if init_lines else None
        return None

    def _extract_imports_and_globals(self, tree: ast.AST, result: ExtractionResult):
        """提取导入语句和全局变量（去重）"""
        # 使用集合追踪已添加的 import 和变量名
        seen_imports: Set[str] = set()
        seen_var_names: Set[str] = set()

        for node in ast.iter_child_nodes(tree):
            # 提取 import 语句（去重）
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                import_str = ast.unparse(node)
                if import_str not in seen_imports:
                    seen_imports.add(import_str)
                    result.imports.append(import_str)

            # 提取全局变量赋值（排除函数、类定义等，去重）
            elif isinstance(node, ast.Assign):
                # 检查是否是简单的全局变量赋值（如 API_KEY = "xxx"）
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        var_name = target.id
                        # 排除已知的特殊变量
                        if var_name not in ("workflow", "graph", "llm", "model", "__all__"):
                            # 去重：同名变量只保留第一个
                            if var_name not in seen_var_names:
                                seen_var_names.add(var_name)
                                result.global_vars.append(ast.unparse(node))

    def _extract_states(self, tree: ast.AST, result: ExtractionResult):
        """提取状态类定义（支持 TypedDict 和 @dataclass）"""
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                is_state = False
                # 检查是否为 TypedDict 子类
                if self._is_typed_dict(node):
                    is_state = True
                # 检查是否为 @dataclass 且名称包含 State/Input
                elif self._is_dataclass_state(node):
                    is_state = True

                if is_state:
                    # 只设置 state_class_name 一次（优先主 State 类）
                    if result.state_class_name is None or node.name == "State":
                        result.state_class_name = node.name
                    for item in node.body:
                        if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                            field_name = item.target.id
                            # 跳过已添加的字段（从父类继承的）
                            if any(s.name == field_name for s in result.states):
                                continue
                            field = StateField(
                                name=field_name,
                                type_hint=ast.unparse(item.annotation) if item.annotation else "Any",
                                default=ast.unparse(item.value) if item.value else None
                            )
                            result.states.append(field)

    def _is_typed_dict(self, node: ast.ClassDef) -> bool:
        """检查是否为 TypedDict"""
        for base in node.bases:
            if isinstance(base, ast.Name) and base.id == "TypedDict":
                return True
            if isinstance(base, ast.Attribute) and base.attr == "TypedDict":
                return True
        return False

    def _is_dataclass_state(self, node: ast.ClassDef) -> bool:
        """检查是否为 @dataclass 状态类（名称包含 State 或 Input）"""
        # 检查类名是否表示状态类
        state_names = ("State", "InputState", "AgentState", "GraphState")
        if node.name not in state_names and not node.name.endswith("State"):
            return False
        # 检查是否有 @dataclass 装饰器
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Name) and decorator.id == "dataclass":
                return True
            if isinstance(decorator, ast.Call):
                if isinstance(decorator.func, ast.Name) and decorator.func.id == "dataclass":
                    return True
        return False

    def _extract_llm_configs(self, tree: ast.AST, result: ExtractionResult):
        """提取 LLM 配置"""
        # 先收集全局变量赋值（用于解析变量引用）
        global_vars_map = self._collect_global_vars_map(tree)

        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                if self._is_llm_creation(node.value):
                    config = self._parse_llm_config(node, global_vars_map)
                    if config:
                        result.llm_configs.append(config)

    def _collect_global_vars_map(self, tree: ast.AST) -> Dict[str, Any]:
        """收集全局变量映射 {变量名: 值}"""
        global_vars_map = {}
        for node in ast.iter_child_nodes(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        # 只处理简单的常量赋值
                        if isinstance(node.value, ast.Constant):
                            global_vars_map[target.id] = node.value.value
        return global_vars_map

    def _is_llm_creation(self, node: ast.AST) -> bool:
        """检查是否为 LLM 创建"""
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name):
                return func.id in ("ChatOpenAI", "ChatAnthropic", "ChatModel")
            if isinstance(func, ast.Attribute):
                return func.attr in ("ChatOpenAI", "ChatAnthropic", "ChatModel")
        return False

    def _parse_llm_config(
        self, node: ast.Assign, global_vars_map: Optional[Dict[str, Any]] = None
    ) -> Optional[LLMConfig]:
        """解析 LLM 配置

        Args:
            node: LLM 赋值语句节点
            global_vars_map: 全局变量映射 {变量名: 值}，用于解析变量引用
        """
        if not node.targets:
            return None

        global_vars_map = global_vars_map or {}

        var_name = ""
        if isinstance(node.targets[0], ast.Name):
            var_name = node.targets[0].id

        call = node.value
        if not isinstance(call, ast.Call):
            return None

        model_class = ""
        if isinstance(call.func, ast.Name):
            model_class = call.func.id
        elif isinstance(call.func, ast.Attribute):
            model_class = call.func.attr

        config = LLMConfig(var_name=var_name, model_class=model_class)

        # 解析参数（支持字符串字面量和变量引用）
        for keyword in call.keywords:
            value = self._resolve_value(keyword.value, global_vars_map)

            if keyword.arg == "model" or keyword.arg == "model_name":
                if value is not None:
                    config.model_name = value
            elif keyword.arg == "temperature":
                if value is not None:
                    config.temperature = value
            elif keyword.arg in ("openai_api_key", "api_key"):
                if value is not None:
                    config.other_params["api_key"] = value
            elif keyword.arg in ("openai_api_base", "api_base", "base_url"):
                if value is not None:
                    config.other_params["api_base"] = value

        return config

    def _resolve_value(
        self, node: ast.AST, global_vars_map: Dict[str, Any]
    ) -> Optional[Any]:
        """解析 AST 节点的值（支持字面量和变量引用）"""
        # 字符串/数字字面量
        if isinstance(node, ast.Constant):
            return node.value
        # 变量引用 -> 从全局变量映射中查找
        if isinstance(node, ast.Name):
            return global_vars_map.get(node.id)
        return None

    def _extract_tools(
        self,
        tree: ast.AST,
        result: ExtractionResult,
        file_path: str,
        global_func_defs: Optional[Dict[str, ast.FunctionDef]] = None
    ):
        """提取工具函数"""
        # 使用全局函数定义（支持跨文件查找）或仅当前文件
        func_defs = global_func_defs or {}

        # 当前文件的函数定义也加入（确保本地优先）
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                func_defs[node.name] = node

        for node in ast.walk(tree):
            # 方式1: @tool 装饰器
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if self._has_tool_decorator(node):
                    tool_info = ToolInfo(
                        name=node.name,
                        original_code=ast.unparse(node),
                        description=ast.get_docstring(node) or "",
                        parameters=self._extract_parameters(node)
                    )
                    result.tools.append(tool_info)

            # 方式2: Tool(name=..., func=..., description=...) 类实例化
            # 匹配: tools = [Tool(...), Tool(...)] 或 tool = Tool(...)
            elif isinstance(node, ast.Assign):
                self._extract_tools_from_assignment(node, func_defs, result)

    def _extract_tools_from_assignment(
        self,
        node: ast.Assign,
        func_defs: Dict[str, ast.FunctionDef],
        result: ExtractionResult
    ):
        """从赋值语句中提取 Tool() 类创建的工具"""
        # 处理列表: tools = [Tool(...), Tool(...)]
        if isinstance(node.value, ast.List):
            for elt in node.value.elts:
                self._extract_tool_from_call(elt, func_defs, result)
        # 处理单个: tool = Tool(...)
        elif isinstance(node.value, ast.Call):
            self._extract_tool_from_call(node.value, func_defs, result)

    def _extract_tool_from_call(
        self,
        node: ast.AST,
        func_defs: Dict[str, ast.FunctionDef],
        result: ExtractionResult
    ):
        """从 Tool() 调用中提取工具信息"""
        if not isinstance(node, ast.Call):
            return

        # 检查是否是 Tool(...) 调用
        func_name = None
        if isinstance(node.func, ast.Name):
            func_name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            func_name = node.func.attr

        if func_name != "Tool":
            return

        # 提取参数
        tool_name = None
        tool_func = None
        tool_desc = ""

        for keyword in node.keywords:
            if keyword.arg == "name":
                if isinstance(keyword.value, ast.Constant):
                    tool_name = keyword.value.value
            elif keyword.arg == "func":
                if isinstance(keyword.value, ast.Name):
                    tool_func = keyword.value.id
            elif keyword.arg == "description":
                if isinstance(keyword.value, ast.Constant):
                    tool_desc = keyword.value.value

        if tool_name and tool_func:
            # 查找对应的函数定义
            func_def = func_defs.get(tool_func)
            original_code = ast.unparse(func_def) if func_def else ""
            parameters = self._extract_parameters(func_def) if func_def else []

            # 避免重复添加
            existing_names = {t.name for t in result.tools}
            if tool_name not in existing_names:
                tool_info = ToolInfo(
                    name=tool_name,
                    func_name=tool_func,
                    original_code=original_code,
                    description=tool_desc,
                    parameters=parameters
                )
                result.tools.append(tool_info)

    def _has_tool_decorator(self, node: ast.FunctionDef) -> bool:
        """检查是否有 @tool 装饰器"""
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Name) and decorator.id == "tool":
                return True
            if isinstance(decorator, ast.Call):
                if isinstance(decorator.func, ast.Name) and decorator.func.id == "tool":
                    return True
        return False

    def _extract_parameters(self, node: ast.FunctionDef) -> List[Dict[str, Any]]:
        """提取函数参数"""
        params = []
        for arg in node.args.args:
            param = {
                "name": arg.arg,
                "type": ast.unparse(arg.annotation) if arg.annotation else "Any"
            }
            params.append(param)
        return params

    def _extract_and_convert_nodes(
        self,
        tree: ast.AST,
        result: ExtractionResult,
        file_path: str
    ):
        """提取并转换节点函数（单文件模式）"""
        func_to_node = self._find_node_references(tree)
        self._extract_and_convert_nodes_with_mapping(tree, result, file_path, func_to_node)

    def _extract_and_convert_nodes_with_mapping(
        self,
        tree: ast.AST,
        result: ExtractionResult,
        file_path: str,
        func_to_node: Dict[str, str]
    ):
        """提取并转换节点函数（使用外部提供的映射）"""
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name in func_to_node:
                    # 使用 add_node 中定义的节点名，而不是函数名
                    actual_node_name = func_to_node[node.name]

                    # 尝试规则转换
                    conversion = self._try_convert_body(node, result)

                    if conversion.success:
                        # 规则转换成功
                        result.nodes.append(ConvertedNode(
                            name=actual_node_name,  # 使用节点名
                            original_code=ast.unparse(node),
                            converted_body=conversion.code,
                            inputs=conversion.inputs,
                            outputs=conversion.outputs,
                            conversion_source="rule",
                            docstring=ast.get_docstring(node)
                        ))
                        result.rule_count += 1
                    else:
                        # 生成 pending_item
                        result.pending_items.append(PendingItem(
                            id=f"{file_path}:{actual_node_name}",
                            pending_type=PendingType.NODE_BODY,
                            source_code=ast.unparse(node),
                            context={
                                "state_fields": [s.name for s in result.states],
                                "available_tools": [t.name for t in result.tools],
                                "failed_lines": conversion.failed_lines
                            },
                            question=self._build_question(node, conversion.failed_lines),
                            location=f"{file_path}:{node.lineno}"
                        ))

    def _find_node_references(self, tree: ast.AST) -> Dict[str, str]:
        """找出所有被 add_node 引用的函数名，返回 {函数名: 节点名} 映射（兼容旧接口）"""
        func_to_node: Dict[str, str] = {}
        node_refs = self._find_node_references_full(tree)
        for node_name, ref in node_refs.items():
            if ref.ref_type == "function":
                func_to_node[ref.func_name] = node_name
        return func_to_node

    def _find_node_references_full(self, tree: ast.AST) -> Dict[str, NodeReference]:
        """
        找出所有被 add_node 引用的函数，返回 {节点名: NodeReference} 映射

        支持的模式：
        - add_node(function_name)                   -> function (节点名=函数名)
        - add_node(obj.method)                      -> method (节点名=方法名)
        - add_node("name", function_name)           -> function
        - add_node("name", obj.method)              -> method
        - add_node("name", Class.static_method)     -> method (后续判断)
        - add_node("name", lambda s: ...)           -> lambda
        - add_node("name", partial(f, x))           -> call
        """
        node_refs: Dict[str, NodeReference] = {}

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                # 匹配 workflow.add_node("name", func) 或 graph.add_node("name", func)
                if isinstance(node.func, ast.Attribute) and node.func.attr == "add_node":
                    if len(node.args) == 1:
                        # 单参数模式: add_node(func) - 使用函数名作为节点名
                        func_arg = node.args[0]
                        ref = self._parse_func_reference(func_arg)
                        if ref:
                            # 从引用中提取节点名
                            node_name = ref.func_name
                            if node_name:
                                node_refs[node_name] = ref
                    elif len(node.args) >= 2:
                        # 双参数模式: add_node("name", func)
                        # 第一个参数是节点名
                        node_name = self._extract_string_value(node.args[0])
                        if not node_name:
                            continue

                        # 第二个参数是函数引用
                        func_arg = node.args[1]
                        ref = self._parse_func_reference(func_arg)
                        if ref:
                            node_refs[node_name] = ref

        return node_refs

    def _parse_func_reference(self, node: ast.AST) -> Optional[NodeReference]:
        """解析函数引用的各种形式"""

        # 1. 简单函数名: my_function
        if isinstance(node, ast.Name):
            return NodeReference(
                ref_type="function",
                func_name=node.id
            )

        # 2. 属性访问: obj.method 或 Class.static_method
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name):
                return NodeReference(
                    ref_type="method",
                    func_name=node.attr,
                    instance_var=node.value.id,
                    original_ast=node
                )

        # 3. Lambda: lambda state: ...
        if isinstance(node, ast.Lambda):
            return NodeReference(
                ref_type="lambda",
                func_name=f"_lambda_{id(node) % 10000}",  # 生成唯一名称
                lambda_code=ast.unparse(node),
                original_ast=node
            )

        # 4. 函数调用: partial(func, arg)、create_node() 或 ClassName(args)
        if isinstance(node, ast.Call):
            # 检查是否是类实例化 ClassName(args)
            class_name = None
            if isinstance(node.func, ast.Name):
                # 可能是类实例化，如 Assistant(runnable)
                class_name = node.func.id

            # 检查是否是 LangGraph 预构建组件
            prebuilt_components = {"ToolNode", "create_tool_node_with_fallback"}
            if class_name in prebuilt_components:
                return NodeReference(
                    ref_type="prebuilt",
                    func_name=class_name,
                    class_name=class_name,
                    call_code=ast.unparse(node),
                    original_ast=node
                )

            return NodeReference(
                ref_type="call",
                func_name=class_name or f"_call_{id(node) % 10000}",
                class_name=class_name,  # 保存类名以便后续解析 __call__ 方法
                call_code=ast.unparse(node),
                original_ast=node
            )

        return None

    def _extract_string_value(self, node: ast.AST) -> Optional[str]:
        """从 AST 节点提取字符串值"""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Str):
            return node.s
        return None

    def _collect_instance_map(self, tree: ast.AST, instance_map: Dict[str, str]):
        """
        收集实例变量到类名的映射

        例如: nodes = Nodes() -> {"nodes": "Nodes"}
        """
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                # 检查是否是类实例化: var = ClassName()
                if isinstance(node.value, ast.Call):
                    class_name = None
                    if isinstance(node.value.func, ast.Name):
                        class_name = node.value.func.id
                    elif isinstance(node.value.func, ast.Attribute):
                        class_name = node.value.func.attr

                    if class_name:
                        for target in node.targets:
                            if isinstance(target, ast.Name):
                                instance_map[target.id] = class_name

    def _extract_and_convert_nodes_full(
        self,
        tree: ast.AST,
        result: ExtractionResult,
        file_path: str,
        node_refs: Dict[str, NodeReference],
        func_defs: Dict[str, ast.FunctionDef],
        class_defs: Dict[str, ast.ClassDef],
        instance_map: Dict[str, str],
        file_imports: Dict[str, List[str]] = None,
        class_to_file: Dict[str, str] = None,
        func_to_file: Dict[str, str] = None
    ):
        """
        提取并转换节点函数（支持所有引用类型）

        Args:
            tree: 当前文件的 AST
            result: 提取结果
            file_path: 文件路径
            node_refs: 节点引用映射 {节点名: NodeReference}
            func_defs: 全局函数定义映射
            class_defs: 全局类定义映射
            instance_map: 实例变量到类名的映射
            file_imports: 文件 -> import 语句列表
            class_to_file: 类名 -> 文件路径
            func_to_file: 函数名 -> 文件路径
        """
        file_imports = file_imports or {}
        class_to_file = class_to_file or {}
        func_to_file = func_to_file or {}

        # 保存节点引用到结果中
        result.node_references.update(node_refs)

        for node_name, ref in node_refs.items():
            func_def = None
            source_code = ""
            source_imports = []
            init_code = None

            if ref.ref_type == "function":
                # 简单函数引用
                if ref.func_name in func_defs:
                    func_def = func_defs[ref.func_name]
                    source_code = ast.unparse(func_def)
                    # 获取函数所在文件的 imports
                    if ref.func_name in func_to_file:
                        source_file = func_to_file[ref.func_name]
                        source_imports = file_imports.get(source_file, [])
                else:
                    # 函数未在本地定义，可能是 import 的
                    # 生成包装组件调用该函数
                    wrapper_code = self._generate_imported_func_wrapper(
                        ref.func_name, node_name, file_imports.get(file_path, [])
                    )
                    if wrapper_code:
                        result.nodes.append(ConvertedNode(
                            name=node_name,
                            original_code=f"# Imported: {ref.func_name}",
                            converted_body=wrapper_code,
                            inputs=["state"],
                            outputs=["result"],
                            conversion_source="rule",
                            docstring=f"包装导入的函数 {ref.func_name}",
                            source_imports=file_imports.get(file_path, [])
                        ))
                        result.rule_count += 1
                        continue

            elif ref.ref_type == "method":
                # 方法引用: obj.method 或 Class.static_method
                func_def = self._resolve_method_reference(
                    ref, func_defs, class_defs, instance_map
                )
                if func_def:
                    source_code = ast.unparse(func_def)
                    # 获取类所在文件的 imports 和 __init__ 代码
                    class_name = ref.class_name or instance_map.get(ref.instance_var)
                    if class_name:
                        if class_name in class_to_file:
                            source_file = class_to_file[class_name]
                            source_imports = file_imports.get(source_file, [])
                        # 获取类的 __init__ 代码
                        init_code = self._extract_class_init_code(class_name, class_defs)
                else:
                    # 方法未在本地定义，可能是导入的类的方法
                    # 生成包装组件调用该方法
                    wrapper_code = self._generate_imported_method_wrapper(
                        ref.instance_var, ref.func_name, node_name,
                        file_imports.get(file_path, [])
                    )
                    if wrapper_code:
                        result.nodes.append(ConvertedNode(
                            name=node_name,
                            original_code=f"# Imported: {ref.instance_var}.{ref.func_name}",
                            converted_body=wrapper_code,
                            inputs=["state"],
                            outputs=["result"],
                            conversion_source="rule",
                            docstring=f"包装导入的方法 {ref.instance_var}.{ref.func_name}",
                            source_imports=file_imports.get(file_path, [])
                        ))
                        result.rule_count += 1
                        continue

            elif ref.ref_type == "lambda":
                # Lambda 函数 - 创建虚拟函数定义
                func_def = self._create_func_from_lambda(ref, node_name)
                source_code = ref.lambda_code or ""

            elif ref.ref_type == "call":
                # 函数调用 (如 partial 或类实例化) - 尝试解析
                func_def = self._resolve_call_reference(ref, func_defs, class_defs)
                source_code = ref.call_code or ""
                # 如果是类实例化，获取类的 imports
                if func_def and ref.class_name and ref.class_name in class_to_file:
                    source_file = class_to_file[ref.class_name]
                    source_imports = file_imports.get(source_file, [])

            elif ref.ref_type == "prebuilt":
                # LangGraph 预构建组件 - 生成模板代码
                prebuilt_code = self._generate_prebuilt_component_code(ref, node_name, result)
                if prebuilt_code:
                    result.nodes.append(ConvertedNode(
                        name=node_name,
                        original_code=ref.call_code or "",
                        converted_body=prebuilt_code,
                        inputs=["messages"],
                        outputs=["messages"],
                        conversion_source="rule",
                        docstring=f"自动生成的 {ref.class_name} 组件"
                    ))
                    result.rule_count += 1
                continue  # 跳过后续处理

            # 转换函数
            if func_def:
                conversion = self._try_convert_body(func_def, result)

                if conversion.success:
                    result.nodes.append(ConvertedNode(
                        name=node_name,
                        original_code=source_code,
                        converted_body=conversion.code,
                        inputs=conversion.inputs,
                        outputs=conversion.outputs,
                        conversion_source="rule",
                        docstring=ast.get_docstring(func_def) if hasattr(func_def, 'body') else None,
                        source_imports=source_imports,
                        init_code=init_code
                    ))
                    result.rule_count += 1
                else:
                    result.pending_items.append(PendingItem(
                        id=f"{file_path}:{node_name}",
                        pending_type=PendingType.NODE_BODY,
                        source_code=source_code,
                        context={
                            "state_fields": [s.name for s in result.states],
                            "available_tools": [t.name for t in result.tools],
                            "failed_lines": conversion.failed_lines,
                            "ref_type": ref.ref_type
                        },
                        question=self._build_question(func_def, conversion.failed_lines),
                        location=f"{file_path}:{func_def.lineno if hasattr(func_def, 'lineno') else 0}"
                    ))

    def _resolve_method_reference(
        self,
        ref: NodeReference,
        func_defs: Dict[str, ast.FunctionDef],
        class_defs: Dict[str, ast.ClassDef],
        instance_map: Dict[str, str]
    ) -> Optional[ast.FunctionDef]:
        """
        解析方法引用，找到实际的函数定义

        处理两种情况：
        1. 实例方法: nodes.load_emails -> 找 Nodes 类的 load_emails 方法
        2. 类/静态方法: DatabaseService.get_info -> 找类的静态方法
        """
        instance_var = ref.instance_var  # "nodes" 或 "DatabaseService"
        method_name = ref.func_name      # "load_emails"

        # 1. 检查是否是实例变量
        if instance_var in instance_map:
            class_name = instance_map[instance_var]
            return self._find_method_in_class(class_name, method_name, class_defs)

        # 2. 检查是否直接是类名
        if instance_var in class_defs:
            return self._find_method_in_class(instance_var, method_name, class_defs)

        # 3. 回退：检查是否是模块级函数（有些项目用 module.func 形式）
        if method_name in func_defs:
            return func_defs[method_name]

        return None

    def _find_method_in_class(
        self,
        class_name: str,
        method_name: str,
        class_defs: Dict[str, ast.ClassDef]
    ) -> Optional[ast.FunctionDef]:
        """在类定义中查找方法"""
        if class_name not in class_defs:
            return None

        class_def = class_defs[class_name]
        for item in class_def.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == method_name:
                return item

        return None

    def _generate_prebuilt_component_code(
        self,
        ref: NodeReference,
        node_name: str,
        result: ExtractionResult
    ) -> Optional[str]:
        """
        为 LangGraph 预构建组件生成模板代码

        支持:
        - ToolNode: 执行工具调用
        - create_tool_node_with_fallback: 带错误处理的工具节点
        """
        class_name = ref.class_name

        if class_name in ("ToolNode", "create_tool_node_with_fallback"):
            # 生成工具执行节点代码
            tool_names = [t.name for t in result.tools]
            return self._generate_tool_node_code(node_name, tool_names)

        return None

    def _generate_tool_node_code(self, node_name: str, tool_names: list) -> str:
        """生成 ToolNode 等效代码

        注意：ToolMessage 导入由 ImportTracker 自动添加到文件头，
        不使用内联 import 以避免重复导入。
        """
        return f'''# ToolNode 等效实现 - 执行消息中的工具调用
messages = inputs.get("messages", [])
if not messages:
    return {{"messages": []}}

last_message = messages[-1]
tool_calls = getattr(last_message, "tool_calls", [])
if not tool_calls:
    return {{"messages": []}}

results = []
for tool_call in tool_calls:
    tool_name = tool_call.get("name", "")
    tool_args = tool_call.get("args", {{}})
    tool_id = tool_call.get("id", "")

    # 调用工具
    result = invoke_tool(tool_name, tool_args)

    # 构建工具消息
    tool_msg = ToolMessage(content=str(result), tool_call_id=tool_id)
    results.append(tool_msg)

return {{"messages": results}}'''

    def _generate_imported_func_wrapper(
        self,
        func_name: str,
        node_name: str,
        imports: List[str]
    ) -> Optional[str]:
        """
        为导入的函数生成包装组件代码

        当节点处理函数是从其他模块导入的（不在当前文件定义），
        生成一个包装组件来调用该函数。
        """
        # 检查函数是否在 imports 中
        is_imported = False
        for imp in imports:
            if func_name in imp:
                is_imported = True
                break

        if not is_imported:
            # 函数可能是通过 from module import * 导入的，也生成包装
            pass

        # 生成包装代码，保持原函数调用
        wrapper_code = f'''# 调用导入的函数 {func_name}
state_dict = dict(inputs)
result = {func_name}(state_dict)

# 处理返回值
if isinstance(result, dict):
    return result
else:
    return {{"result": result}}'''

        return wrapper_code

    def _generate_imported_method_wrapper(
        self,
        instance_var: str,
        method_name: str,
        node_name: str,
        imports: List[str]
    ) -> Optional[str]:
        """
        为导入的类方法生成包装组件代码

        处理如 DatabaseService.get_database_info 这样的静态方法调用
        """
        # 生成包装代码
        wrapper_code = f'''# 调用导入的方法 {instance_var}.{method_name}
state_dict = dict(inputs)
result = {instance_var}.{method_name}(state_dict)

# 处理返回值
if isinstance(result, dict):
    return result
else:
    return {{"result": result}}'''

        return wrapper_code

    def _create_func_from_lambda(
        self,
        ref: NodeReference,
        node_name: str
    ) -> Optional[ast.FunctionDef]:
        """从 Lambda 创建虚拟函数定义"""
        if not ref.original_ast or not isinstance(ref.original_ast, ast.Lambda):
            return None

        lambda_node = ref.original_ast

        # 创建函数定义
        # lambda state: {...} -> def node_name(state): return {...}
        func_def = ast.FunctionDef(
            name=node_name,
            args=lambda_node.args,
            body=[ast.Return(value=lambda_node.body)],
            decorator_list=[],
            returns=None,
            lineno=getattr(lambda_node, 'lineno', 0),
            col_offset=getattr(lambda_node, 'col_offset', 0)
        )
        ast.fix_missing_locations(func_def)
        return func_def

    def _resolve_call_reference(
        self,
        ref: NodeReference,
        func_defs: Dict[str, ast.FunctionDef],
        class_defs: Dict[str, ast.ClassDef] = None
    ) -> Optional[ast.FunctionDef]:
        """
        解析函数调用引用 (如 partial(func, arg) 或类实例化 ClassName(args))

        处理以下情况：
        1. partial(func, ...) - 获取被包装的函数
        2. ClassName(args) - 获取类的 __call__ 方法
        """
        class_defs = class_defs or {}

        if not ref.original_ast or not isinstance(ref.original_ast, ast.Call):
            return None

        call_node = ref.original_ast

        # 获取调用的函数名
        func_name = None
        if isinstance(call_node.func, ast.Name):
            func_name = call_node.func.id
        elif isinstance(call_node.func, ast.Attribute):
            func_name = call_node.func.attr

        # 1. 检查是否是 partial 调用
        if func_name == "partial" and call_node.args:
            first_arg = call_node.args[0]
            if isinstance(first_arg, ast.Name) and first_arg.id in func_defs:
                return func_defs[first_arg.id]

        # 2. 检查是否是类实例化 - 查找 __call__ 方法
        if func_name and func_name in class_defs:
            class_def = class_defs[func_name]
            # 在类中查找 __call__ 方法
            for item in class_def.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if item.name == "__call__":
                        return item

        return None

    def _try_convert_body(
        self,
        func: ast.FunctionDef,
        result: ExtractionResult
    ) -> ConversionResult:
        """尝试用规则转换函数体"""
        rule_chain = self._get_rule_chain()
        return rule_chain.convert_statements(func.body)

    def _build_question(
        self,
        func: ast.FunctionDef,
        failed_lines: List[Dict[str, Any]]
    ) -> str:
        """为 AI 构建具体问题"""
        lines_desc = "\n".join([
            f"- 第{l['line']}行: `{l['code']}`"
            for l in failed_lines
        ])

        return f"""
函数 `{func.name}` 中以下代码无法用规则转换，请转换为 openJiuwen 格式：

{lines_desc}

转换要求：
1. 状态读取: state["x"] → inputs["x"]
2. 状态写入: 收集到返回字典
3. LLM调用: llm.invoke(msgs) → await self._llm.invoke(messages=msgs)
4. 保持原有逻辑不变

请只输出转换后的代码行。
"""

    def _extract_edges(self, tree: ast.AST, result: ExtractionResult):
        """提取边定义（单文件模式）"""
        # 先收集所有函数定义，用于查找路由函数
        func_defs: Dict[str, ast.FunctionDef] = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                func_defs[node.name] = node

        self._extract_edges_with_global_funcs(tree, result, func_defs)

    def _extract_edges_with_global_funcs(
        self,
        tree: ast.AST,
        result: ExtractionResult,
        global_func_defs: Dict[str, ast.FunctionDef]
    ):
        """提取边定义（使用全局函数定义映射）- 兼容旧接口"""
        self._extract_edges_full(tree, result, global_func_defs, {}, {})

    def _extract_edges_full(
        self,
        tree: ast.AST,
        result: ExtractionResult,
        func_defs: Dict[str, ast.FunctionDef],
        class_defs: Dict[str, ast.ClassDef],
        instance_map: Dict[str, str]
    ):
        """提取边定义（完整版，支持方法引用解析）"""
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "add_edge":
                    edges = self._parse_edge(node)
                    if edges:
                        # _parse_edge 返回列表（支持多源边展开）
                        result.edges.extend(edges)
                elif node.func.attr == "add_conditional_edges":
                    edge = self._parse_conditional_edge_full(
                        node, func_defs, class_defs, instance_map
                    )
                    if edge:
                        result.edges.append(edge)
                elif node.func.attr == "set_entry_point":
                    if node.args and isinstance(node.args[0], ast.Constant):
                        result.entry_point = node.args[0].value
                elif node.func.attr == "set_finish_point":
                    # set_finish_point 定义结束节点，生成到 "end" 的边
                    if node.args:
                        finish_node = self._get_string_value(node.args[0]) or self._get_name_value(node.args[0])
                        if finish_node and finish_node != "END":
                            result.edges.append(EdgeInfo(source=finish_node, target="end"))

    def _parse_conditional_edge_full(
        self,
        node: ast.Call,
        func_defs: Dict[str, ast.FunctionDef],
        class_defs: Dict[str, ast.ClassDef],
        instance_map: Dict[str, str]
    ) -> Optional[EdgeInfo]:
        """解析条件边（完整版，支持方法引用解析）"""
        if len(node.args) < 2:
            return None

        source = self._get_string_value(node.args[0])
        if not source:
            return None

        # 解析路由函数引用
        router_ref = self._parse_router_reference(node.args[1])
        condition_func = None
        condition_func_code = None

        if router_ref:
            if router_ref.ref_type == "function":
                condition_func = router_ref.func_name
                if condition_func in func_defs:
                    condition_func_code = ast.unparse(func_defs[condition_func])

            elif router_ref.ref_type == "method":
                # 解析方法引用
                method_def = self._resolve_method_reference(
                    NodeReference(
                        ref_type="method",
                        func_name=router_ref.func_name,
                        instance_var=router_ref.instance_var,
                        original_ast=router_ref.original_ast
                    ),
                    func_defs, class_defs, instance_map
                )
                if method_def:
                    condition_func = f"{router_ref.instance_var}_{router_ref.func_name}"
                    condition_func_code = ast.unparse(method_def)
                else:
                    # 方法未找到，保留原始引用名
                    condition_func = f"{router_ref.instance_var}_{router_ref.func_name}"

            elif router_ref.ref_type == "lambda":
                condition_func = f"_lambda_router_{source}"
                condition_func_code = router_ref.lambda_code

        # 解析条件映射
        condition_map = {}
        if len(node.args) >= 3 and isinstance(node.args[2], ast.Dict):
            for key, value in zip(node.args[2].keys, node.args[2].values):
                k = self._get_string_value(key) or self._get_name_value(key)
                v = self._get_string_value(value) or self._get_name_value(value)

                # 处理布尔值键
                if isinstance(key, ast.Constant):
                    if isinstance(key.value, bool):
                        k = str(key.value)
                    elif isinstance(key.value, str):
                        k = key.value

                if k and v:
                    if k == "END":
                        k = "end"
                    if v == "END":
                        v = "end"
                    condition_map[k] = v

        return EdgeInfo(
            source=source,
            target="",
            is_conditional=True,
            condition_func=condition_func,
            condition_func_code=condition_func_code,
            condition_map=condition_map,
            router_ref=router_ref
        )

    def _parse_edge(self, node: ast.Call) -> Optional[List[EdgeInfo]]:
        """
        解析普通边

        支持:
        - add_edge("from", "to") -> 单条边
        - add_edge(["node1", "node2"], "target") -> 多条边（展开）
        - add_edge(START, "first") -> START 处理
        - add_edge("last", END) -> END 处理

        注意：只接受字符串常量和 LangGraph 的 START/END 常量
        不接受任意变量名（如 start_node, end_node），这些是动态图构建的变量
        """
        if len(node.args) < 2:
            return None

        # 使用 _get_edge_node_value 只接受有效的节点名
        target = self._get_edge_node_value(node.args[1])
        if not target:
            return None

        # 检查第一个参数是否为列表（多源边）
        if isinstance(node.args[0], ast.List):
            edges = []
            for elt in node.args[0].elts:
                source = self._get_edge_node_value(elt)
                if source:
                    edges.append(EdgeInfo(source=source, target=target))
            return edges if edges else None
        else:
            # 单源边
            source = self._get_edge_node_value(node.args[0])

            if source and target:
                return [EdgeInfo(source=source, target=target)]
            return None

    def _parse_conditional_edge(
        self,
        node: ast.Call,
        func_defs: Dict[str, ast.FunctionDef]
    ) -> Optional[EdgeInfo]:
        """解析条件边（支持多种路由函数引用形式）"""
        if len(node.args) < 2:
            return None

        source = self._get_string_value(node.args[0])
        if not source:
            return None

        # 第二个参数是路由函数 - 支持多种形式
        router_ref = self._parse_router_reference(node.args[1])
        condition_func = None
        condition_func_code = None

        if router_ref:
            if router_ref.ref_type == "function":
                condition_func = router_ref.func_name
                # 查找函数定义并提取代码
                if condition_func in func_defs:
                    condition_func_code = ast.unparse(func_defs[condition_func])
            elif router_ref.ref_type == "method":
                # 方法引用: nodes.check_emails
                condition_func = f"{router_ref.instance_var}_{router_ref.func_name}"
                # 尝试从类定义中查找方法代码（需要在调用处提供 class_defs）
                # 暂时保存原始代码
                condition_func_code = ast.unparse(router_ref.original_ast) if router_ref.original_ast else None
            elif router_ref.ref_type == "lambda":
                condition_func = f"_lambda_router_{source}"
                condition_func_code = router_ref.lambda_code

        # 第三个参数是条件映射
        condition_map = {}
        if len(node.args) >= 3 and isinstance(node.args[2], ast.Dict):
            for key, value in zip(node.args[2].keys, node.args[2].values):
                k = self._get_string_value(key) or self._get_name_value(key)
                v = self._get_string_value(value) or self._get_name_value(value)
                if k and v:
                    # 处理 END
                    if k == "END":
                        k = "end"
                    if v == "END":
                        v = "end"
                    # 处理布尔值键
                    if isinstance(key, ast.Constant) and isinstance(key.value, bool):
                        k = str(key.value)
                    condition_map[k] = v

        return EdgeInfo(
            source=source,
            target="",  # 条件边没有单一目标
            is_conditional=True,
            condition_func=condition_func,
            condition_func_code=condition_func_code,
            condition_map=condition_map,
            router_ref=router_ref
        )

    def _parse_router_reference(self, node: ast.AST) -> Optional[RouterReference]:
        """解析路由函数引用"""
        # 1. 简单函数名
        if isinstance(node, ast.Name):
            return RouterReference(
                ref_type="function",
                func_name=node.id
            )

        # 2. 方法引用: nodes.check_emails 或 Class.static_method
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name):
                return RouterReference(
                    ref_type="method",
                    func_name=node.attr,
                    instance_var=node.value.id,
                    original_ast=node
                )

        # 3. Lambda 函数
        if isinstance(node, ast.Lambda):
            return RouterReference(
                ref_type="lambda",
                lambda_code=ast.unparse(node),
                original_ast=node
            )

        return None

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

    def _collect_dependency_files(
        self,
        result: ExtractionResult,
        dependency_order: List[str],
        ast_map: Dict[str, ast.AST],
        main_file: str,
        project_root: str
    ):
        """
        识别框架无关的依赖文件并收集到 result.dependency_files

        框架无关的文件标准：
        1. 不是主文件（包含 add_node/StateGraph 等）
        2. 不导入 langgraph 或 langchain_core
        3. 是项目内部文件

        这些文件可以直接复制到目标项目，无需转换
        """
        if not project_root:
            return

        # 使用 DependencyAnalyzer 分析依赖
        try:
            from pathlib import Path
            analyzer = DependencyAnalyzer(project_root)

            # 构建依赖图（使用所有依赖文件作为入口）
            graph = analyzer.analyze(dependency_order)

            # 获取框架无关的文件
            main_files = [main_file] if main_file else []
            framework_free = analyzer.get_framework_free_files(graph, main_files)

            # 转换为 DependencyFile 并添加到结果
            for file_info in framework_free:
                dep_file = DependencyFile(
                    source_path=file_info['source_path'],
                    relative_path=file_info['relative_path'],
                    file_type=file_info['file_type'],
                    exports=file_info.get('exports', []),
                    is_framework_free=True,
                    referenced_by=[]  # 可以后续分析填充
                )
                result.dependency_files.append(dep_file)

        except Exception as e:
            # 依赖分析失败不影响主流程
            print(f"[RuleExtractor] 依赖文件分析失败: {e}")
