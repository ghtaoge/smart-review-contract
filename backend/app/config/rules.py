"""
合同智能审核系统 — 合同合规规则定义模块

本模块定义了合同审核中所有硬性合规规则及其量化判定标准。
规则体系分为以下层次：

1. RiskLevel — 风险等级枚举（warning / critical）
2. ContractRiskThreshold — 单条风险阈值定义（等级 + 数值 + 描述）
3. CONTRACT_THRESHOLDS — 全局合同风险阈值常量字典
4. ContractRuleDefinition — 单条合同合规规则定义模型
5. CONTRACT_RULES — 合同合规规则定义列表（权重总和=1.0）
6. calculate_contract_risk_score — 加权风险评分算法（输入规则检查结果 → 输出 0~100 分）
7. check_contract_compliance — 合同合规检查函数（输入合同数据 → 输出逐条规则检查结果）

合同审核特有的规则：
- missing_seal:           缺少盖章（critical，threshold=0）
- missing_amount:         缺少金额条款（critical，threshold=0）
- missing_payment_terms:  缺少付款条款（warning，threshold=0）
- risk_clause_detection:  风险条款检测（warning，threshold=0.6）
- contract_expiry_risk:   合同到期风险（warning，threshold=90天）
- abnormal_clause:        异常条款（warning，threshold=0.6）

权重设计：核心合规规则权重最高，辅助规则权重较低，总和=1.0

版权声明：开源项目，MIT License
"""

from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field


# ============================================================================
# 风险等级枚举
# ============================================================================


class RiskLevel(str, Enum):
    """
    风险等级枚举

    定义风险严重程度的两级分类：
    - WARNING:  预警级风险，提示性问题，需人工复核但不阻断流程
    - CRITICAL: 严重级风险，阻断性问题，自动拦截并强制法律审批
    """

    WARNING = "warning"   # 预警级 — 提示性问题，需人工复核
    CRITICAL = "critical"  # 严重级 — 阻断性问题，强制法律审批


# ============================================================================
# 单条风险阈值定义
# ============================================================================


class ContractRiskThreshold(BaseModel):
    """
    单条合同风险阈值定义模型

    每条合规规则对应一个 ContractRiskThreshold 对象，描述该规则的量化判定标准。

    Attributes:
        level:       风险等级（warning 或 critical）
        threshold:   阈值数值（布尔型规则threshold=0，置信度型0~1，天数型为天数）
        description: 阈值描述，中文说明阈值含义与设定依据

    Example:
        ContractRiskThreshold(
            level=RiskLevel.CRITICAL,
            threshold=0.0,
            description="缺少盖章阈值：任何缺失即触发，合同法律效力存疑"
        )
    """

    level: RiskLevel = Field(
        description="风险等级。warning=预警提示需复核，critical=阻断拦截强制法律审批。",
    )

    threshold: float = Field(
        description="规则触发的量化临界点。布尔型规则threshold=0，"
                    "置信度型0~1，天数型为天数。",
    )

    description: str = Field(
        description="阈值中文描述，包含含义、设定依据与触发处理方式。",
    )


# ============================================================================
# 全局合同风险阈值常量字典
# ============================================================================


