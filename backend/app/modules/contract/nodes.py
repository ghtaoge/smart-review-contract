"""合同审核模块节点函数 — 10 个节点 + _extract_json 辅助函数

LangGraph 知识点:
- 每个节点函数接收 state dict, 返回部分更新的 state dict
- get_stream_writer() 用于逐 token SSE 推送, 前端实时显示审核进度
- interrupt() 用于人工审批环节, 暂停图执行等待外部决策
- 节点返回 dict 中的 key 必须与 ContractReviewState 中定义的 key 一致

节点列表 (按流程顺序):
1.  contract_ocr_node        — 合同 OCR 解析, 提取 ContractData 结构化输出
2.  clause_extraction_node   — 条款提取, 提取关键条款 (回环入口)
3.  essential_check_node     — 要素检查, 检查是否缺少基本要素
4.  risk_clause_detect_node  — 风险条款检测, LLM 辅助检测风险条款
5.  legal_compliance_node    — 法律合规检查, 检查是否符合法律法规
6.  risk_assessment_node     — 风险评估, 综合计算风险等级
7.  auto_approve_node        — 自动审批 (低风险)
8.  legal_review_node        — 法务审核 (中等风险, interrupt)
9.  legal_director_node      — 法务总监审批 (高风险, interrupt)
10. format_report_node       — 格式化审核报告
"""

import json
import logging

from langchain_core.messages import HumanMessage
from langgraph.config import get_stream_writer
from langgraph.types import interrupt

from app.core.llm import get_llm
from app.modules.contract.state import ContractData
from app.modules.contract.tools import check_legal_database, query_contract_history

logger = logging.getLogger("smart-review-contract.contract")


# ── 辅助函数 ──


def _extract_json(content: str | list) -> str:
    """从 LLM 输出中提取 JSON — 支持 ```json 块、纯 JSON、混合文本、list content

    LLM 返回内容可能包含:
    - 纯 JSON: {"key": "value"}
    - Markdown 包裹: ```json ... ```
    - 混合文本: "解析结果如下: {...} 仅供参考"
    - list content (ChatOpenAI 多 content blocks)

    Args:
        content: LLM 原始输出, 可能是 str 或 list[dict]

    Returns:
        提取后的 JSON 字符串
    """
    # ChatOpenAI 可能返回 list (多个 content blocks) 或 str
    if isinstance(content, list):
        content = "".join(
            block.get("text", str(block)) if isinstance(block, dict) else str(block)
            for block in content
        )
    # 尝试提取 ```json 代码块
    if "```json" in content:
        return content.split("```json")[1].split("```")[0].strip()
    if "```" in content:
        return content.split("```")[1].split("```")[0].strip()
    # 找第一个 { 到最后一个 }
    start = content.find("{")
    end = content.rfind("}") + 1
    if start >= 0 and end > start:
        return content[start:end]
    # 找第一个 [ 到最后一个 ] (数组 JSON)
    start = content.find("[")
    end = content.rfind("]") + 1
    if start >= 0 and end > start:
        return content[start:end]
    return content


# ── 节点函数 ──


def contract_ocr_node(state: dict) -> dict:
    """合同 OCR 解析节点 — 从合同输入中提取结构化数据

    流程:
    1. 读取 contract_input (文件 URL / PDF 路径 / 合同文本)
    2. 使用 LLM 解析合同内容, 生成 ContractData 结构化输出
    3. 通过 get_stream_writer() 推送 OCR 进度事件

    LangGraph 知识点:
    - get_stream_writer() 发送自定义 SSE 事件, 前端可实时显示进度
    - Structured Output 使用 prompt + JSON 解析 (非 json_schema, 因部分模型不支持)
    - ContractData 是 Pydantic BaseModel, 提供 .model_dump() 转 dict 写入 state

    Args:
        state: 当前图状态, 包含 contract_input 等

    Returns:
        部分更新的 state dict, 包含 contract_data 和 contract_type
    """
    writer = get_stream_writer()
    writer({"status": "正在解析合同信息...", "progress": 0.05, "node": "contract_ocr"})

    contract_input = state.get("contract_input", "")
    llm = get_llm()

    prompt = (
        "你是一个专业的合同 OCR 解析助手。请从以下合同信息中提取结构化数据。\n"
        "合同输入内容:\n"
        f"{contract_input}\n\n"
        "请返回 JSON 格式, 包含以下字段:\n"
        "contract_number: 合同编号\n"
        "contract_type: 合同类型 (purchase/service/lease/cooperation/employment/other)\n"
        "parties_a: 甲方名称\n"
        "parties_b: 乙方名称\n"
        "amount: 合同金额(数字, 0表示无金额)\n"
        "payment_terms: 付款条款摘要\n"
        "start_date: 合同起始日期 (YYYY-MM-DD)\n"
        "end_date: 合同终止日期 (YYYY-MM-DD)\n"
        "seal_status: 盖章状态 (sealed/unsealed/unknown)\n"
        "description: 合同描述/摘要\n\n"
        "请确保返回纯 JSON, 不要包含其他文字说明。"
    )

    writer({"status": "OCR 解析中, LLM 正在提取合同字段...", "progress": 0.1, "node": "contract_ocr"})
    response = llm.invoke([HumanMessage(content=prompt)])

    try:
        json_str = _extract_json(response.content)
        result_dict = json.loads(json_str)
        # 清理键名中多余的引号
        result_dict = {k.strip('"'): v for k, v in result_dict.items()}
        contract_data = ContractData(**result_dict)
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        logger.warning(f"合同 OCR 解析失败: {e}, content: {response.content[:200]}")
        # 解析失败时使用默认值, 不阻断流程
        contract_data = ContractData(
            contract_number="OCR-PARSE-FAILED",
            contract_type="other",
            parties_a="未知",
            parties_b="未知",
            amount=0.0,
            payment_terms="",
            start_date="",
            end_date="",
            seal_status="unknown",
            description="OCR 解析失败, 需人工核实",
        )

    writer({"status": "合同 OCR 解析完成", "progress": 0.15, "node": "contract_ocr"})
    return {
        "contract_data": contract_data.model_dump(),
        "contract_type": contract_data.contract_type,
    }


