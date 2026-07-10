"""合同审核模块条件路由函数 — 风险路由 + 法务审核回环路由

LangGraph 知识点:
#5 add_conditional_edges — 条件路由是 LangGraph 的核心分流机制
- 条件路由函数接收 state dict, 返回目标节点名称 (str)
- 返回值必须是图中已注册的节点名称或 END
- 一条条件边对应一个路由函数, 路由函数内可实现任意分支逻辑

本模块包含两个条件路由函数:
1. route_after_risk — 风险评估后三路分流 (低风险→自动审批 / 中风险→法务审核 / 高风险→法务总监审批)
2. route_after_legal_review — 法务审核后双路分流 (批准→报告 / 拒绝→回环重新提取条款)
"""

import logging

logger = logging.getLogger("smart-review-contract.conditions")


def route_after_risk(state: dict) -> str:
    """风险评估后条件路由 — 根据 risk_level 分流到三路审批节点

    路由逻辑:
    - risk_level == "low"    → "auto_approve"      (低风险, 自动审批通过)
    - risk_level == "medium" → "legal_review"       (中等风险, 法务审核)
    - risk_level == "high"   → "legal_director"     (高风险, 法务总监审批)

    LangGraph 知识点:
    - 此函数对应 graph.py 中的 add_conditional_edges("risk_assessment", route_after_risk)
    - 三路分流是合同审核流程的核心决策点
    - risk_level 由 risk_assessment_node 计算, 基于要素检查、风险条款、合规等综合维度

    审批分流安全策略:
    - 默认值 "medium" — 任何异常情况 (risk_level 缺失/异常值) 都走法务审核,
      避免高风险合同误走自动审批

    Args:
        state: 当前图状态, 必须包含 risk_level 字段

    Returns:
        目标节点名称: "auto_approve" / "legal_review" / "legal_director"
    """
    risk_level = state.get("risk_level", "medium")

    logger.info(f"route_after_risk: risk_level={risk_level}, risk_score={state.get('risk_score', 0)}")

    if risk_level == "low":
        return "auto_approve"
    elif risk_level == "high":
        return "legal_director"
    else:
        # medium 或任何异常值 → 法务审核 (安全兜底)
        return "legal_review"


def route_after_legal_review(state: dict) -> str:
    """法务审核后条件路由 — 根据 approval_decision 决定下一步流向

    路由逻辑:
    - approval_decision == "approved"    → "format_report"        (批准, 直接生成审核报告)
    - approval_decision == "rejected"    → "clause_extraction"     (拒绝, 回环重新提取条款)
    - approval_decision == "needs_info"  → "clause_extraction"     (需补充信息, 回环重新提取)

    回环机制说明:
    - legal_review 拒绝后 → clause_extraction_node 重新提取条款
      → essential_check_node 重新要素检查
      → risk_clause_detect_node 重新检测风险条款
      → legal_compliance_node 重新合规检查
      → risk_assessment_node 重新评估风险
      → route_after_risk 再次分流 → 可能再次进入 legal_review
    - clause_extraction_node 会根据上一轮的 approval_comment (拒绝原因) 调整提取策略
    - iteration 字段追踪回环轮次 (但回环次数由前端审批人控制, 图本身不设硬上限)
    - 审批人最终总会做出 approved 或 rejected 决策, 结束回环

    注意: 此路由函数同时适用于 legal_review_node 和 legal_director_node 的后续路由,
    因为两者的 approval_decision 字段含义一致

    LangGraph 知识点:
    - 回环是 LangGraph 中常见的流程模式 — 拒绝后不直接结束,
      而是回到上游节点重新处理, 让 AI 根据反馈调整分析结果
    - 与财务审核模块的回环 (expense_review → risk_assessment → human_review) 不同,
      合同审核回环到更上游的 clause_extraction, 因为法务拒绝通常意味着
      条款提取或风险分析不够充分, 需重新从条款层面调整

    Args:
        state: 当前图状态, 必须包含 approval_decision 字段

    Returns:
        目标节点名称: "format_report" / "clause_extraction"
    """
    approval_decision = state.get("approval_decision", "approved")

    logger.info(f"route_after_legal_review: approval_decision={approval_decision}")

    if approval_decision == "approved":
        return "format_report"
    else:
        # rejected / needs_info / 任何其他决策 → 回环到 clause_extraction 重新提取条款
        return "clause_extraction"
