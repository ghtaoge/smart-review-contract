"""合同审核模块 State 定义 — ContractReviewState + UserContext + ContractData

LangGraph 知识点:
- TypedDict 定义图状态, 所有节点共享同一状态对象
- Annotated[type, reducer] 用于并发写入时的合并策略
  - operator.add: 列表追加 (如 messages)
  - merge_dicts: dict 安全合并 (如 risk_clauses, risk_factors)
- BaseModel 用于结构化输出 (如合同 OCR 解析结果)
"""

import operator
from dataclasses import dataclass
from typing import Annotated, Optional, TypedDict

from langchain_core.messages import BaseMessage
from pydantic import BaseModel, Field


def merge_dicts(left: dict, right: dict) -> dict:
    """dict 合并 reducer — 并行节点并发写 risk_clauses / risk_factors 时安全合并

    LangGraph 知识点:
    - 当多个节点同时更新同一个 dict 类型的 state key 时,
      LangGraph 默认会用新值完全覆盖旧值 (last-write-wins)
    - 使用 Annotated[dict, merge_dicts] reducer 后,
      多个节点并发写入会合并而非覆盖, 保证数据不丢失

    Args:
        left: 旧值 (前一轮 state 中该 key 的值)
        right: 新值 (本轮节点返回的更新值)

    Returns:
        合并后的 dict
    """
    result = dict(left or {})
    if right:
        result.update(right)
    return result


# ── 合同数据模型 (OCR 解析的结构化输出) ──


class ContractData(BaseModel):
    """合同 OCR 解析结果 — 从合同文件/PDF/文本中提取的结构化数据

    MVP 阶段字段:
    - contract_number: 合同编号, 用于唯一标识和归档
    - contract_type: 合同类型, 影响后续审核规则和条款提取策略
    - parties_a: 甲方名称, 核心签约方信息
    - parties_b: 乙方名称, 核心签约方信息
    - amount: 合同金额, 核心审核指标 (0 表示无金额或未提取)
    - payment_terms: 付款条款摘要, 如 "分三期支付" "预付30%"
    - start_date: 合同起始日期, 用于时效性检查
    - end_date: 合同终止日期, 用于合同期限计算
    - seal_status: 盖章状态, 要素检查中判断是否缺少盖章
    - description: 合同描述/摘要, 辅助分类和审核

    后续扩展:
    - sign_date: 签署日期
    - guarantee_period: 保证期/保修期
    - confidentiality_clause: 保密条款摘要
    - termination_clause: 终止条款摘要
    """

    contract_number: str = Field(default="", description="合同编号 — 唯一标识和归档匹配")
    contract_type: str = Field(
        default="other",
        description="合同类型 — purchase(采购)/service(服务)/lease(租赁)/cooperation(合作)/employment(劳动)/other(其他)",
    )
    parties_a: str = Field(default="", description="甲方名称 — 核心签约方信息")
    parties_b: str = Field(default="", description="乙方名称 — 核心签约方信息")
    amount: float = Field(default=0.0, description="合同金额 — 核心审核指标 (0 表示无金额或未提取)")
    payment_terms: str = Field(default="", description="付款条款摘要 — 如 '分三期支付' '预付30%'")
    start_date: str = Field(default="", description="合同起始日期 — 用于时效性检查 (格式 YYYY-MM-DD)")
    end_date: str = Field(default="", description="合同终止日期 — 用于合同期限计算 (格式 YYYY-MM-DD)")
    seal_status: str = Field(default="unknown", description="盖章状态 — sealed/unsealed/unknown, 要素检查判断是否缺少盖章")
    description: str = Field(default="", description="合同描述/摘要 — 辅助分类和审核")


# ── 用户上下文 (context_schema) ──


@dataclass
class UserContext:
    """用户上下文 — 通过 context_schema 注入到每个节点, 提供审核人身份信息

    LangGraph 知识点:
    - context_schema=UserContext 在编译图时声明,
      节点函数可通过 config 参数接收 UserContext
    - 无需在 state 中存储 user_id, 避免状态膨胀
    - 通过 config["configurable"]["user_id"] 等元数据传入

    字段说明:
    - user_id: 审核人 ID, 关联员工档案和审批权限
    - department: 审核人所属部门, 决定审批范围
    - role: 审核人角色, 决定审批权限级别
      - legal_staff: 法务专员, 可审核一般合同
      - legal_manager: 法务经理, 可审核中等风险合同
      - legal_director: 法务总监, 可审核高风险/重大合同
      - general_manager: 总经理, 可审批跨部门重大合同
    """

    user_id: str = "default_user"
    department: str = "法务部"
    role: str = "legal_manager"