def clause_extraction_node(state: dict) -> dict:
    """条款提取节点 — 从合同内容中提取关键条款

    提取条款类别:
    - payment: 付款条款 (支付方式、支付时间、分期付款等)
    - breach: 违约条款 (违约责任、违约金计算方式等)
    - confidentiality: 保密条款 (保密范围、保密期限等)
    - termination: 终止条款 (合同终止条件、终止通知期限等)
    - guarantee: 担保条款 (担保方式、担保范围等)
    - dispute: 争议解决条款 (仲裁/诉讼、管辖法院等)
    - force_majeure: 不可抗力条款 (不可抗力定义、后果处理等)
    - warranty: 保证条款 (质量保证、售后服务等)

    回环说明:
    - legal_review_node 拒绝后, 图路由回到此节点
    - 此节点根据 approval_comment (拒绝原因) 重新提取条款,
      调整提取策略, 重点关注上次遗漏的风险条款

    LangGraph 知识点:
    - 此节点是回环入口点, legal_review/legal_director 拒绝后重新进入
    - iteration 字段追踪回环轮次, 防止无限循环
    - clauses 使用普通 dict (非 reducer), 每次提取完整覆盖旧值

    Args:
        state: 当前图状态, 包含 contract_data 等

    Returns:
        部分更新的 state dict, 包含 clauses
    """
    writer = get_stream_writer()
    writer({"status": "正在提取合同条款...", "progress": 0.2, "node": "clause_extraction"})

    contract_data = state.get("contract_data", {})
    llm = get_llm()

    # 如果是回环重新进入, 把上次的拒绝意见也传入
    approval_comment = state.get("approval_comment", "")
    iteration = state.get("iteration", 0)
    previous_feedback = ""
    if approval_comment and iteration > 0:
        previous_feedback = (
            f"\n注意: 上一轮审核被拒绝, 拒绝原因: {approval_comment}\n"
            f"请重新提取条款, 重点关注上次遗漏或不够详细的部分, 提供更深入的风险分析视角。"
        )

    prompt = (
        "你是一个专业的合同条款提取助手。请从合同数据中提取关键条款。\n"
        f"合同数据:\n{json.dumps(contract_data, ensure_ascii=False)}\n"
        f"{previous_feedback}\n\n"
        "请提取以下条款类别, 返回 JSON (key 为条款类别, value 为条款内容摘要):\n"
        "payment: 付款条款 (支付方式、支付时间、分期付款安排)\n"
        "breach: 违约条款 (违约责任、违约金计算方式、赔偿范围)\n"
        "confidentiality: 保密条款 (保密范围、保密期限、泄密后果)\n"
        "termination: 终止条款 (合同终止条件、终止通知期限、终止后处理)\n"
        "guarantee: 担保条款 (担保方式、担保范围、担保期限)\n"
        "dispute: 争议解决条款 (仲裁/诉讼方式、管辖法院/仲裁机构)\n"
        "force_majeure: 不可抗力条款 (不可抗力定义、后果处理、通知义务)\n"
        "warranty: 保证条款 (质量保证、售后服务、保修期限)\n\n"
        "对于缺失的条款类别, 值设为 '未包含该条款'。\n"
        "请确保返回纯 JSON。"
    )

    writer({"status": "条款提取分析中...", "progress": 0.25, "node": "clause_extraction"})
    response = llm.invoke([HumanMessage(content=prompt)])

    try:
        json_str = _extract_json(response.content)
        clauses = json.loads(json_str)
        # 确保 clauses 是 dict
        if not isinstance(clauses, dict):
            clauses = {"raw_extraction": str(clauses)}
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        logger.warning(f"条款提取解析失败: {e}")
        clauses = {"parse_error": "条款提取结果解析失败, 需人工核实"}

    # 回环时增加 iteration
    new_iteration = iteration + 1

    writer({"status": f"条款提取完成, 提取 {len(clauses)} 个条款类别", "progress": 0.3, "node": "clause_extraction"})
    return {"clauses": clauses, "iteration": new_iteration}


