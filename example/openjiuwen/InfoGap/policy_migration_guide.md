# Policy 迁移指导文档

本文档由 LG2Jiuwen 自动生成，列出了需要手动处理的迁移问题。

## 概览

- **总问题数**: 5
- **严重问题**: 0
- **组件数**: 5

✅ **无严重问题，代码应该可以正常运行**

## 组件问题详情

### ✅ extract

#### LangGraph 模式

| 行号 | 问题 | 原始代码 | 修复建议 |
|------|------|----------|----------|
| 41 | 🟡 可能是 LangGraph 工具调用，需检查 | `response = await self._llm.invoke(model=...` | 需要根据上下文手动修复 |

### ✅ format

#### LangGraph 模式

| 行号 | 问题 | 原始代码 | 修复建议 |
|------|------|----------|----------|
| 41 | 🟡 可能是 LangGraph 工具调用，需检查 | `response = await self._llm.invoke(model=...` | 需要根据上下文手动修复 |

### ✅ impact

#### LangGraph 模式

| 行号 | 问题 | 原始代码 | 修复建议 |
|------|------|----------|----------|
| 41 | 🟡 可能是 LangGraph 工具调用，需检查 | `response = await self._llm.invoke(model=...` | 需要根据上下文手动修复 |

### ✅ interpret

#### LangGraph 模式

| 行号 | 问题 | 原始代码 | 修复建议 |
|------|------|----------|----------|
| 41 | 🟡 可能是 LangGraph 工具调用，需检查 | `response = await self._llm.invoke(model=...` | 需要根据上下文手动修复 |

### ✅ opportunity

#### LangGraph 模式

| 行号 | 问题 | 原始代码 | 修复建议 |
|------|------|----------|----------|
| 41 | 🟡 可能是 LangGraph 工具调用，需检查 | `response = await self._llm.invoke(model=...` | 需要根据上下文手动修复 |

## 通用修复指南

### 1. 未定义的引用

这类问题通常是因为原项目的内部模块被过滤掉了。解决方案：

- **如果是简单类/函数**：从原项目复制到迁移后的项目
- **如果是复杂依赖**：考虑重新实现或使用 openJiuwen 等效功能
- **如果是配置类**：将配置值硬编码或移到 config.py

### 2. LangGraph 模式转换

| LangGraph 代码 | openJiuwen 等效代码 |
|----------------|---------------------|
| `state.messages` | `inputs.get('messages')` |
| `state['key']` | `inputs.get('key')` |
| `return {'key': val}` | `return {'key': val}` (保持不变) |
| `runtime.context.xxx` | `session.get_context('xxx')` |
| `END` | `'end'` |

### 3. 常见第三方库导入

如果遇到 `NameError: name 'XXX' is not defined`，添加对应的导入：

```python
from rich.console import Console  # Console
from colorama import Fore, Style  # Fore, Style
from sqlalchemy import create_engine  # SQLAlchemy 相关
from pydantic import BaseModel  # Pydantic 相关
```

---

*由 LG2Jiuwen 自动生成*