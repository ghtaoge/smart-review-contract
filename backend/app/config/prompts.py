"""
合同智能审核系统 — Prompt 模板模块

本模块定义了合同审核场景中所有 LLM Prompt 模板。
每个 Prompt 模板包含模板字符串（含变量占位符）和详细的中文注释。

Prompt 设计原则：
- 所有 Prompt 使用中文编写，与合同审核业务场景紧密贴合
- 占位符使用 {variable} 格式，仅占位符使用花括号
- 每条 Prompt 明确指定推荐 LLM 模型与调用时机
- Prompt 内容遵循"结构化输出"原则，要求 LLM 返回 JSON

模块包含以下 Prompt 模板（对应 LangGraph 图节点流程）：
- CONTRACT_OCR_PARSE    — 合同 OCR 文本解析（contract_ocr 节点）
- CLAUSE_EXTRACTION     — 合同条款提取（clause_extraction 节点）
- ESSENTIAL_CHECK       — 必备条款检查（essential_check 节点）
- RISK_CLAUSE_DETECT    — 风险条款检测（risk_clause_detect 节点）
- LEGAL_COMPLIANCE       — 法律合规检查（legal_compliance 节点）
- RISK_ASSESSMENT        — 风险评估与审批路由（risk_assessment 节点）

版权声明：开源项目，MIT License
"""

import re
from typing import Dict, List


# ============================================================================
# 合同 OCR 文本解析 Prompt
# ============================================================================
# 对应节点：contract_ocr
# 推荐模型：豆包/Doubao（OCR辅助与结构化提取）
# 温度建议：0.2（结构化提取需要中等确定性）
#
# 占位符说明：
# {ocr_text}  — OCR 从合同文件中提取的原始文字内容
CONTRACT_OCR_PARSE: str = """
你是一个专业的合同文本解析专家，负责将 OCR 从合同文件中提取的原始文字内容，
转换为结构化的合同信息，供后续条款提取与合规审查使用。

## 任务说明

请根据 OCR 提取的合同原始文字内容，识别并提取以下关键信息：
1. 合同基本信息（标题、编号、类型）
2. 合同主体信息（甲方、乙方、签署人）
3. 合同时间信息（签署日期、生效日期、到期日期）
4. 合同金额信息（总金额、付款方式、付款时间）
5. 合同条款结构（条款编号、条款标题、条款内容概要）

## OCR 提取的原始文字内容

{ocr_text}

## 输出要求

请返回如下 JSON 格式（仅返回 JSON，不要包含其他文字）：

```json
{
    "contract_title": "合同标题",
    "contract_number": "合同编号",
    "contract_type": "合同类型（采购/销售/服务/租赁/劳动合同/合作协议等）",
    "party_a": {
        "name": "甲方名称",
        "representative": "甲方签署人",
        "seal_detected": true或false
    },
    "party_b": {
        "name": "乙方名称",
        "representative": "乙方签署人",
        "seal_detected": true或false
    },
    "signing_date": "签署日期（YYYY-MM-DD）",
    "effective_date": "生效日期（YYYY-MM-DD）",
    "expiry_date": "到期日期（YYYY-MM-DD）",
    "total_amount": 合同总金额（数字，无单位）,
    "payment_method": "付款方式描述",
    "payment_schedule": "付款时间节点描述",
    "clause_structure": [
        {
            "clause_number": "条款编号",
            "clause_title": "条款标题",
            "clause_summary": "条款内容概要（50字以内）"
        }
    ],
    "ocr_confidence": OCR识别置信度（0~1）,
    "parsing_notes": "解析过程中的备注说明"
}
```

## 解析注意事项

1. 合同标题通常出现在文件开头，格式如"XX合同"或"关于XX的协议"
2. 甲乙方信息通常在合同开头段落，注意区分甲方和乙方
3. 盖章检测：OCR文字中出现"盖章""签章""印章"等关键词视为盖章迹象
4. 金额信息可能分散在多个条款中，需汇总为总金额
5. 条款编号格式多样：第一条、1.1、第一章等，均需识别
6. 若OCR文字质量较差，在 parsing_notes 中标注需要人工复核的部分
"""