def essential_check_node(state: dict) -> dict:
    """要素检查节点 — 检查合同是否缺少基本要素

    检查维度:
    - 盖章: seal_status 是否为 sealed
    - 金额: amount 是否大于 0 (有金额的合同必须包含金额)
    - 付款条款: payment_terms 是否非空
    - 签约方: parties_a 和 parties_b 是否完整
    - 合同期限: start_date 和 end_date 是否完整
    - 合同编号: contract_number 是否存在

    缺少要素的处理:
    - 缺少盖章 → 降低要素评分, 标记为严重缺失
    - 缺少金额 → 标记为信息不完整, 但不阻断流程
    - 缺少付款条款 → 标记为条款缺失, 风险评估时会加权

    LangGraph 知识点:
    - essential_check_result 使用普通 dict (非 reducer), 完整覆盖旧值
    - 要素检查是合同审核的基础环节, 缺少基本要素直接增加风险评分

    Args:
        state: 当前图状态, 包含 contract_data

    Returns:
        部分更新的 state dict, 包含 essential_check_result
    """
    writer = get_stream_writer()
    writer({"status": "正在检查合同基本要素...", "progress": 0.35, "node": "essential_check"})

    contract_data = state.get("contract_data", {})
    llm = get_llm()

    prompt = (
        "你是一个专业的合同要素检查助手。请检查以下合同是否缺少基本要素。\n"
        f"合同数据:\n{json.dumps(contract_data, ensure_ascii=False)}\n\n"
        "请返回 JSON, 包含以下字段:\n"
        "missing_seal: bool, 是否缺少盖章 (seal_status 不是 sealed)\n"
        "missing_amount: bool, 是否缺少金额 (amount 为 0)\n"
        "missing_payment_terms: bool, 是否缺少付款条款\n"
        "missing_parties: bool, 是否缺少签约方信息 (甲方或乙方为空/未知)\n"
        "missing_duration: bool, 是否缺少合同期限 (起始或终止日期为空)\n"
        "missing_contract_number: bool, 是否缺少合同编号\n"
        "score: 数字, 0-100, 100=要素齐全, 缺少关键要素扣分更多\n"
        "details: dict, key 为要素名称, value 为检查结论描述\n\n"
        "扣分规则:\n"
        "- 缺少盖章: -20分\n"
        "- 缺少金额: -15分\n"
        "- 缺少付款条款: -15分\n"
        "- 缺少签约方: -20分\n"
        "- 缺少合同期限: -10分\n"
        "- 缺少合同编号: -5分\n\n"
        "请确保返回纯 JSON。"
    )

    writer({"status": "要素检查分析中...", "progress": 0.4, "node": "essential_check"})
    response = llm.invoke([HumanMessage(content=prompt)])

    try:
        json_str = _extract_json(response.content)
        result = json.loads(json_str)
        essential_check_result = {
            "missing_seal": result.get("missing_seal", False),
            "missing_amount": result.get("missing_amount", False),
            "missing_payment_terms": result.get("missing_payment_terms", False),
            "missing_parties": result.get("missing_parties", False),
            "missing_duration": result.get("missing_duration", False),
            "missing_contract_number": result.get("missing_contract_number", False),
            "score": float(result.get("score", 70)),
            "details": result.get("details", {}),
        }
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as e:
        logger.warning(f"要素检查解析失败: {e}")
        essential_check_result = {
            "missing_seal": True,
            "missing_amount": False,
            "missing_payment_terms": False,
            "missing_parties": False,
            "missing_duration": False,
            "missing_contract_number": False,
            "score": 50.0,
            "details": {"parse_error": "要素检查结果解析失败, 需人工复核"},
        }

    writer({"status": f"要素检查完成, 评分: {essential_check_result.get('score', 0)}", "progress": 0.45, "node": "essential_check"})
    return {"essential_check_result": essential_check_result}