CONTRACT_THRESHOLDS: Dict[str, ContractRiskThreshold] = {
    # ---- 缺少盖章阈值 ----
    # 业务背景：合同缺少双方盖章/签字是法律效力缺陷，属严重合规问题
    # threshold=0：布尔型规则，任何缺失即触发 critical 级风险
    # 合同盖章是法律有效性的基本要求，缺失则合同可能无效
    "missing_seal": ContractRiskThreshold(
        level=RiskLevel.CRITICAL,
        threshold=0.0,
        description="缺少盖章判定阈值：合同缺少双方盖章/签字时直接阻断。"
                    "设定依据：合同盖章是法律有效性的基本要求，缺失则合同可能无效。"
                    "threshold=0表示布尔型规则，任何缺失即触发。"
                    "触发后：阻断审核流程，要求补齐盖章后重新提交。",
    ),

    # ---- 缺少金额条款阈值 ----
    # 业务背景：合同缺少金额/价格条款是核心商业条款缺失，无法执行合同
    # threshold=0：布尔型规则，任何缺失即触发 critical 级风险
    # 金额条款是合同的核心商业条款，缺失导致合同无法执行
    "missing_amount": ContractRiskThreshold(
        level=RiskLevel.CRITICAL,
        threshold=0.0,
        description="缺少金额条款判定阈值：合同缺少金额/价格条款时直接阻断。"
                    "设定依据：金额条款是合同核心商业条款，缺失导致合同无法执行。"
                    "threshold=0表示布尔型规则，任何缺失即触发。"
                    "触发后：阻断审核流程，要求补充金额条款。",
    ),

    # ---- 缺少付款条款阈值 ----
    # 业务背景：合同缺少付款方式/时间条款影响合同执行
    # warning级：付款条款可补充约定，但需提示复核
    # threshold=0：布尔型规则，任何缺失即触发 warning 级风险
    "missing_payment_terms": ContractRiskThreshold(
        level=RiskLevel.WARNING,
        threshold=0.0,
        description="缺少付款条款判定阈值：合同缺少付款方式/时间条款时标记预警。"
                    "设定依据：付款条款可补充约定，但缺失会影响合同执行节奏。"
                    "threshold=0表示布尔型规则，任何缺失即触发。"
                    "触发后：标记预警级风险，提示人工确认付款约定。",
    ),

    # ---- 风险条款检测阈值 ----
    # 业务背景：合同中包含不利条款（单方解除权、高额违约金、免责条款等）
    # threshold=0.6：LLM判定风险置信度超过60%时标记为风险条款
    # 风险条款示例：单方解除权、高额违约金、不可抗力免责、排他性条款
    "risk_clause_detection": ContractRiskThreshold(
        level=RiskLevel.WARNING,
        threshold=0.6,
        description="风险条款检测置信度阈值：LLM判定风险置信度超过0.6时标记为风险条款。"
                    "设定依据：风险条款对合同方不利，需人工判断是否接受。"
                    "示例：单方解除权、高额违约金、不可抗力免责、排他性条款。"
                    "触发后：标记预警级风险，提示法律审核人员关注。",
    ),

    # ---- 合同到期风险阈值 ----
    # 业务背景：合同即将到期或已过期需续签/重新审核
    # threshold=90天：合同到期前90天触发预警，提前准备续签
    # 过期合同涉及自动续约条款/终止义务等法律风险
    "contract_expiry_risk": ContractRiskThreshold(
        level=RiskLevel.WARNING,
        threshold=90.0,
        description="合同到期风险天数阈值：合同到期前90天触发预警。"
                    "设定依据：提前90天准备续签，避免合同到期后法律风险。"
                    "过期合同涉及自动续约条款/终止义务等法律风险。"
                    "触发后：标记预警级风险，提示准备续签或终止。",
    ),

    # ---- 异常条款阈值 ----
    # 业务背景：合同中出现不常见的异常条款组合需人工判断
    # threshold=0.6：LLM判定异常置信度超过60%时标记为异常条款
    # 异常条款示例：过度限制性条款、不可协商条款、与行业惯例不符条款
    "abnormal_clause": ContractRiskThreshold(
        level=RiskLevel.WARNING,
        threshold=0.6,
        description="异常条款判定置信度阈值：LLM判定异常置信度超过0.6时标记为异常条款。"
                    "设定依据：异常条款通常与行业惯例不符，需人工判断合理性。"
                    "示例：过度限制性条款、不可协商条款、与行业惯例不符条款。"
                    "触发后：标记预警级风险，需法律审核人员确认。",
    ),
}


# ============================================================================
# 合同合规规则定义列表
# ============================================================================


class ContractRuleDefinition(BaseModel):
    """
    单条合同合规规则定义

    Attributes:
        name:             规则名称（唯一标识），需与 CONTRACT_THRESHOLDS 字典键一致
        description:      规则中文描述
        check_function_name: 对应检查函数名，在 check_contract_compliance 中实现
        weight:           规则权重（0~1），用于风险评分加权计算
        severity_levels:   规则的严重等级映射
    """

    name: str = Field(
        description="规则唯一标识名称，与 CONTRACT_THRESHOLDS 字典键对应。",
    )

    description: str = Field(
        description="规则中文描述，说明检查内容与业务意义。",
    )

    check_function_name: str = Field(
        description="对应检查函数名，命名约定 _check_{规则名}。",
    )

    weight: float = Field(
        ge=0.0,
        le=1.0,
        description="规则权重(0~1)，核心合规规则权重高，辅助规则权重低。",
    )

    severity_levels: Dict[str, str] = Field(
        description="规则严重等级映射，描述触发条件与对应的 warning/critical 级别。",
    )