# ============================================================================
# 合同条款提取 Prompt
# ============================================================================
# 对应节点：clause_extraction
# 推荐模型：DeepSeek（核心任务，条款提取精度要求高）
# 温度建议：0.1（提取任务需要确定性输出）
#
# 占位符说明：
# {contract_text}  — 合同完整文本内容（来自 OCR 解析后的结构化文本）
# {clause_types}   — 需要提取的条款类型列表
CLAUSE_EXTRACTION: str = """
你是一个专业的合同条款分析专家，负责从合同文本中提取各类关键条款，
为后续合规审查和风险评估提供结构化条款数据。

## 任务说明

请根据合同完整文本内容，提取以下类型的条款信息，并评估每个条款的风险倾向。
每个条款需标记：是否属于必备条款、风险等级、对哪一方有利。

## 需要提取的条款类型

{clause_types}

## 合同完整文本内容

{contract_text}

## 输出要求

请返回如下 JSON 格式（仅返回 JSON，不要包含其他文字）：

```json
{
    "essential_clauses": {
        "has_amount_clause": true或false,
        "has_payment_terms": true或false,
        "has_delivery_terms": true或false,
        "has_warranty_terms": true或false,
        "has_confidentiality_terms": true或false,
        "has_dispute_resolution": true或false,
        "has_termination_terms": true或false,
        "amount_completeness": 金额条款完整度（0~1）
    },
    "extracted_clauses": [
        {
            "clause_number": "条款编号",
            "clause_type": "条款类型分类",
            "clause_title": "条款标题",
            "clause_content": "条款完整内容",
            "is_essential": true或false,
            "risk_level": "none/low/medium/high",
            "beneficial_to": "甲方/乙方/双方/不确定",
            "risk_description": "风险描述（如有风险则说明）"
        }
    ],
    "payment_terms": {
        "payment_method": "付款方式",
        "payment_schedule": "付款时间节点",
        "has_payment_method": true或false,
        "has_payment_schedule": true或false
    },
    "extraction_summary": {
        "total_clauses": 提取到的条款总数,
        "essential_coverage": 必备条款覆盖率（0~1）,
        "risk_clause_count": 风险条款数量
    }
}
```

## 条款提取注意事项

1. 必备条款定义：金额、付款、交付、保密、争议解决、终止等核心条款
2. 条款类型分类参照合同法规定和行业惯例
3. risk_level 为 none 表示无风险，low 表示轻微风险，medium 表示中等风险，high 表示高风险
4. beneficial_to 表示条款对哪一方更有利 —— 均衡合同双方利益对等是合规重要指标
5. 若条款表述模糊或存在歧义，在 risk_description 中标注需人工确认
"""


# ============================================================================
# 必备条款检查 Prompt
# ============================================================================
# 对应节点：essential_check
# 推荐模型：DeepSeek（核心合规检查任务）
# 温度建议：0.1（合规检查需要确定性输出）
#
# 占位符说明：
# {clause_extraction_result}  — 条款提取结果（JSON格式）
# {essential_clause_list}     — 必备条款清单
ESSENTIAL_CHECK: str = """
你是一个专业的合同合规检查专家，负责检查合同是否包含所有必备条款。
必备条款缺失将导致合同无法有效执行或法律效力存疑。

## 任务说明

请根据条款提取结果，逐项检查必备条款是否齐全，并评估缺失条款的风险严重程度。

## 必备条款清单

{essential_clause_list}

## 条款提取结果

{clause_extraction_result}

## 输出要求

请返回如下 JSON 格式（仅返回 JSON，不要包含其他文字）：

```json
{
    "check_results": [
        {
            "clause_type": "条款类型",
            "is_present": true或false,
            "completeness": 完整度（0~1）,
            "severity": "passed/warning/critical",
            "detail": "检查结果详细描述",
            "recommendation": "缺失时的建议处理方式"
        }
    ],
    "overall_assessment": {
        "essential_coverage": 必备条款覆盖率（0~1）,
        "critical_missing": ["严重缺失的条款列表"],
        "warning_missing": ["预警缺失的条款列表"],
        "all_present": true或false
    }
}
```

## 检查注意事项

1. 金额条款和盖章是法律效力基础，缺失直接判定为 critical
2. 付款条款缺失可补充约定，判定为 warning
3. 完整度低于 0.8 的条款视为"不完整"，需补充
4. 必备条款全部齐全且完整度>=0.8时，整体评估为合规通过
"""