def risk_clause_detect_node(state: dict) -> dict:
    """风险条款检测节点 — LLM 辅助检测合同中的风险条款

    检测的风险类别:
    - unreasonable_penalty: 不合理违约金 (违约金过高, 如超过合同金额30%)
    - ambiguous_clause: 模糊条款 (条款表述不明确, 存在多种解读)
    - unfair_clause: 霸王条款 (单方有利, 对另一方不公平)
    - missing_protection: 缺少保护条款 (缺少必要的安全保障/保密/终止条款)
    - hidden_risk: 隐性风险 (看似正常但实际存在潜在风险的条款)
    - over_broad_scope: 过宽条款 (范围过于宽泛, 可能导致不可控风险)

    LangGraph 知识点:
    - risk_clauses 使用 Annotated[dict, merge_dicts] reducer,
      风险检测结果可与其他风险分析结果安全合并而不覆盖
    - 此节点同时调用 query_contract_history 工具查询历史纠纷记录,
      辅助风险条款判断

    Args:
        state: 当前图状态, 包含 clauses, contract_data 等

    Returns:
        部分更新的 state dict, 包含 risk_clauses
    """
    writer = get_stream_writer()
    writer({"status": "正在检测风险条款...", "progress": 0.5, "node": "risk_clause_detect"})

    clauses = state.get("clauses", {})
    contract_data = state.get("contract_data", {})
    contract_type = state.get("contract_type", "other")
    llm = get_llm()

    # 调用合同历史查询工具, 辅助风险判断
    parties_a = contract_data.get("parties_a", "")
    parties_b = contract_data.get("parties_b", "")
    writer({"status": "查询合同方历史记录...", "progress": 0.52, "node": "risk_clause_detect"})
    history_info = query_contract_history.invoke({
        "parties_a": parties_a,
        "parties_b": parties_b,
        "contract_type": contract_type,
    })

    prompt = (
        "你是一个专业的合同风险条款检测助手。请检测以下合同条款中是否存在风险条款。\n"
        f"合同条款:\n{json.dumps(clauses, ensure_ascii=False)}\n"
        f"合同类型: {contract_type}\n"
        f"合同方历史记录:\n{history_info}\n\n"
        "请检测以下风险类别, 返回 JSON:\n"
        "risk_clauses: dict, key 为风险类别, value 为风险描述和涉及的条款\n"
        "  可能的风险类别:\n"
        "  - unreasonable_penalty: 不合理违约金 (违约金过高, 如超过合同金额30%)\n"
        "  - ambiguous_clause: 模糊条款 (条款表述不明确, 存在多种解读)\n"
        "  - unfair_clause: 霸王条款 (单方有利, 对另一方不公平)\n"
        "  - missing_protection: 缺少保护条款 (缺少必要的安全保障/保密/终止条款)\n"
        "  - hidden_risk: 隐性风险 (看似正常但实际存在潜在风险)\n"
        "  - over_broad_scope: 过宽条款 (范围过于宽泛, 可能导致不可控风险)\n"
        "  无风险则返回空 dict {}\n\n"
        "检测标准:\n"
        "- 违约金超过合同金额30% → unreasonable_penalty\n"
        "- 条款表述模糊或可多解读 → ambiguous_clause\n"
        "- 条款单方有利且不公平 → unfair_clause\n"
        "- 缺少保密/终止/担保等保护条款 → missing_protection\n"
        "- 有历史违约记录的合同方 → 需更严格审查\n\n"
        "请确保返回纯 JSON。"
    )

    writer({"status": "风险条款检测分析中...", "progress": 0.55, "node": "risk_clause_detect"})
    response = llm.invoke([HumanMessage(content=prompt)])

    try:
        json_str = _extract_json(response.content)
        result = json.loads(json_str)
        risk_clauses = result.get("risk_clauses", {})
        if not isinstance(risk_clauses, dict):
            risk_clauses = {}
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        logger.warning(f"风险条款检测解析失败: {e}")
        risk_clauses = {"parse_error": "风险条款检测结果解析失败, 需人工核实"}

    writer({"status": f"风险条款检测完成, 发现 {len(risk_clauses)} 项风险", "progress": 0.6, "node": "risk_clause_detect"})
    return {"risk_clauses": risk_clauses}