# CONTRACT_RULES — 所有合同合规规则的完整定义列表
# 权重总和 = 0.30 + 0.25 + 0.15 + 0.15 + 0.10 + 0.05 = 1.0（确保评分范围 0~100）
# 规则顺序按权重从高到低排列
CONTRACT_RULES: List[ContractRuleDefinition] = [
    # 1. 缺少盖章 — 最高权重规则（0.30）
    # 业务意义：合同缺少盖章是法律效力缺陷，属最严重合规问题
    # 权重 0.30：一旦缺少盖章，风险评分将显著上升
    ContractRuleDefinition(
        name="missing_seal",
        description="缺少盖章检查：验证合同是否包含双方盖章/签字。"
                    "合同盖章是法律有效性的基本要求，缺失则合同可能无效。",
        check_function_name="_check_missing_seal",
        weight=0.30,
        severity_levels={
            "缺少双方盖章": "critical",   # 双方均无盖章 → 严重风险
            "缺少一方盖章": "warning",    # 一方未盖章 → 预警风险
        },
    ),

    # 2. 缺少金额条款 — 高权重规则（0.25）
    # 业务意义：金额条款是合同核心商业条款，缺失导致合同无法执行
    # 权重 0.25：金额条款缺失直接阻断审核流程
    ContractRuleDefinition(
        name="missing_amount",
        description="缺少金额条款检查：验证合同是否包含金额/价格条款。"
                    "金额条款是合同核心商业条款，缺失导致合同无法执行。",
        check_function_name="_check_missing_amount",
        weight=0.25,
        severity_levels={
            "缺少金额条款": "critical",   # 完全缺失 → 严重风险
            "金额条款不完整": "warning",  # 部分缺失 → 预警风险
        },
    ),

    # 3. 缺少付款条款 — 中权重规则（0.15）
    # 业务意义：付款条款缺失影响合同执行，但可补充约定
    # 权重 0.15：付款条款属于辅助条款，风险相对较低
    ContractRuleDefinition(
        name="missing_payment_terms",
        description="缺少付款条款检查：验证合同是否包含付款方式/时间条款。"
                    "付款条款可补充约定，但缺失会影响合同执行节奏。",
        check_function_name="_check_missing_payment_terms",
        weight=0.15,
        severity_levels={
            "缺少付款方式": "warning",    # 缺少付款方式 → 预警
            "缺少付款时间": "warning",    # 缺少付款时间 → 预警
        },
    ),

    # 4. 风险条款检测 — 中权重规则（0.15）
    # 业务意义：风险条款对合同方不利，需法律审核人员关注
    # 权重 0.15：风险条款需人工判断是否接受
    ContractRuleDefinition(
        name="risk_clause_detection",
        description="风险条款检测：检查合同中是否包含不利条款。"
                    "如单方解除权、高额违约金、不可抗力免责等风险条款。",
        check_function_name="_check_risk_clause_detection",
        weight=0.15,
        severity_levels={
            "置信度>=0.8": "critical",    # 高置信度风险条款 → 严重
            "置信度>=0.6且<0.8": "warning", # 中置信度风险条款 → 预警
        },
    ),

    # 5. 合同到期风险 — 低权重规则（0.10）
    # 业务意义：合同即将到期或已过期需续签/重新审核
    # 权重 0.10：到期风险可通过续签解决，影响相对较小
    ContractRuleDefinition(
        name="contract_expiry_risk",
        description="合同到期风险检查：验证合同是否即将到期或已过期。"
                    "到期前90天触发预警，过期合同涉及续签/终止义务风险。",
        check_function_name="_check_contract_expiry_risk",
        weight=0.10,
        severity_levels={
            "已过期": "critical",           # 已过期合同 → 严重风险
            "90天内到期": "warning",        # 即将到期 → 预警风险
        },
    ),

    # 6. 异常条款 — 低权重规则（0.05）
    # 业务意义：异常条款需人工判断合理性
    # 权重 0.05：异常条款影响较小，需法律人员判断
    ContractRuleDefinition(
        name="abnormal_clause",
        description="异常条款检查：检查合同中是否存在不常见的异常条款组合。"
                    "如过度限制性条款、与行业惯例不符条款等。",
        check_function_name="_check_abnormal_clause",
        weight=0.05,
        severity_levels={
            "置信度>=0.8": "critical",    # 高置信度异常 → 严重
            "置信度>=0.6且<0.8": "warning", # 中置信度异常 → 预警
        },
    ),
]