# ============================================================================
# 风险条款检测 Prompt
# ============================================================================
# 对应节点：risk_clause_detect
# 推荐模型：DeepSeek（风险检测需要强推理能力）
# 温度建议：0.1（风险检测需要确定性输出）
#
# 占位符说明：
# {contract_clauses}  — 合同提取的条款内容（JSON格式）
# {risk_clause_types} — 需要检测的风险条款类型列表
RISK_CLAUSE_DETECT: str = """
你是一个专业的合同风险条款检测专家，负责识别合同中可能对合同方不利的风险条款。

## 任务说明

请根据合同条款内容，检测以下类型的风险条款，并给出每个风险条款的置信度评分。

## 需检测的风险条款类型

{risk_clause_types}

风险条款类型说明：
- 单方解除权：一方可无条件解除合同，另一方无同等权利
- 高额违约金：违约金比例远超行业惯例（通常超过合同金额30%）
- 不可抗力免责：免责范围过于宽泛，实质免除一方主要义务
- 排他性条款：限制一方与第三方合作，限制商业自由
- 知识产权转让：强制转让知识产权而非授权使用
- 保密条款过宽：保密范围超出必要限度，期限过长
- 争议解决不利：管辖法院或仲裁机构对一方明显不利
- 质量标准缺失：未明确质量标准导致验收争议
- 付款条件苛刻：付款条件对一方明显不利

## 合同条款内容

{contract_clauses}

## 输出要求

请返回如下 JSON 格式（仅返回 JSON，不要包含其他文字）：

```json
{
    "risk_clauses": [
        {
            "clause_number": "条款编号",
            "risk_type": "风险类型",
            "confidence": 置信度（0~1）,
            "severity": "warning/critical",
            "description": "风险条款描述",
            "impact": "对合同方的影响分析",
            "suggestion": "修改建议"
        }
    ],
    "overall_risk_confidence": 整体风险置信度（0~1）,
    "risk_clause_types_detected": ["检测到的风险条款类型列表"],
    "risk_summary": "风险条款总体评估摘要"
}
```

## 检测注意事项

1. 置信度 >= 0.8 的风险条款判定为 critical（严重风险）
2. 置信度 >= 0.6 且 < 0.8 的风险条款判定为 warning（预警风险）
3. 置信度 < 0.6 的条款视为无风险
4. 合同双方权利义务对等是重要判断标准 —— 单方权利过强属于风险
5. 检测结果需引用条款原文作为证据，不做无据推测
"""


# ============================================================================
# 法律合规检查 Prompt
# ============================================================================
# 对应节点：legal_compliance
# 推荐模型：DeepSeek（法律合规需要强推理和知识储备）
# 温度建议：0.1（合规判定需要确定性输出）
#
# 占位符说明：
# {contract_data}    — 合同基本信息与条款数据（JSON格式）
# {risk_detection}   — 风险条款检测结果（JSON格式）
# {essential_check}  — 必备条款检查结果（JSON格式）
# {law_references}   — 相关法律条文参考列表
LEGAL_COMPLIANCE: str = """
你是一个专业的法律合规审查专家，拥有丰富的合同法律审查经验。
请根据合同数据、风险检测结果和必备条款检查结果，进行全面的法律合规审查。

## 任务说明

你需要对这份合同进行以下法律合规审查：
1. 合同法律有效性审查（盖章、签字、形式要件）
2. 合同法必备条款合规（参照合同法规定）
3. 条款公平性审查（双方权利义务是否对等）
4. 法律风险条款合规（是否违反法律法规强制性规定）
5. 行业特殊合规要求（特定行业的监管要求）

## 合同数据

{contract_data}

## 风险条款检测结果

{risk_detection}

## 必备条款检查结果

{essential_check}

## 相关法律条文参考

{law_references}

## 输出要求

请返回如下 JSON 格式（仅返回 JSON，不要包含其他文字）：

```json
{
    "legal_validity": {
        "is_valid": true或false,
        "form_requirements_met": true或false,
        "seal_and_signature": "盖章签字状态描述",
        "validity_issues": ["法律效力问题列表"]
    },
    "mandatory_compliance": {
        "compliant": true或false,
        "violations": [
            {
                "law_reference": "违反的法律条文",
                "clause_involved": "涉及的合同条款",
                "violation_type": "违反类型",
                "severity": "critical/warning",
                "description": "违反描述"
            }
        ]
    },
    "fairness_check": {
        "is_balanced": true或false,
        "unbalanced_clauses": ["权利义务不对等的条款列表"],
        "dominant_party": "占优势的一方（甲方/乙方/双方对等）"
    },
    "industry_compliance": {
        "industry": "所属行业",
        "compliant": true或false,
        "special_requirements": ["行业特殊合规要求列表"]
    },
    "overall_compliance": {
        "compliance_score": 合规评分（0~100）,
        "level": "compliant/partially_compliant/non_compliant",
        "summary": "合规审查总体评估摘要"
    }
}
```

## 合规审查注意事项

1. 合同法律有效性是基础 —— 缺少盖章/签字直接影响效力
2. 合同法必备条款（标的、数量、质量、价款、期限、违约责任等）必须齐全
3. 格式合同中的不公平条款可能违反消费者权益保护法
4. 特定行业（金融/医疗/建筑等）有额外合规要求
5. 所有合规判定需引用具体法律条文作为依据
"""