def legal_compliance_node(state: dict) -> dict:
    """法律合规检查节点 — 检查合同是否符合法律法规

    检查逻辑:
    1. 调用 check_legal_database 工具查询适用法律法规
    2. LLM 对照法律法规逐项检查合同条款合规性
    3. 生成合规评分和合规检查结果

    合规检查维度:
    - 法律适用性: 合同条款是否违反适用法律法规
    - 必备条款: 合同是否包含法律法规要求的必备条款
    - 格式合规: 合同格式是否符合法定要求
    - 主体合规: 合同签约方是否具备法定资质

    LangGraph 知识点:
    - 此节点组合调用 @tool 工具 + LLM 判断
    - legal_compliance_result 使用普通 dict (非 reducer)
    - legal_compliance_score 是 0-100 的评分, 影响风险评估

    Args:
        state: 当前图状态, 包含 clauses, contract_type 等

    Returns:
        部分更新的 state dict, 包含 legal_compliance_result 和 legal_compliance_score
    """
    writer = get_stream_writer()
    writer({"status": "正在进行法律合规检查...", "progress": 0.65, "node": "legal_compliance"})

    clauses = state.get("clauses", {})
    contract_type = state.get("contract_type", "other")
    llm = get_llm()

    # 调用法律数据库查询工具
    writer({"status": "查询相关法律法规...", "progress": 0.67, "node": "legal_compliance"})
    clauses_summary = json.dumps(clauses, ensure_ascii=False)[:500]
    legal_info = check_legal_database.invoke({
        "contract_type": contract_type,
        "clauses_summary": clauses_summary,
    })

    prompt = (
        "你是一个专业的法律合规检查助手。请检查以下合同是否符合法律法规。\n"
        f"合同条款:\n{json.dumps(clauses, ensure_ascii=False)}\n"
        f"合同类型: {contract_type}\n"
        f"适用法律法规:\n{legal_info}\n\n"
        "请对照法律法规逐项检查合同条款合规性, 返回 JSON:\n"
        "legal_compliance_result: dict, key 为合规维度, value 为检查结论\n"
        "  可能的维度:\n"
        "  - law_applicability: 是否违反适用法律法规\n"
        "  - mandatory_clauses: 是否包含法律要求的必备条款\n"
        "  - format_compliance: 格式是否符合法定要求\n"
        "  - subject_compliance: 签约方是否具备法定资质\n"
        "  每个维度的 value 应包含 status (compliant/non_compliant/uncertain) 和 detail (描述)\n"
        "legal_compliance_score: 数字, 0-100, 100=完全合规\n\n"
        "评分规则:\n"
        "- 违反适用法律: -30分\n"
        "- 缺少必备条款: -20分\n"
        "- 格式不合规: -10分\n"
        "- 主体资质存疑: -15分\n\n"
        "请确保返回纯 JSON。"
    )

    writer({"status": "法律合规分析中...", "progress": 0.7, "node": "legal_compliance"})
    response = llm.invoke([HumanMessage(content=prompt)])

    try:
        json_str = _extract_json(response.content)
        result = json.loads(json_str)
        legal_compliance_result = result.get("legal_compliance_result", {})
        legal_compliance_score = float(result.get("legal_compliance_score", 70))
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as e:
        logger.warning(f"法律合规检查解析失败: {e}")
        legal_compliance_result = {
            "parse_error": {
                "status": "uncertain",
                "detail": "法律合规检查结果解析失败, 需人工复核",
            }
        }
        legal_compliance_score = 50.0

    writer({"status": f"法律合规检查完成, 评分: {legal_compliance_score}", "progress": 0.75, "node": "legal_compliance"})
    return {"legal_compliance_result": legal_compliance_result, "legal_compliance_score": legal_compliance_score}


