# 电影推荐 Agent

基于 **LangGraph** 基础能力（节点、边、LLM 链接）构建的智能电影推荐 Agent。

## 工作流程

```
START ──► analyze ──► recommend ──► enrich ──► rank ──► format ──► END
```

| 节点 | 职责 |
|------|------|
| **analyze** | 从用户自然语言输入中提取观影偏好（类型、情绪、地区等） |
| **recommend** | 基于偏好分析，推荐 5 部匹配电影 |
| **enrich** | 为每部电影补充剧情简介、核心看点、适合人群等信息 |
| **rank** | 从匹配度、口碑、体验三维度打分排序 |
| **format** | 输出精美的 Markdown 推荐清单 |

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

或者直接编辑 `config.yaml` 填入配置。

### 3. 运行

```bash
python film_rec_agent.py
```

程序启动后会提示输入观影需求（如"最近心情低落，想看温暖治愈的电影"），
随后自动完成 "偏好分析 → 候选推荐 → 信息补充 → 排序打分 → 格式化" 全流程，
最终输出一份精美的 Markdown 推荐清单。

## 输入示例

- "想看一部烧脑的悬疑片，类似《盗梦空间》那种"
- "周末和女朋友一起看，轻松搞笑的爱情喜剧"
- "最近心情有点低落，想看一部温暖治愈的电影"
- "推荐几部宫崎骏风格的动画电影"
- "诺兰导演的科幻片"

## 项目结构

```
film-rec/
├── film_rec_agent.py   # Agent 主程序
├── config.yaml         # LLM 配置文件
├── requirements.txt    # Python 依赖
└── README.md           # 说明文档
```