# ============================================================================
# 加权风险评分算法
# ============================================================================


def calculate_contract_risk_score(rule_results: Dict[str, Dict[str, Any]]) -> float:
    """
    加权风险评分算法

    根据各合规规则的检查结果，计算综合风险评分（0~100 分）。
    评分越高表示风险越大，0 分表示完全合规，100 分表示存在严重违规。

    算法公式：
        risk_score = Σ(规则权重 × 规则严重度系数 × 规则违规程度)

    评分分级标准（用于审批路由）：
    - 0~20：低风险 → 自动通过（auto_approve）
    - 20~50：中风险 → 法务审核（legal_review）
    - 50~80：高风险 → 法务总监审批（legal_director）
    - 80~100：极高风险 → 阻断合同签署

    Args:
        rule_results: 各规则检查结果字典，格式：
            {
                "missing_seal": {
                    "passed": False,
                    "severity": "critical",
                    "detail": "合同缺少双方盖章",
                    "deviation": 1.0
                },
                ...
            }

    Returns:
        float: 综合风险评分（0~100），越高表示风险越大
    """

    # 严重度系数映射
    severity_coefficients: Dict[str, float] = {
        "critical": 1.0,
        "warning": 0.6,
        "passed": 0.0,
    }

    # 规则权重查找表
    weight_map: Dict[str, float] = {
        rule.name: rule.weight for rule in CONTRACT_RULES
    }

    total_score: float = 0.0

    for rule_name, result in rule_results.items():
        weight = weight_map.get(rule_name, 0.1)
        severity = result.get("severity", "warning")
        coefficient = severity_coefficients.get(severity, 0.0)

        passed = result.get("passed", False)
        if passed:
            violation_degree = 0.0
        else:
            deviation = result.get("deviation", 1.0)
            violation_degree = min(0.5 + deviation * 0.5, 1.0)

        rule_score = weight * coefficient * violation_degree
        total_score += rule_score

    # 映射到 0~100 范围
    final_score = round(total_score * 100, 1)
    final_score = max(0.0, min(100.0, final_score))

    return final_score


# ============================================================================
# 各规则检查函数实现
# ============================================================================