def risk_assessment_node(state: dict) -> dict:
    """风险评估节点 — 综合要素检查、风险条款、合规检查结果计算风险等级

    评估维度:
    - 要素风险: essential_check_result 中缺少关键要素 → 风险高
    - 风险条款风险: risk_clauses 中发现风险条款 → 风险高
    - 合规风险: legal_compliance_score 低 → 风险高
    - 合同方风险: 有历史违约记录 → 风险中
    - 金额风险: 大额合同 (>100万) → 风险中

    风险等级 (决定审批路由):
    - low  (风险评分 < 30):  → auto_approve_node
    - medium (风险评分 30-70): → legal_review_node
    - high (风险评分 > 70):   → legal_director_node

    LangGraph 知识点:
    - risk_factors 使用 Annotated[dict, merge_dicts] reducer,
      多维风险评估结果可安全合并
    - risk_level 是 route_after_risk 条件路由的输入字段
    - 此节点综合所有前置节点的分析结果, 是图流程的关键决策点

    Args:
        state: 当前图状态, 包含要素检查、风险条款、合规检查的全部结果

    Returns:
        部分更新的 state dict, 包含 risk_level, risk_factors, risk_score
    """
    writer = get_stream_writer()
    writer({"status": "正在进行风险评估...", "progress": 0.8, "node": "risk_assessment"})

    # 收集各维度风险输入
    essential_check_result = state.get("essential_check_result", {})
    risk_clauses = state.get("risk_clauses", {})
    legal_compliance_result = state.get("legal_compliance_result", {})
    legal_compliance_score = state.get("legal_compliance_score", 100)
    contract_data = state.get("contract_data", {})
    amount = contract_data.get("amount", 0.0)

    llm = get_llm()

    prompt = (
        "你是一个专业的合同风险评估助手。请综合以下信息评估合同风险等级。\n"
        f"要素检查结果:\n{json.dumps(essential_check_result, ensure_ascii=False)}\n"
        f"风险条款检测结果:\n{json.dumps(risk_clauses, ensure_ascii=False)}\n"
        f"法律合规检查结果:\n{json.dumps(legal_compliance_result, ensure_ascii=False)}\n"
        f"法律合规评分: {legal_compliance_score}/100\n"
        f"合同金额: {amount}元\n\n"
        "请返回 JSON:\n"
        "risk_level: 风险等级, 取值: low/medium/high\n"
        "  low: 风险评分 < 30, 可自动审批\n"
        "  medium: 风险评分 30-70, 需法务审核\n"
        "  high: 风险评分 > 70, 需法务总监审批\n"
        "risk_factors: dict, key 为风险类别, value 为 dict(score, desc)\n"
        "  可能的类别: essential_risk/clause_risk/compliance_risk/amount_risk/history_risk\n"
        "risk_score: 数字, 0-100, 综合风险评分\n\n"
        "评分规则:\n"
        "- 缺少盖章: +20分\n"
        "- 发现不合理违约金: +15分\n"
        "- 存在模糊条款: +10分\n"
        "- 法律合规评分 < 50: +20分\n"
        "- 大额合同 (>100万): +10分\n"
        "- 有历史违约: +15分\n\n"
        "请确保返回纯 JSON。"
    )

    writer({"status": "风险评估分析中...", "progress": 0.85, "node": "risk_assessment"})
    response = llm.invoke([HumanMessage(content=prompt)])

    try:
        json_str = _extract_json(response.content)
        result = json.loads(json_str)
        risk_level = result.get("risk_level", "medium")
        risk_factors = result.get("risk_factors", {})
        risk_score = float(result.get("risk_score", 50))
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as e:
        logger.warning(f"风险评估解析失败: {e}")
        # 默认中等风险, 法务审核
        risk_level = "medium"
        risk_factors = {"parse_error": {"score": 50, "desc": "风险评估结果解析失败, 需人工判断"}}
        risk_score = 50.0

    writer({"status": f"风险评估完成, 等级: {risk_level}, 评分: {risk_score}", "progress": 0.9, "node": "risk_assessment"})
    return {"risk_level": risk_level, "risk_factors": risk_factors, "risk_score": risk_score}


def auto_approve_node(state: dict) -> dict:
    """自动审批节点 — 低风险合同自动通过, 无需人工干预

    适用条件:
    - risk_level == "low" (风险评分 < 30)
    - legal_compliance_score >= 80 (合规评分较高)
    - essential_check_result 中无严重缺失

    自动审批逻辑:
    - 直接设置 approval_decision = "approved"
    - 自动填写审批意见
    - 审批人为系统自动审批标识

    LangGraph 知识点:
    - 此节点不使用 interrupt(), 完全自动执行
    - 与 legal_review_node / legal_director_node 构成三路审批分流
    - 三路分流通过 route_after_risk 条件路由实现

    Args:
        state: 当前图状态

    Returns:
        部分更新的 state dict, 包含 approval_decision, approval_comment, approver
    """
    writer = get_stream_writer()
    writer({"status": "低风险合同, 自动审批通过", "progress": 0.95, "node": "auto_approve"})

    contract_data = state.get("contract_data", {})
    amount = contract_data.get("amount", 0.0)
    contract_number = contract_data.get("contract_number", "")

    return {
        "approval_decision": "approved",
        "approval_comment": f"自动审批通过: 合同 {contract_number}, 金额 {amount}元, 低风险",
        "approver": "system_auto_approve",
    }


