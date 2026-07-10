"""合同审核模块图构建 — ContractReviewGraph + MemorySaver

LangGraph 知识点:
- StateGraph 是 LangGraph 图的核心构建类, 声明状态类型和节点/边
- add_node() 注册节点函数, add_edge() 注册固定边, add_conditional_edges() 注册条件路由边
- compile() 编译图, 可指定 checkpointer (持久化断点) 和 store (跨线程存储)
- context_schema=UserContext 注入用户上下文到每个节点

图结构 (10 个节点, 含条件路由 + 回环 + interrupt):
    START
      ↓
    contract_ocr          — 合同 OCR 解析
      ↓
    clause_extraction     — 条款提取 (回环入口)
      ↓
    essential_check       — 要素检查
      ↓
    risk_clause_detect    — 风险条款检测
      ↓
    legal_compliance      — 法律合规检查
      ↓
    risk_assessment       — 风险评估
      ↓ (条件路由: route_after_risk)
    ┌──── auto_approve ──────┐ (低风险)
    │                         │
    ├──── legal_review ──────┤ (中等风险, interrupt)
    │                         │
    └──── legal_director ────┘ (高风险, interrupt)
      ↓ (条件路由: route_after_legal_review)
      │
      ├─ approved → format_report → END
      │
      └─ rejected/needs_info → clause_extraction (回环)
          ↓
          essential_check → risk_clause_detect → legal_compliance
          → risk_assessment → ... (重新走流程)

边说明:
    START → contract_ocr           : 流程入口, 合同输入开始
    contract_ocr → clause_extraction: OCR 解析后提取条款
    clause_extraction → essential_check: 条款提取后要素检查
    essential_check → risk_clause_detect: 要素检查后风险条款检测
    risk_clause_detect → legal_compliance: 风险检测后合规检查
    legal_compliance → risk_assessment: 合规检查后风险评估
    risk_assessment → route_after_risk: 条件路由三路分流
    auto_approve → format_report: 自动审批后直接出报告
    legal_review → route_after_legal_review: 法务审核后条件路由
    legal_director → route_after_legal_review: 法务总监审批后条件路由
    format_report → END: 报告生成后流程结束
    clause_extraction (回环) → essential_check → ... → risk_assessment: 拒绝后重新走流程
"""

import logging

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from app.modules.contract.conditions import route_after_legal_review, route_after_risk
from app.modules.contract.nodes import (
    auto_approve_node,
    clause_extraction_node,
    contract_ocr_node,
    essential_check_node,
    format_report_node,
    legal_compliance_node,
    legal_director_node,
    legal_review_node,
    risk_assessment_node,
    risk_clause_detect_node,
)
from app.modules.contract.state import ContractReviewState, UserContext

logger = logging.getLogger("smart-review-contract.graph")

# ── 图实例缓存 (单例模式) ──
_graph_instance = None


