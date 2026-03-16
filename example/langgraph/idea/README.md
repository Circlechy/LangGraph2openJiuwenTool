# Idea 生成 Agent

基于 **LangGraph** 基础能力（节点、边、LLM 链接）构建的创意方案生成 Agent。

## 工作流程

```
START ──► generate ──► evaluate ──► refine ──► format ──► END
```

| 节点 | 职责 |
|------|------|
| **generate** | 围绕用户主题进行头脑风暴，生成 5 个创意 idea |
| **evaluate** | 从创新性、可行性、市场潜力三个维度对 idea 打分 |
| **refine** | 选取最优 idea，深度完善为完整方案 |
| **format** | 输出结构化的 Markdown 最终方案文档 |

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 设置环境变量

```bash
# 必须
export OPENAI_API_KEY="sk-xxx"

# 可选 —— 兼容第三方 API
export OPENAI_BASE_URL="https://your-api-base-url/v1"

# 可选 —— 指定模型，默认 gpt-4o-mini
export MODEL_NAME="gpt-4o-mini"
```

### 3. 运行

```bash
python idea_agent.py
```

程序启动后会提示输入主题，随后自动完成 "生成 → 评估 → 精炼 → 格式化" 全流程，最终输出一份 Markdown 格式的创意方案。

## 项目结构

```
idea/
├── idea_agent.py       # Agent 主程序
├── requirements.txt    # Python 依赖
└── README.md           # 说明文档
```
