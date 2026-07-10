"""合同审核模块工具 — 合同历史查询 + 法律数据库查询

LangGraph 知识点:
- @tool 装饰器将普通函数注册为 LangChain 工具
- 工具可在节点函数中通过 .invoke() 直接调用
- 工具也可绑定到 LLM 作为 function calling 工具 (本模块暂不使用此模式)

MVP 阶段说明:
- 所有工具使用模拟数据实现, 不连接真实数据库
- 模拟数据覆盖常见业务场景 (合同历史匹配/不匹配, 法律合规/违规)
- 后续对接真实系统时只需替换模拟数据为真实 API/数据库查询

工具列表:
1. query_contract_history — 合同历史查询工具, 根据合同方/类型查询历史合同记录
2. check_legal_database — 法律数据库查询工具, 根据合同类型查询相关法律法规
"""

import json
import logging

from langchain_core.tools import tool

logger = logging.getLogger("smart-review-contract.tools")


# ── 合同历史查询工具 ──


@tool
def query_contract_history(parties_a: str, parties_b: str, contract_type: str) -> str:
    """合同历史查询 — 根据合同方/类型查询系统中历史合同记录

    MVP 阶段使用模拟数据, 模拟以下场景:
    - 已知甲方+乙方组合: 模拟找到历史合同 (含历史纠纷记录)
    - 仅匹配一方: 模拟找到部分历史合同
    - 无匹配: 模拟无历史合同 (新合作方)

    后续对接真实系统:
    - 替换模拟数据为合同管理系统 API 查询
    - 查询逻辑: 根据 parties_a + parties_b 查历史签约记录, 关联纠纷/违约记录
    - 返回格式不变, 仅数据来源从模拟变为真实

    Args:
        parties_a: 甲方名称, 用于查询甲方历史合同
        parties_b: 乙方名称, 用于查询乙方历史合同
        contract_type: 合同类型, 用于筛选同类历史合同

    Returns:
        JSON 字符串, 包含历史合同信息:
        - has_history: 是否有历史合同 (bool)
        - history_count: 历史合同数量 (int)
        - breach_history: 是否有违约/纠纷记录 (bool)
        - recent_contracts: 近期合同列表
        - risk_warning: 历史风险提示
    """
    logger.info(f"query_contract_history: parties_a={parties_a}, parties_b={parties_b}, type={contract_type}")

    # ── 模拟数据 ──
    # 已知甲方-乙方组合 → 模拟有历史合同
    known_combinations = {
        ("某科技有限公司", "某供应链有限公司"): {
            "history_count": 5,
            "breach_history": True,
            "breach_detail": "2024年有一次延迟交付纠纷",
        },
        ("某集团有限公司", "某服务有限公司"): {
            "history_count": 3,
            "breach_history": False,
            "breach_detail": "",
        },
    }

    key = (parties_a, parties_b)
    if key in known_combinations:
        # 有完整历史合同记录
        info = known_combinations[key]
        result = {
            "has_history": True,
            "history_count": info["history_count"],
            "breach_history": info["breach_history"],
            "breach_detail": info["breach_detail"],
            "recent_contracts": [
                {"contract_number": f"HT-2024-{i:03d}", "type": contract_type, "status": "completed"}
                for i in range(1, min(info["history_count"] + 1, 4))
            ],
            "risk_warning": "有历史违约记录, 需重点关注" if info["breach_history"] else "合作方历史记录良好",
            "cooperation_duration": "3年",
            "message": f"找到 {info['history_count']} 份历史合同, 违约记录: {'有' if info['breach_history'] else '无'}",
        }
    elif parties_a or parties_b:
        # 仅匹配一方 → 部分历史
        result = {
            "has_history": True,
            "history_count": 1,
            "breach_history": False,
            "breach_detail": "",
            "recent_contracts": [
                {"contract_number": "HT-2024-001", "type": contract_type, "status": "completed"}
            ],
            "risk_warning": "仅有少量历史记录, 建议加强审核",
            "cooperation_duration": "1年",
            "message": f"找到 1 份相关历史合同, 合作时间较短",
        }
    else:
        # 无匹配 → 新合作方, 无历史记录
        result = {
            "has_history": False,
            "history_count": 0,
            "breach_history": False,
            "breach_detail": "",
            "recent_contracts": [],
            "risk_warning": "新合作方无历史合同记录, 需重点关注条款风险",
            "cooperation_duration": "",
            "message": "未找到历史合同记录, 为新合作方",
        }

    return json.dumps(result, ensure_ascii=False)


# ── 法律数据库查询工具 ──