async def build_contract_review_graph():
    """构建合同审核图 — async 版本, 使用 MemorySaver checkpointer

    在 FastAPI lifespan 中首次调用时初始化,
    后续调用返回缓存的编译图实例 (单例模式, 避免重复构建)。

    图编译参数:
    - checkpointer: MemorySaver, MVP 阶段使用内存存储, 支持 interrupt 断点恢复
      后续生产环境替换为 AsyncPostgresSaver + PostgresStore
    - context_schema: UserContext, 注入审核人身份信息 (user_id, department, role)

    LangGraph 知识点:
    - checkpointer 是 LangGraph 的持久化机制, 保存图执行的中间状态
      - interrupt() 暂停时, state 保存到 checkpointer
      - resume 时从 checkpointer 恢复 state, 继续执行
      - MemorySaver 适合开发环境, AsyncPostgresSaver 适合生产环境
    - context_schema=UserContext 让每个节点可通过 config 接收用户上下文
      - 无需在 state 中存储 user_id/role, 避免状态膨胀
      - 不同角色的审批人 (legal_staff/legal_manager/legal_director) 可通过此机制区分

    Returns:
        编译后的 CompiledStateGraph 实例
    """
    global _graph_instance
    if _graph_instance is not None:
        logger.info("build_contract_review_graph: 返回缓存实例")
        return _graph_instance

    # ── 初始化 checkpointer ──
    # MVP 阶段使用 MemorySaver (开发环境)
    # 后续生产环境替换为 AsyncPostgresSaver + PostgresStore
    checkpointer = MemorySaver()

    # ── 创建图 ──
    # LangGraph 知识点:
    # - StateGraph 的第一个参数是状态类型 (ContractReviewState)
    # - context_schema 参数声明用户上下文类型 (UserContext)
    #   节点函数可通过 config 接收 UserContext 实例
    graph = StateGraph(ContractReviewState, context_schema=UserContext)

    # ── 注册 10 个节点 ──

    # 节点 1: 合同 OCR 解析 — 从合同输入提取结构化数据
    # retry_policy: LLM 调用可能失败, 最多重试 3 次
    graph.add_node("contract_ocr", contract_ocr_node, retry_policy=RetryPolicy(max_attempts=3))

    # 节点 2: 条款提取 — 提取关键条款 (回环入口)
    # 回环时根据拒绝意见重新提取, iteration 递增
    graph.add_node("clause_extraction", clause_extraction_node, retry_policy=RetryPolicy(max_attempts=3))

    # 节点 3: 要素检查 — 检查是否缺少盖章、金额等基本要素
    graph.add_node("essential_check", essential_check_node, retry_policy=RetryPolicy(max_attempts=3))

    # 节点 4: 风险条款检测 — LLM 辅助检测不合理违约金、模糊条款、霸王条款等
    graph.add_node("risk_clause_detect", risk_clause_detect_node, retry_policy=RetryPolicy(max_attempts=3))

    # 节点 5: 法律合规检查 — 检查合同是否符合法律法规
    graph.add_node("legal_compliance", legal_compliance_node, retry_policy=RetryPolicy(max_attempts=3))

    # 节点 6: 风险评估 — 综合计算风险等级 (条件路由输入)
    graph.add_node("risk_assessment", risk_assessment_node, retry_policy=RetryPolicy(max_attempts=3))

    # 节点 7: 自动审批 — 低风险自动通过 (无 interrupt)
    graph.add_node("auto_approve", auto_approve_node)

    # 节点 8: 法务审核 — 中等风险需法务审核 (interrupt 暂停)
    graph.add_node("legal_review", legal_review_node)

    # 节点 9: 法务总监审批 — 高风险需法务总监审批 (interrupt 暂停)
    graph.add_node("legal_director", legal_director_node)

    # 节点 10: 格式化报告 — 生成审核报告文本
    graph.add_node("format_report", format_report_node)

    # ── 注册线性边 (固定路由) ──

    # START → contract_ocr: 流程入口
    graph.add_edge(START, "contract_ocr")

    # contract_ocr → clause_extraction: OCR 解析后提取条款
    graph.add_edge("contract_ocr", "clause_extraction")

    # clause_extraction → essential_check: 条款提取后要素检查
    graph.add_edge("clause_extraction", "essential_check")

    # essential_check → risk_clause_detect: 要素检查后风险条款检测
    graph.add_edge("essential_check", "risk_clause_detect")

    # risk_clause_detect → legal_compliance: 风险检测后合规检查
    graph.add_edge("risk_clause_detect", "legal_compliance")

    # legal_compliance → risk_assessment: 合规检查后风险评估
    graph.add_edge("legal_compliance", "risk_assessment")

    # ── 注册条件路由边 ──

    # 风险评估后三路分流:
    # - low → auto_approve (自动审批)
    # - medium → legal_review (法务审核)
    # - high → legal_director (法务总监审批)
    #
    # LangGraph 知识点:
    # - add_conditional_edges 的第一个参数是源节点名称
    # - 第二个参数是路由函数, 接收 state dict 返回目标节点名称
    # - 路由函数的返回值必须在图中已注册的节点名称列表中
    graph.add_conditional_edges("risk_assessment", route_after_risk)

    # 法务审核后条件路由:
    # - approved → format_report (批准, 生成报告)
    # - rejected/needs_info → clause_extraction (拒绝, 回环重新提取条款)
    #
    # 回环是 LangGraph 的关键模式 — 拒绝后不直接结束,
    # 而是回到上游节点让 AI 根据反馈重新处理
    graph.add_conditional_edges("legal_review", route_after_legal_review)

    # 法务总监审批后条件路由 (与法务审核共用同一路由逻辑):
    # - approved → format_report
    # - rejected/needs_info → clause_extraction
    graph.add_conditional_edges("legal_director", route_after_legal_review)

    # ── 注册出口边 ──

    # 自动审批后直接生成报告
    graph.add_edge("auto_approve", "format_report")

    # 报告生成后流程结束
    graph.add_edge("format_report", END)

    # ── 编译图 ──
    # LangGraph 知识点:
    # - compile() 将图定义编译为可执行的 CompiledStateGraph
    # - checkpointer 参数使图具备断点恢复能力 (支持 interrupt)
    # - 编译后的图可通过 .invoke() / .stream() / .astream() 调用
    _graph_instance = graph.compile(checkpointer=checkpointer)

    logger.info("build_contract_review_graph: 图构建完成")
    return _graph_instance


def get_graph():
    """获取图实例的同步快捷函数 — 供 API 层调用

    注意: 此函数调用 build_contract_review_graph(), 后者是 async 函数,
    在 FastAPI 的异步上下文中使用 await get_graph() 调用。

    MVP 阶段图实例在首次请求时构建, 后续请求返回缓存实例。
    生产环境应在 FastAPI lifespan 中预构建图, 避免首次请求延迟。

    Returns:
        编译后的 CompiledStateGraph 实例 (需 await)
    """
    return build_contract_review_graph()
