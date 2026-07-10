# 智能合同审核 Agent — Smart Review Contract

> 全自动合同审核平台：合同 OCR → 条款提取 → 合规校验 → 风险条款分析 → 法律审核 → 风险分级 → 低风险自动通过/高风险转法律顾问

## 项目定位

**全自动合同审核 Agent** — AI 读取合同文件，自动提取关键条款并判断合规风险。低风险合同自动通过，高风险转法律顾问确认。

## 核心功能

| 功能 | 说明 |
|------|------|
| **合同 OCR 识别** | 上传合同图片/PDF，自动提取合同编号、签署方、金额、条款等 |
| **条款提取与分类** | LLM 自动提取付款条款、违约条款、保密条款、终止条款等 |
| **合规性检查** | 硬性规则检查（金额阈值、条款完整性、法律效力）+ LLM 语义审核 |
| **风险条款分析** | 深度分析高风险条款：违约金过高、单方终止权、保密义务不对称 |
| **法律审核** | 综合合规和风险分析结果，给出法律审核意见和修改建议 |
| **风险分级** | 加权评分算法（条款风险×0.4 + LLM风险×0.3 + OCR质量×0.2 + 上下文×0.1） |
| **人工中断** | LangGraph interrupt() 机制，支持法律顾问决策和状态恢复 |
| **SSE 流式** | 实时 token 流式输出，DeepSeek 思考过程可折叠展示 |

## 快速启动

### Docker 一键启动

```bash
git clone https://github.com/your-username/smart-review-contract.git
cd smart-review-contract
cp .env.example .env  # 填入 LLM API Key
docker-compose up -d
open http://localhost
```

### 本地开发

```bash
# 后端
cd backend && pip install -r requirements.txt
cp .env.example .env && uvicorn app.main:app --reload --port 8000

# 前端
cd frontend && npm install && npm run dev
```

## 技术架构

```
┌──────────────────────────────────────────────────────┐
│  Vue 3 前端 (Pinia + SSE + FileUploader)             │
├──────────────────────────────────────────────────────┤
│  FastAPI 后端                                         │
│  ├─ Auth (JWT)                                       │
│  ├─ Contract Review SSE (stream/resume/rollback)     │
│  ├─ Contract Files Upload                            │
│  ├─ Contract History Query                           │
│  └─ Contract Topology Visualization                  │
├──────────────────────────────────────────────────────┤
│  LangGraph 合同审核图                                 │
│  START → contract_ocr → clause_extraction →           │
│  compliance_check → risk_clause_analysis →            │
│  legal_review → risk_assessment → [条件分支]          │
│  ├─ low → auto_approve → format_report → END        │
│  ├─ medium → legal_review_decision[interrupt]         │
│  └─ high → escalate[interrupt]                       │
├──────────────────────────────────────────────────────┤
│  PostgreSQL (contract_sessions + Checkpoint + Store)  │
└──────────────────────────────────────────────────────┘
```

## 合同风险评分算法

```
风险评分 = (1-合规分数)×0.4 + LLM风险×0.3 + (1-OCR质量)×0.2 + 上下文×0.1

评分 ≤ 30 → 低风险 → 自动通过
评分 30-60 → 中等风险 → 法律顾问确认
评分 > 60 → 高风险 → 上报管理层审批

条款风险加分项：
违约金>20%: +15分 | 单方终止权: +10分 | IP归属不清: +15分
保密不对称: +10分 | 竞业过宽: +10分 | 全额后付: +10分
```

## 项目结构

```
smart-review-contract/
├── backend/app/
│   ├── main.py              # FastAPI 入口 + lifespan
│   ├── config/              # Settings/Rules/Prompts
│   ├── core/                # LLM/OCR/DB/Auth/Checkpoint/Streaming
│   ├── modules/contract/    # 合同审核 LangGraph 图
│   ├── api/routes/          # 路由（auth/review/files/history/topology）
│   └── tests/               # 单元测试
├── frontend/                # Vue 3 前端
├── docker-compose.yml
└── README.md
```

## 与 finance 项目对比

| 差异点 | smart-review-contract | smart-review-finance |
|--------|----------------------|---------------------|
| 路由前缀 | /contract/ | /review/ |
| 数据表 | contract_sessions/messages/decisions | review_sessions/messages/decisions |
| SSE 事件 | contract_review_started/contract_progress | flow_started/progress |
| 首节点 | contract_ocr → clause_extraction | invoice_ocr → invoice_classify |
| 条件分支 | legal_review_decision / escalate | human_review / escalate |
| 风险算法 | 条款风险(违约金/IP/保密/竞业) | 发票风险(金额/税率/重复/日期) |
| 数据库 | smart_review_contract | smart_review_finance |

## 测试

```bash
cd backend && pytest app/tests/ -v
```

## 许可证

MIT License

## 致谢

- [LangGraph](https://github.langchain.dev/langgraph/) — 图编排引擎
- [FastAPI](https://fastapi.tiangolo.com/) — 后端框架
- [Vue 3](https://vuejs.org/) — 前端框架
