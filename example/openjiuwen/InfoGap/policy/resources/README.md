# 每日政策信息分析 Agent (InfoGap)

基于 **LangGraph** 基础能力（节点、边、LLM 链接）构建的每日重要政策信息分析 Agent，面向股票投资者，从政策层面挖掘投资机会与风险。

## 工作流程

```
START ──► extract ──► interpret ──► impact ──► opportunity ──► format ──► END
```

| 节点 | 职责 |
|------|------|
| **extract** | 从政策原文中提取核心要点（发布主体、类型、关键条款、力度评估） |
| **interpret** | 深度解读政策意图、信号、预期差、持续性、国际关联 |
| **impact** | 分析对 A 股行业/板块的影响链条（利好/利空/传导路径/时间维度） |
| **opportunity** | 挖掘核心投资机会、风险预警、操作建议、跟踪信号 |
| **format** | 输出结构化的「每日政策投资简报」 |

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
python policy_analyst_agent.py
```

程序启动后会提示输入政策信息（支持多行粘贴），随后自动完成
"要点提取 → 深度解读 → 影响分析 → 机会挖掘 → 简报生成" 全流程，
最终输出一份包含影响地图、投资机会、操作建议的政策投资简报。

## 输入示例

- 直接粘贴新闻原文（如国常会、央行公告、证监会政策等）
- 简要摘要："央行宣布降准 0.5 个百分点，释放长期资金约 1 万亿元"
- 多条政策组合输入

## 输出示例结构

```
📊 每日政策雷达

  政策速览 ⭐⭐⭐⭐⭐
  核心要点
  深度解读
  影响地图（受益/受损行业表格）
  投资机会 & 风险预警
  操作建议（短线/中线/仓位）
  跟踪清单
  风险提示
```

## 项目结构

```
InfoGap/
├── policy_analyst_agent.py   # Agent 主程序
├── config.yaml               # LLM 配置文件
├── requirements.txt          # Python 依赖
└── README.md                 # 说明文档
```

## 免责声明

本工具生成的分析内容仅供参考，不构成任何投资建议。投资有风险，入市需谨慎。