# ============================================================================
# 风险评估与审批路由 Prompt
# ============================================================================
# 对应节点：risk_assessment
# 推荐模型：DeepSeek（风险评估需要强推理能力）
# 温度建议：0.1（风险评估需要确定性输出）
#
# 占位符说明：
# {compliance_result}    — 法律合规检查结果（JSON格式）
# {essential_check}      — 必备条款检查结果（JSON格式）
# {risk_detection}       — 风险条款检测结果（JSON格式）
# {contract_metadata}    — 合同元数据（金额、类型、甲乙方等）
RISK_ASSESSMENT: str = """
你是一个专业的合同风险评估专家，负责综合所有审核结果，给出最终风险评估和审批路由建议。

## 任务说明

请根据法律合规检查结果、必备条款检查结果和风险条款检测结果，
综合评估合同的整体风险水平，并给出审批路由建议。

风险评估维度：
1. 法律有效性风险 —— 合同法律效力是否完整
2. 必备条款风险 —— 核心条款是否齐全
3. 条款公平性风险 —— 双方权利义务是否对等
4. 法律合规风险 —— 是否违反法律法规
5. 商业风险 —— 金额、付款条件等商业条款风险
6. 行业合规风险 —— 行业特定合规要求

审批路由标准：
- 风险评分 0~20 → auto_approve（自动通过）
- 风险评分 20~50 → legal_review（法务审核，可interrupt等待法务意见）
- 风险评分 50~80 → legal_director（法务总监审批，interrupt等待总监决策）
- 风险评分 80~100 → 阻断合同签署

## 法律合规检查结果

{compliance_result}

## 必备条款检查结果

{essential_check}

## 风险条款检测结果

{risk_detection}

## 合同元数据

{contract_metadata}

## 输出要求

请返回如下 JSON 格式（仅返回 JSON，不要包含其他文字）：

```json
{
    "risk_score": 风险评分（0~100）,
    "risk_level": "low/medium/high/critical",
    "risk_dimensions": [
        {
            "dimension": "风险维度名称",
            "score": 维度评分（0~100）,
            "level": "low/medium/high/critical",
            "description": "维度风险描述",
            "evidence": "支持风险判断的证据"
        }
    ],
    "approval_route": {
        "route": "auto_approve/legal_review/legal_director/reject",
        "reason": "路由决策原因",
        "required_actions": ["审批前需执行的操作列表"],
        "estimated_review_time": "预估审核时间"
    },
    "risk_summary": {
        "critical_risks": ["严重风险列表"],
        "warning_risks": ["预警风险列表"],
        "overall_summary": "整体风险评估摘要（3~5句话）"
    },
    "recommendations": [
        {
            "category": "建议类别",
            "priority": "high/medium/low",
            "description": "建议描述",
            "action": "建议执行的具体操作"
        }
    ]
}
```

## 风险评估注意事项

1. 评分需与实际风险项严重程度一致 —— 仅有warning级风险时评分不应超过50
2. approval_route 需与 risk_level 对应：low→auto_approve，critical→reject
3. 法律有效性缺陷（缺少盖章）是最高优先级风险
4. 多个风险维度之间可能存在关联，需综合分析
5. 建议必须具体可操作，避免模糊表述
"""


# ============================================================================
# Prompt 模板管理工具函数
# ============================================================================


_REGISTERED_PLACEHOLDERS: Dict[str, List[str]] = {
    "contract_ocr_parse": ["ocr_text"],
    "clause_extraction": ["contract_text", "clause_types"],
    "essential_check": ["clause_extraction_result", "essential_clause_list"],
    "risk_clause_detect": ["contract_clauses", "risk_clause_types"],
    "legal_compliance": ["contract_data", "risk_detection", "essential_check", "law_references"],
    "risk_assessment": ["compliance_result", "essential_check", "risk_detection", "contract_metadata"],
}