def legal_review_node(state: dict) -> dict:
    """法务审核节点 — 中等风险合同需法务审核, 使用 interrupt() 暂停等待决策

    适用条件:
    - risk_level == "medium" (风险评分 30-70)

    interrupt() 机制:
    - 图执行到此节点时暂停, 将审核信息推送给前端
    - 法务审核人在前端做出决策后, 图从断点恢复执行
    - resume 时传入 decision dict, 包含:
      - approval_decision: approved / rejected / needs_info
      - approval_comment: 审批意见

    回环机制:
    - 拒绝 (rejected) 时, route_after_legal_review 路由回 clause_extraction_node
    - clause_extraction_node 根据 approval_comment (拒绝原因) 重新提取条款
    - 重新走: clause_extraction → essential_check → risk_clause_detect → legal_compliance
      → risk_assessment → route_after_risk 再次分流 → 可能再次进入 legal_review
    - iteration 字段追踪回环轮次

    LangGraph 知识点:
    #6 interrupt — 主图层面的 HITL (Human-in-the-Loop)
    - interrupt() 返回值就是 resume 时传入的决策数据
    - 图暂停期间 state 保存在检查点 (checkpointer)
    - 前端通过 SSE 推送获取审核信息, 用户决策后调用 resume API
    - 与 legal_director_node 的 interrupt 面向不同审批角色 (法务专员 vs 法务总监)

    Args:
        state: 当前图状态, 包含完整的审核中间结果

    Returns:
        部分更新的 state dict, 包含 approval_decision, approval_comment, approver
    """
    writer = get_stream_writer()
    writer({"status": "中等风险合同, 需法务审核", "progress": 0.92, "node": "legal_review"})

    # interrupt() 暂停图执行, 将审核摘要推送给前端法务审核人
    decision = interrupt({
        "question": "请审核此合同",
        "interrupt_type": "legal_review",
        "contract_data": state.get("contract_data", {}),
        "contract_type": state.get("contract_type", "other"),
        "clauses": state.get("clauses", {}),
        "essential_check_result": state.get("essential_check_result", {}),
        "risk_clauses": state.get("risk_clauses", {}),
        "legal_compliance_result": state.get("legal_compliance_result", {}),
        "legal_compliance_score": state.get("legal_compliance_score", 0),
        "risk_level": state.get("risk_level", "medium"),
        "risk_score": state.get("risk_score", 0),
        "risk_factors": state.get("risk_factors", {}),
    })

    # 从 resume 传入的决策数据中提取审批结果
    approval_decision = decision.get("approval_decision", "approved")
    approval_comment = decision.get("approval_comment", decision.get("comment", ""))
    approver = decision.get("approver", "legal_reviewer")

    logger.info(f"legal_review_node: decision={approval_decision}, comment={approval_comment}")

    return {
        "approval_decision": approval_decision,
        "approval_comment": approval_comment,
        "approver": approver,
    }


def legal_director_node(state: dict) -> dict:
    """法务总监审批节点 — 高风险合同需法务总监审批, 使用 interrupt() 暂停等待决策

    适用条件:
    - risk_level == "high" (风险评分 > 70)

    法务总监审批逻辑:
    - interrupt() 暂停, 将高风险审核信息推送给法务总监
    - 法务总监在前端做出决策:
      - approved: 法务总监确认批准 (附带审批意见)
      - rejected: 法务总监拒绝 (附带拒绝理由)
      - needs_info: 需补充信息后重新审核

    LangGraph 知识点:
    #6 interrupt — 与 legal_review_node 类似, 但面向更高权限的审批角色
    - 审批角色通过 UserContext (context_schema) 区分
    - legal_director 角色拥有更高的审批权限和更详细的审核视图
    - 与 legal_review_node 共用 route_after_legal_review 条件路由函数

    Args:
        state: 当前图状态

    Returns:
        部分更新的 state dict, 包含 approval_decision, approval_comment, approver
    """
    writer = get_stream_writer()
    writer({"status": "高风险合同, 需法务总监审批", "progress": 0.92, "node": "legal_director"})

    # interrupt() 暂停图执行, 推送高风险审核信息给法务总监
    decision = interrupt({
        "question": "高风险合同需法务总监审批",
        "interrupt_type": "legal_director",
        "contract_data": state.get("contract_data", {}),
        "contract_type": state.get("contract_type", "other"),
        "clauses": state.get("clauses", {}),
        "essential_check_result": state.get("essential_check_result", {}),
        "risk_clauses": state.get("risk_clauses", {}),
        "legal_compliance_result": state.get("legal_compliance_result", {}),
        "legal_compliance_score": state.get("legal_compliance_score", 0),
        "risk_level": state.get("risk_level", "high"),
        "risk_score": state.get("risk_score", 0),
        "risk_factors": state.get("risk_factors", {}),
    })

    # 从 resume 传入的决策数据中提取法务总监审批结果
    approval_decision = decision.get("approval_decision", "approved")
    approval_comment = decision.get("approval_comment", decision.get("comment", ""))
    approver = decision.get("approver", "legal_director")

    logger.info(f"legal_director_node: decision={approval_decision}, comment={approval_comment}")

    return {
        "approval_decision": approval_decision,
        "approval_comment": approval_comment,
        "approver": approver,
    }