def _check_missing_seal(contract_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    检查合同是否缺少盖章

    业务逻辑：
    1. 检查甲方盖章状态
    2. 检查乙方盖章状态
    3. 双方均未盖章 → critical（法律效力严重缺陷）
    4. 一方未盖章 → warning（需补齐）

    Args:
        contract_data: 合同数据字典，需包含：
            - has_party_a_seal: bool — 甲方是否盖章
            - has_party_b_seal: bool — 乙方是否盖章

    Returns:
        规则检查结果字典
    """
    has_party_a_seal = contract_data.get("has_party_a_seal", False)
    has_party_b_seal = contract_data.get("has_party_b_seal", False)

    if has_party_a_seal and has_party_b_seal:
        return {
            "passed": True,
            "severity": "passed",
            "detail": "合同双方均已盖章/签字，法律效力完整",
            "deviation": 0.0,
        }

    if not has_party_a_seal and not has_party_b_seal:
        return {
            "passed": False,
            "severity": "critical",
            "detail": "合同缺少双方盖章/签字，法律效力存疑，合同可能无效",
            "deviation": 1.0,
        }

    missing_party = "甲方" if not has_party_a_seal else "乙方"
    return {
        "passed": False,
        "severity": "warning",
        "detail": f"合同缺少{missing_party}盖章/签字，需补齐以确保法律效力完整",
        "deviation": 0.5,
    }


def _check_missing_amount(contract_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    检查合同是否缺少金额条款

    业务逻辑：
    1. 检查合同是否包含金额/价格条款
    2. 完全缺失 → critical（核心商业条款缺失）
    3. 金额不完整（只有总价没有单价等） → warning

    Args:
        contract_data: 合同数据字典，需包含：
            - has_amount_clause: bool — 是否有金额条款
            - amount_completeness: float — 金额条款完整度（0~1）

    Returns:
        规则检查结果字典
    """
    has_amount_clause = contract_data.get("has_amount_clause", False)
    amount_completeness = contract_data.get("amount_completeness", 0.0)

    if not has_amount_clause:
        return {
            "passed": False,
            "severity": "critical",
            "detail": "合同缺少金额/价格条款，核心商业条款缺失导致合同无法执行",
            "deviation": 1.0,
        }

    if amount_completeness >= 0.8:
        return {
            "passed": True,
            "severity": "passed",
            "detail": f"合同金额条款完整（完整度{amount_completeness:.0%}），合规通过",
            "deviation": 0.0,
        }

    deviation = 1.0 - amount_completeness
    return {
        "passed": False,
        "severity": "warning",
        "detail": f"合同金额条款不完整（完整度{amount_completeness:.0%}），"
                  f"部分金额信息缺失需补充",
        "deviation": round(deviation, 2),
    }


def _check_missing_payment_terms(contract_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    检查合同是否缺少付款条款

    Args:
        contract_data: 合同数据字典，需包含：
            - has_payment_method: bool — 是否有付款方式
            - has_payment_schedule: bool — 是否有付款时间

    Returns:
        规则检查结果字典
    """
    has_payment_method = contract_data.get("has_payment_method", False)
    has_payment_schedule = contract_data.get("has_payment_schedule", False)

    if has_payment_method and has_payment_schedule:
        return {
            "passed": True,
            "severity": "passed",
            "detail": "合同付款条款完整（付款方式+付款时间均已约定）",
            "deviation": 0.0,
        }

    missing_items: List[str] = []
    if not has_payment_method:
        missing_items.append("付款方式")
    if not has_payment_schedule:
        missing_items.append("付款时间")

    return {
        "passed": False,
        "severity": "warning",
        "detail": f"合同缺少付款条款：{', '.join(missing_items)}。"
                  f"可补充约定但需人工确认",
        "deviation": 0.5,
    }


def _check_risk_clause_detection(contract_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    检查合同是否包含风险条款

    Args:
        contract_data: 合同数据字典，需包含：
            - risk_clause_confidence: float — LLM判定风险置信度
            - risk_clause_types: list — 检测到的风险条款类型列表

    Returns:
        规则检查结果字典
    """
    risk_confidence = contract_data.get("risk_clause_confidence", 0.0)
    risk_types = contract_data.get("risk_clause_types", [])
    threshold = CONTRACT_THRESHOLDS["risk_clause_detection"].threshold

    if risk_confidence < threshold:
        return {
            "passed": True,
            "severity": "passed",
            "detail": f"合同风险条款检测置信度{risk_confidence:.2f}低于阈值{threshold}，合规通过",
            "deviation": 0.0,
        }

    if risk_confidence >= 0.8:
        return {
            "passed": False,
            "severity": "critical",
            "detail": f"合同包含高风险条款（置信度{risk_confidence:.2f}）：{', '.join(risk_types)}，"
                      f"可能对合同方不利，需法律审核人员重点关注",
            "deviation": round(risk_confidence, 2),
        }

    return {
        "passed": False,
        "severity": "warning",
        "detail": f"合同包含疑似风险条款（置信度{risk_confidence:.2f}）：{', '.join(risk_types)}，"
                  f"需法律审核人员确认是否接受",
        "deviation": round(risk_confidence, 2),
    }


def _check_contract_expiry_risk(contract_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    检查合同到期风险

    Args:
        contract_data: 合同数据字典，需包含：
            - expiry_date: str — 合同到期日期（YYYY-MM-DD）
            - current_date: str — 当前日期（YYYY-MM-DD）

    Returns:
        规则检查结果字典
    """
    from datetime import datetime

    expiry_date_str = contract_data.get("expiry_date", "")
    current_date_str = contract_data.get("current_date", "")

    if not expiry_date_str:
        return {
            "passed": False,
            "severity": "warning",
            "detail": "合同到期日期缺失，无法进行到期风险检查，需人工核查",
            "deviation": 0.5,
        }

    try:
        expiry_date = datetime.strptime(expiry_date_str, "%Y-%m-%d")
        current_date = datetime.strptime(current_date_str, "%Y-%m-%d") if current_date_str else datetime.utcnow()
    except ValueError:
        return {
            "passed": False,
            "severity": "warning",
            "detail": f"日期格式异常，需人工核查",
            "deviation": 0.3,
        }

    days_remaining = (expiry_date - current_date).days
    threshold_days = CONTRACT_THRESHOLDS["contract_expiry_risk"].threshold

    if days_remaining < 0:
        return {
            "passed": False,
            "severity": "critical",
            "detail": f"合同已过期{abs(days_remaining)}天，涉及续签/终止义务法律风险",
            "deviation": min(abs(days_remaining) / threshold_days, 1.0),
        }

    if days_remaining <= threshold_days:
        deviation = 1.0 - days_remaining / threshold_days
        return {
            "passed": False,
            "severity": "warning",
            "detail": f"合同{days_remaining}天后到期，低于预警阈值{threshold_days:.0f}天，"
                      f"需准备续签或终止",
            "deviation": round(deviation, 2),
        }

    return {
        "passed": True,
        "severity": "passed",
        "detail": f"合同{days_remaining}天后到期，在安全范围内",
        "deviation": 0.0,
    }


def _check_abnormal_clause(contract_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    检查合同是否包含异常条款

    Args:
        contract_data: 合同数据字典，需包含：
            - abnormal_confidence: float — LLM判定异常置信度
            - abnormal_clause_types: list — 异常条款类型列表

    Returns:
        规则检查结果字典
    """
    abnormal_confidence = contract_data.get("abnormal_confidence", 0.0)
    abnormal_types = contract_data.get("abnormal_clause_types", [])
    threshold = CONTRACT_THRESHOLDS["abnormal_clause"].threshold

    if abnormal_confidence < threshold:
        return {
            "passed": True,
            "severity": "passed",
            "detail": f"合同异常条款置信度{abnormal_confidence:.2f}低于阈值{threshold}，合规通过",
            "deviation": 0.0,
        }

    if abnormal_confidence >= 0.8:
        return {
            "passed": False,
            "severity": "critical",
            "detail": f"合同包含高置信度异常条款（{abnormal_confidence:.2f}）："
                      f"{', '.join(abnormal_types)}，可能影响合同公平性",
            "deviation": round(abnormal_confidence, 2),
        }

    return {
        "passed": False,
        "severity": "warning",
        "detail": f"合同包含疑似异常条款（置信度{abnormal_confidence:.2f}）："
                  f"{', '.join(abnormal_types)}，需法律审核人员确认合理性",
        "deviation": round(abnormal_confidence, 2),
    }


# 规则检查函数映射表
_RULE_CHECK_FUNCTIONS: Dict[str, Callable] = {
    "_check_missing_seal": _check_missing_seal,
    "_check_missing_amount": _check_missing_amount,
    "_check_missing_payment_terms": _check_missing_payment_terms,
    "_check_risk_clause_detection": _check_risk_clause_detection,
    "_check_contract_expiry_risk": _check_contract_expiry_risk,
    "_check_abnormal_clause": _check_abnormal_clause,
}


# ============================================================================
# 合同合规综合检查函数
# ============================================================================


def check_contract_compliance(contract_data: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """
    合同合规综合检查函数

    对合同数据执行所有合规规则检查，返回逐条规则检查结果。

    Args:
        contract_data: 合同数据字典，包含所有规则检查所需的字段。
            必须字段：
              - has_party_a_seal: bool — 甲方是否盖章
              - has_party_b_seal: bool — 乙方是否盖章
              - has_amount_clause: bool — 是否有金额条款
            可选字段（根据检查需要）：
              - amount_completeness: float — 金额条款完整度
              - has_payment_method: bool — 是否有付款方式
              - has_payment_schedule: bool — 是否有付款时间
              - risk_clause_confidence: float — 风险条款置信度
              - risk_clause_types: list — 风险条款类型
              - expiry_date: str — 合同到期日期
              - current_date: str — 当前日期
              - abnormal_confidence: float — 异常条款置信度
              - abnormal_clause_types: list — 异常条款类型

    Returns:
        Dict[str, Dict[str, Any]]: 各规则检查结果字典

    Example:
        contract = {
            "has_party_a_seal": True,
            "has_party_b_seal": False,
            "has_amount_clause": True,
            "amount_completeness": 0.9,
            "has_payment_method": True,
            "has_payment_schedule": False,
            "risk_clause_confidence": 0.3,
            "expiry_date": "2026-12-31",
        }
        results = check_contract_compliance(contract)
        # results["missing_seal"]["passed"] == False (warning)
    """
    compliance_results: Dict[str, Dict[str, Any]] = {}

    for rule in CONTRACT_RULES:
        check_func = _RULE_CHECK_FUNCTIONS.get(rule.check_function_name)

        if check_func is not None:
            result = check_func(contract_data)
            compliance_results[rule.name] = result
        else:
            compliance_results[rule.name] = {
                "passed": False,
                "severity": "warning",
                "detail": f"规则'{rule.name}'的检查函数'{rule.check_function_name}'未定义，"
                          f"无法自动检查，需人工审核",
                "deviation": 0.5,
            }

    return compliance_results