# ── 主图状态 ──


class ContractReviewState(TypedDict):
    """合同审核全流程状态 — 从合同 OCR 到最终审核报告

    LangGraph 知识点:
    - TypedDict 是 LangGraph 图状态的标准定义方式
    - 带 Annotated 的字段使用 reducer 合并策略:
      - messages: operator.add → 消息追加 (对话累积)
      - risk_clauses: merge_dicts → dict 合并 (风险条款检测结果)
      - risk_factors: merge_dicts → dict 合并 (风险因子)
    - 不带 Annotated 的字段使用 last-write-wins 策略 (新值覆盖旧值)

    图流程 (10 个节点):
    1. contract_ocr → 合同 OCR 解析
    2. clause_extraction → 条款提取
    3. essential_check → 要素检查
    4. risk_clause_detect → 风险条款检测
    5. legal_compliance → 法律合规检查
    6. risk_assessment → 风险评估
    7. route_after_risk → 条件路由 (low → auto_approve / medium → legal_review / high → legal_director)
    8. auto_approve / legal_review / legal_director → 三路审批
    9. format_report → 格式化审核报告
    10. END

    回环:
    - legal_review 拒绝 → clause_extraction (重新提取条款, 调整风险分析)
    - legal_director 拒绝 → clause_extraction (回环路径同上)
    """

    # ── 对话消息 ──
    messages: Annotated[list[BaseMessage], operator.add]
    """对话消息列表 — 追加模式, 保留完整交互历史"""

    # ── 用户与线程 ──
    thread_id: str
    """线程 ID — LangGraph 检查点唯一标识, 用于断点续审"""

    # ── 输入 ──
    contract_input: str
    """合同输入 — 文件 URL / PDF 路径 / 合同文本"""

    # ── OCR 解析 ──
    contract_data: dict
    """OCR 解析结果 — ContractData.model_dump() 后的 dict"""

    # ── 合同类型 ──
    contract_type: str
    """合同类型 — purchase/service/lease/cooperation/employment/other, 决定后续审核规则"""

    # ── 条款提取 ──
    clauses: dict
    """条款提取结果 — key 为条款类别, value 为条款内容

    示例: {"payment": "分三期支付:预付30%,中期40%,验收30%", "breach": "违约金为合同金额的10%", ...}
    """

    # ── 要素检查 ──
    essential_check_result: dict
    """要素检查结果 — 检查是否缺少盖章、金额、付款条款等基本要素

    示例: {"missing_seal": True, "missing_amount": False, "missing_payment_terms": False, "score": 75}
    """

    # ── 风险条款检测 ──
    risk_clauses: Annotated[dict, merge_dicts]
    """风险条款检测结果 — dict 合并, key 为风险类别, value 为风险条款描述

    示例: {"unreasonable_penalty": "违约金高达合同金额的50%", "ambiguous_clause": "验收标准未明确定义"}
    """

    # ── 法律合规检查 ──
    legal_compliance_result: dict
    """法律合规检查结果 — 检查合同是否符合法律法规

    示例: {"labor_law_violation": "未包含法定最低工资保障", "tax_compliance": "已包含税务条款"}
    """

    legal_compliance_score: float
    """法律合规评分 — 0-100, 越高越合规"""

    # ── 风险评估 ──
    risk_level: str
    """风险等级 — low/medium/high, 决定审批路由:
    - low: 自动审批 (auto_approve)
    - medium: 法务审核 (legal_review)
    - high: 法务总监审批 (legal_director)
    """

    risk_factors: Annotated[dict, merge_dicts]
    """风险因子 — dict 合并, key 为风险类别, value 为风险描述和分值

    示例: {"penalty_risk": {"score": 8, "desc": "违约金过高"}, "ambiguity_risk": {"score": 5, "desc": "条款模糊"}}
    """

    risk_score: float
    """风险评分 — 0-100, 高风险越大"""

    # ── 审批 ──
    approval_decision: str
    """审批决策 — approved/rejected/needs_info"""

    approval_comment: str
    """审批意见 — 人工审核时的具体意见, 拒绝时需说明原因"""

    approver: str
    """审批人 — 审批操作的员工 ID"""

    # ── 输出 ──
    review_report: str
    """审核报告 — 格式化后的最终审核结果文本"""

    # ── 迭代 ──
    iteration: int
    """迭代次数 — legal_review 拒绝后回环到 clause_extraction 的重试轮次"""

    # ── 错误处理 ──
    error: Optional[str]
    """错误信息 — 任意节点异常时记录, 非空则该轮节点执行失败"""

    error_node: Optional[str]
    """错误节点名 — 标记哪个节点发生了错误, 便于定位和重试"""