@tool
def check_legal_database(contract_type: str, clauses_summary: str = "") -> str:
    """法律数据库查询 — 根据合同类型查询相关法律法规和合规要求

    MVP 阶段使用模拟数据, 模拟以下场景:
    - 采购合同: 查询招投标法、政府采购法相关条款
    - 服务合同: 查询合同法服务条款、消费者权益保护法
    - 租赁合同: 查询租赁法规、物权法相关条款
    - 劳动合同: 查询劳动合同法、社会保险法
    - 合作合同: 查询公司法、合伙企业法
    - 其他: 通用合同法合规要求

    后续对接真实系统:
    - 替换模拟数据为法律知识库 API 查询
    - 查询逻辑: 根据 contract_type 查相关法律法规 + 关键合规条款
    - 返回格式不变, 仅数据来源从模拟变为真实

    Args:
        contract_type: 合同类型, 用于筛选相关法律法规
        clauses_summary: 条款摘要, 用于匹配具体合规要求 (可选)

    Returns:
        JSON 字符串, 包含法律法规信息:
        - applicable_laws: 适用法律法规列表
        - key_requirements: 关键合规要求
        - common_violations: 常见违规点
        - compliance_checklist: 合规检查清单
    """
    logger.info(f"check_legal_database: contract_type={contract_type}, clauses_summary={clauses_summary[:100]}")

    # ── 模拟法律数据库 ──
    legal_db = {
        "purchase": {
            "applicable_laws": ["《中华人民共和国招标投标法》", "《中华人民共和国政府采购法》", "《合同法》采购条款"],
            "key_requirements": [
                "金额超过一定阈值需走招投标流程",
                "采购合同需明确交付标准和验收条款",
                "违约金不得超过合同金额的30%",
                "需包含质量保证和售后服务条款",
            ],
            "common_violations": [
                "未按规定进行招投标",
                "验收标准不明确",
                "违约金比例过高",
                "缺少质量保证条款",
            ],
            "compliance_checklist": [
                "是否包含招投标流程证明",
                "是否有明确交付时间表",
                "验收标准是否量化",
                "违约金是否在法定范围内",
                "是否有争议解决条款",
            ],
        },
        "service": {
            "applicable_laws": ["《合同法》服务条款", "《消费者权益保护法》", "《网络安全法》(如涉及数据处理)"],
            "key_requirements": [
                "服务范围和标准需明确界定",
                "需包含服务级别协议 (SLA)",
                "知识产权归属需明确",
                "保密条款需覆盖服务内容",
            ],
            "common_violations": [
                "服务范围模糊",
                "缺少 SLA 指标",
                "知识产权归属不明确",
                "保密条款不完整",
            ],
            "compliance_checklist": [
                "服务范围是否明确",
                "是否有 SLA 指标",
                "知识产权条款是否完整",
                "保密条款是否充分",
                "是否有终止服务过渡条款",
            ],
        },
        "lease": {
            "applicable_laws": ["《合同法》租赁条款", "《物权法》", "《城市房地产管理法》"],
            "key_requirements": [
                "租赁物描述需详细准确",
                "租金和支付方式需明确",
                "维修责任需划分清楚",
                "提前终止条件需双方约定",
            ],
            "common_violations": [
                "租赁物描述不完整",
                "租金调整机制缺失",
                "维修责任未明确",
                "转租条款不清晰",
            ],
            "compliance_checklist": [
                "租赁物是否详细描述",
                "租金支付方式是否明确",
                "维修责任是否划分",
                "是否有转租限制条款",
                "提前终止条件是否合理",
            ],
        },
        "cooperation": {
            "applicable_laws": ["《公司法》", "《合伙企业法》", "《合同法》合作协议条款"],
            "key_requirements": [
                "各方权利义务需明确划分",
                "利益分配机制需公平合理",
                "退出机制需双方约定",
                "知识产权共享需明确",
            ],
            "common_violations": [
                "权利义务划分不清晰",
                "利益分配机制不公平",
                "退出机制缺失",
                "保密条款不充分",
            ],
            "compliance_checklist": [
                "各方权利义务是否明确",
                "利益分配是否合理",
                "退出机制是否完善",
                "是否有保密条款",
                "争议解决方式是否约定",
            ],
        },
        "employment": {
            "applicable_laws": ["《劳动合同法》", "《社会保险法》", "《劳动争议调解仲裁法》"],
            "key_requirements": [
                "必须包含法定最低工资保障",
                "社会保险和福利需明确",
                "工作时间和休息休假需合规",
                "竞业限制条款需合理 (不超过2年)",
            ],
            "common_violations": [
                "工资低于法定最低标准",
                "未包含社会保险条款",
                "竞业限制超过法定期限",
                "试用期超过法定上限",
            ],
            "compliance_checklist": [
                "工资是否不低于法定标准",
                "是否包含社会保险条款",
                "工作时间是否合规",
                "竞业限制是否在法定范围内",
                "试用期是否在法定上限内",
                "是否有劳动保护条款",
            ],
        },
    }

    # 默认法律合规信息 (other 类型)
    default_legal_info = {
        "applicable_laws": ["《中华人民共和国合同法》", "《中华人民共和国民法典》合同编"],
        "key_requirements": [
            "合同主体需合法",
            "合同内容需真实意思表示",
            "合同条款需公平合理",
            "需包含争议解决条款",
        ],
        "common_violations": [
            "合同主体不合法",
            "霸王条款",
            "模糊条款",
            "缺少争议解决机制",
        ],
        "compliance_checklist": [
            "合同主体是否合法",
            "条款是否公平合理",
            "是否有争议解决条款",
            "是否有保密条款",
            "是否有终止条款",
        ],
    }

    # 根据合同类型获取法律信息
    legal_info = legal_db.get(contract_type, default_legal_info)

    result = {
        "contract_type": contract_type,
        "applicable_laws": legal_info["applicable_laws"],
        "key_requirements": legal_info["key_requirements"],
        "common_violations": legal_info["common_violations"],
        "compliance_checklist": legal_info["compliance_checklist"],
        "message": f"查询到 {contract_type} 类型合同适用 {len(legal_info['applicable_laws'])} 部法律法规, {len(legal_info['common_violations'])} 个常见违规点",
    }

    return json.dumps(result, ensure_ascii=False)