def get_prompt_template(template_name: str) -> str:
    """
    获取指定名称的 Prompt 模板

    Args:
        template_name: Prompt 模板名称，可选值：
            - "contract_ocr_parse" — 合同 OCR 文本解析
            - "clause_extraction"  — 合同条款提取
            - "essential_check"   — 必备条款检查
            - "risk_clause_detect" — 风险条款检测
            - "legal_compliance"  — 法律合规检查
            - "risk_assessment"   — 风险评估与审批路由

    Returns:
        str: 对应的 Prompt 模板字符串

    Raises:
        ValueError: 若 template_name 不在支持列表中
    """
    _TEMPLATE_MAP: Dict[str, str] = {
        "contract_ocr_parse": CONTRACT_OCR_PARSE,
        "clause_extraction": CLAUSE_EXTRACTION,
        "essential_check": ESSENTIAL_CHECK,
        "risk_clause_detect": RISK_CLAUSE_DETECT,
        "legal_compliance": LEGAL_COMPLIANCE,
        "risk_assessment": RISK_ASSESSMENT,
    }

    template = _TEMPLATE_MAP.get(template_name)
    if template is None:
        supported_names = list(_TEMPLATE_MAP.keys())
        raise ValueError(
            f"Prompt 模板名称 '{template_name}' 不存在。"
            f"可选值：{supported_names}。"
        )

    return template


def format_prompt(template_name: str, **kwargs: str) -> str:
    """
    格式化 Prompt 模板 — 将占位符替换为实际值

    使用正则表达式精确匹配已注册的占位符名称，
    仅替换这些已知占位符，不影响 JSON 示例中的花括号内容。

    Args:
        template_name: Prompt 模板名称
        **kwargs: 占位符替换值

    Returns:
        str: 格式化后的完整 Prompt 字符串

    Raises:
        ValueError: 若 template_name 不合法
        KeyError: 若必需的占位符未提供替换值
    """
    template = get_prompt_template(template_name)
    placeholders = _REGISTERED_PLACEHOLDERS.get(template_name, [])

    missing_placeholders = [p for p in placeholders if p not in kwargs]
    if missing_placeholders:
        raise KeyError(
            f"Prompt 模板 '{template_name}' 的占位符 {missing_placeholders} 未提供替换值。"
            f"该模板的占位符列表：{placeholders}。"
        )

    result = template
    for placeholder_name in placeholders:
        pattern = re.escape("{") + placeholder_name + re.escape("}")
        replacement_value = kwargs[placeholder_name]
        result = re.sub(pattern, replacement_value, result)

    return result


def list_prompt_templates() -> List[Dict[str, str]]:
    """
    列出所有可用的 Prompt 模板及其基本信息

    Returns:
        List[Dict[str, str]]: 模板信息列表
    """
    return [
        {
            "name": "contract_ocr_parse",
            "recommended_provider": "doubao",
            "recommended_model": "doubao-1.5-pro-32k",
            "recommended_temperature": 0.2,
            "description": "合同 OCR 文本解析 — 将 OCR 原始文字转换为结构化合同信息",
            "placeholders": ["ocr_text"],
        },
        {
            "name": "clause_extraction",
            "recommended_provider": "deepseek",
            "recommended_model": "deepseek-chat",
            "recommended_temperature": 0.1,
            "description": "合同条款提取 — 从合同文本中提取各类关键条款",
            "placeholders": ["contract_text", "clause_types"],
        },
        {
            "name": "essential_check",
            "recommended_provider": "deepseek",
            "recommended_model": "deepseek-chat",
            "recommended_temperature": 0.1,
            "description": "必备条款检查 — 检查合同是否包含所有必备条款",
            "placeholders": ["clause_extraction_result", "essential_clause_list"],
        },
        {
            "name": "risk_clause_detect",
            "recommended_provider": "deepseek",
            "recommended_model": "deepseek-chat",
            "recommended_temperature": 0.1,
            "description": "风险条款检测 — 检测合同中可能对合同方不利的风险条款",
            "placeholders": ["contract_clauses", "risk_clause_types"],
        },
        {
            "name": "legal_compliance",
            "recommended_provider": "deepseek",
            "recommended_model": "deepseek-chat",
            "recommended_temperature": 0.1,
            "description": "法律合规检查 — 全面审查合同的法律合规性",
            "placeholders": ["contract_data", "risk_detection", "essential_check", "law_references"],
        },
        {
            "name": "risk_assessment",
            "recommended_provider": "deepseek",
            "recommended_model": "deepseek-chat",
            "recommended_temperature": 0.1,
            "description": "风险评估与审批路由 — 综合评估合同风险并给出审批建议",
            "placeholders": ["compliance_result", "essential_check", "risk_detection", "contract_metadata"],
        },
    ]