def format_report_node(state: dict) -> dict:
    """格式化审核报告节点 — 生成最终合同审核结果文本

    报告内容:
    - 合同基本信息 (编号、类型、甲方、乙方、金额、期限)
    - 条款提取结果 (各条款类别摘要)
    - 要素检查结果 (评分、缺失项)
    - 风险条款检测结果 (风险条款列表)
    - 法律合规检查结果 (评分、合规问题)
    - 风险评估结果 (等级、评分、风险因子)
    - 审批结果 (决策、意见、审批人)

    报告格式:
    - 结构化文本, 便于存档和邮件通知
    - 包含审核摘要和详细分析

    LangGraph 知识点:
    - format_report 是图的最终输出节点, 之前所有节点的分析结果在此汇总
    - 此节点不使用 LLM, 纯模板拼接, 确保报告格式稳定可控
    - review_report 使用普通 str (非 reducer), 完整覆盖旧值

    Args:
        state: 当前图状态, 包含所有审核中间结果

    Returns:
        部分更新的 state dict, 包含 review_report
    """
    writer = get_stream_writer()
    writer({"status": "正在生成审核报告...", "progress": 0.98, "node": "format_report"})

    contract_data = state.get("contract_data", {})
    contract_type = state.get("contract_type", "other")
    clauses = state.get("clauses", {})
    essential_check_result = state.get("essential_check_result", {})
    risk_clauses = state.get("risk_clauses", {})
    legal_compliance_result = state.get("legal_compliance_result", {})
    legal_compliance_score = state.get("legal_compliance_score", 0)
    risk_level = state.get("risk_level", "unknown")
    risk_score = state.get("risk_score", 0)
    risk_factors = state.get("risk_factors", {})
    approval_decision = state.get("approval_decision", "unknown")
    approval_comment = state.get("approval_comment", "")
    approver = state.get("approver", "unknown")
    iteration = state.get("iteration", 1)

    # 构建结构化审核报告
    lines = [
        "=" * 60,
        "合同审核报告",
        "=" * 60,
        "",
        "-- 合同基本信息 --",
        f"  合同编号: {contract_data.get('contract_number', '未知')}",
        f"  合同类型: {contract_data.get('contract_type', contract_type)}",
        f"  甲方: {contract_data.get('parties_a', '未知')}",
        f"  乙方: {contract_data.get('parties_b', '未知')}",
        f"  合同金额: {contract_data.get('amount', 0)}元",
        f"  付款条款: {contract_data.get('payment_terms', '未提取')}",
        f"  合同期限: {contract_data.get('start_date', '未知')} ~ {contract_data.get('end_date', '未知')}",
        f"  盖章状态: {contract_data.get('seal_status', '未知')}",
        f"  合同描述: {contract_data.get('description', '')}",
        "",
        "-- 条款提取结果 --",
    ]

    if clauses:
        for clause_type, clause_content in clauses.items():
            lines.append(f"  {clause_type}: {clause_content}")
    else:
        lines.append("  未提取到条款")

    lines.extend([
        "",
        "-- 要素检查结果 --",
        f"  评分: {essential_check_result.get('score', 0)}/100",
    ])

    missing_items = []
    if essential_check_result.get("missing_seal"):
        missing_items.append("缺少盖章")
    if essential_check_result.get("missing_amount"):
        missing_items.append("缺少金额")
    if essential_check_result.get("missing_payment_terms"):
        missing_items.append("缺少付款条款")
    if essential_check_result.get("missing_parties"):
        missing_items.append("缺少签约方信息")
    if essential_check_result.get("missing_duration"):
        missing_items.append("缺少合同期限")
    if essential_check_result.get("missing_contract_number"):
        missing_items.append("缺少合同编号")

    if missing_items:
        lines.append(f"  缺失项: {', '.join(missing_items)}")
    else:
        lines.append("  缺失项: 无")

    lines.extend([
        "",
        "-- 风险条款检测结果 --",
    ])

    if risk_clauses:
        for risk_type, risk_desc in risk_clauses.items():
            lines.append(f"  {risk_type}: {risk_desc}")
    else:
        lines.append("  无风险条款")

    lines.extend([
        "",
        "-- 法律合规检查 --",
        f"  合规评分: {legal_compliance_score}/100",
    ])

    if legal_compliance_result:
        for dimension, detail in legal_compliance_result.items():
            if isinstance(detail, dict):
                status = detail.get("status", "未知")
                desc = detail.get("detail", "")
                lines.append(f"  {dimension}: {status} — {desc}")
            else:
                lines.append(f"  {dimension}: {detail}")
    else:
        lines.append("  合规检查结果: 无")

    lines.extend([
        "",
        "-- 风险评估 --",
        f"  风险等级: {risk_level}",
        f"  风险评分: {risk_score}/100",
    ])

    if risk_factors:
        lines.append("  风险因子:")
        for factor_name, factor_detail in risk_factors.items():
            if isinstance(factor_detail, dict):
                lines.append(f"    - {factor_name}: (评分 {factor_detail.get('score', '?')}) {factor_detail.get('desc', '')}")
            else:
                lines.append(f"    - {factor_name}: {factor_detail}")

    lines.extend([
        "",
        "-- 审批结果 --",
        f"  审批决策: {approval_decision}",
        f"  审批人: {approver}",
        f"  审批意见: {approval_comment}",
        f"  审核轮次: {iteration}",
        "",
        "=" * 60,
        f"审核结论: {approval_decision}",
        "=" * 60,
    ])

    report = "\n".join(lines)

    writer({"status": "审核报告生成完成", "progress": 1.0, "node": "format_report"})
    return {"review_report": report}
