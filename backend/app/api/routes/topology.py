"""
@fileoverview 合同审核流程拓扑可视化路由模块
@description 智能合同审核系统的审核流程拓扑可视化接口，返回 LangGraph 合同审核流程图
  的节点和边列表，供前端渲染审核流程拓扑图。

  合同审核流程图结构（normal 模式）：
  START -> contract_ocr -> clause_extraction -> compliance_check -> risk_clause_analysis
  -> legal_review -> risk_assessment -> [条件分支] -> format_report -> END

  条件分支说明：
  - low（低风险）：auto_approve -> format_report -> END
  - medium（中等风险）：legal_review_decision [interrupt] -> format_report -> END
  - high/critical（高风险）：escalate [interrupt] -> format_report -> END

  strict 模式额外包含：
  - clause_cross_validation（条款交叉验证节点）
  - legal_compliance_check（法律合规专项检查节点）

@author smart-review-contract 开源社区
@license MIT
"""

import logging
from typing import List

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

# =============================================================================
# 日志记录器
# =============================================================================
logger = logging.getLogger(__name__)

# =============================================================================
# 路由器实例
# =============================================================================
# 合同审核拓扑路由前缀为 /contract/topology
topology_router = APIRouter(prefix="/contract/topology", tags=["合同图结构可视化"])


# =============================================================================
# Pydantic 响应模型
# =============================================================================

class TopologyNode(BaseModel):
    """拓扑节点模型"""
    id: str = Field(..., description="节点标识")
    name: str = Field(..., description="节点展示名称")
    type: str = Field(..., description="节点类型：check/analyze/decision/interrupt/output")
    description: str = Field(..., description="节点功能描述")
    required: bool = Field(default=True, description="是否必须节点")
    inputs: List[str] = Field(default_factory=list, description="输入参数列表")
    outputs: List[str] = Field(default_factory=list, description="输出参数列表")


class TopologyEdge(BaseModel):
    """拓扑边模型"""
    source: str = Field(..., description="源节点标识")
    target: str = Field(..., description="目标节点标识")
    condition: str = Field(default="", description="边的条件")
    label: str = Field(default="", description="边的展示标签")


class ContractTopologyResponse(BaseModel):
    """合同审核流程拓扑响应模型"""
    name: str = Field(..., description="流程名称")
    mode: str = Field(..., description="审核模式")
    description: str = Field(..., description="流程描述")
    nodes: List[TopologyNode] = Field(..., description="节点列表")
    edges: List[TopologyEdge] = Field(..., description="边列表")


# =============================================================================
# 审核流程定义数据
# =============================================================================

# normal 模式节点定义
NORMAL_NODES = [
    TopologyNode(
        id="__start__", name="开始", type="output",
        description="合同审核流程入口节点",
        required=True, inputs=["file_id", "mode"], outputs=["initial_state"],
    ),
    TopologyNode(
        id="contract_ocr", name="合同 OCR 识别", type="check",
        description="调用 OCR 服务识别合同文件中的结构化数据，提取合同编号、签署方、金额、条款等",
        required=True, inputs=["file_id", "file_type"], outputs=["ocr_result", "contract_data"],
    ),
    TopologyNode(
        id="clause_extraction", name="条款提取与分类", type="analyze",
        description="基于 OCR 结果提取合同关键条款，分类为付款条款、违约条款、保密条款、终止条款等",
        required=True, inputs=["contract_data"], outputs=["clause_list", "classification_result"],
    ),
    TopologyNode(
        id="compliance_check", name="合规性检查", type="check",
        description="检查合同条款是否符合法律法规：金额合规、条款完整性、法律效力、竞业限制等",
        required=True, inputs=["contract_data", "clause_list"], outputs=["compliance_result", "compliance_tags"],
    ),
    TopologyNode(
        id="risk_clause_analysis", name="风险条款分析", type="analyze",
        description="深度分析高风险条款：违约金过高、单方终止权、保密义务不对称、知识产权归属等",
        required=True, inputs=["clause_list", "compliance_result"], outputs=["risk_clause_result"],
    ),
    TopologyNode(
        id="legal_review", name="法律审核", type="analyze",
        description="综合合规检查和风险条款分析结果，给出法律审核意见和修改建议",
        required=True, inputs=["compliance_result", "risk_clause_result"], outputs=["legal_review_result"],
    ),
    TopologyNode(
        id="risk_assessment", name="风险评估", type="decision",
        description="综合所有审核结果，计算风险评分并确定风险等级（low/medium/high/critical）",
        required=True, inputs=["compliance_result", "risk_clause_result", "legal_review_result"],
        outputs=["risk_level", "risk_score", "risk_summary"],
    ),
    TopologyNode(
        id="auto_approve", name="自动通过", type="decision",
        description="低风险合同自动通过审核，生成审核通过报告",
        required=False, inputs=["risk_level"], outputs=["approve_result"],
    ),
    TopologyNode(
        id="legal_review_decision", name="法律审核决策", type="interrupt",
        description="中等风险合同需要人工审核决策，流程暂停等待法律顾问意见",
        required=False, inputs=["risk_level", "risk_summary"], outputs=["human_decision"],
    ),
    TopologyNode(
        id="escalate", name="上报审批", type="interrupt",
        description="高风险合同必须上报管理层审批",
        required=False, inputs=["risk_level", "risk_summary"], outputs=["escalate_decision"],
    ),
    TopologyNode(
        id="format_report", name="报告生成", type="output",
        description="汇总所有审核节点结果，生成结构化的合同审核报告",
        required=True, inputs=["risk_level", "risk_score", "all_results"], outputs=["final_report"],
    ),
    TopologyNode(
        id="__end__", name="结束", type="output",
        description="合同审核流程结束节点",
        required=True, inputs=["final_report"], outputs=["conclusion"],
    ),
]

# normal 模式边定义
NORMAL_EDGES = [
    TopologyEdge(source="__start__", target="contract_ocr", label=""),
    TopologyEdge(source="contract_ocr", target="clause_extraction", label=""),
    TopologyEdge(source="clause_extraction", target="compliance_check", label=""),
    TopologyEdge(source="compliance_check", target="risk_clause_analysis", label=""),
    TopologyEdge(source="risk_clause_analysis", target="legal_review", label=""),
    TopologyEdge(source="legal_review", target="risk_assessment", label=""),
    # 条件分支
    TopologyEdge(source="risk_assessment", target="auto_approve", condition="risk_level == 'low'", label="低风险"),
    TopologyEdge(source="risk_assessment", target="legal_review_decision", condition="risk_level == 'medium'", label="中等风险"),
    TopologyEdge(source="risk_assessment", target="escalate", condition="risk_level in ['high', 'critical']", label="高风险"),
    # 分支汇聚
    TopologyEdge(source="auto_approve", target="format_report", label=""),
    TopologyEdge(source="legal_review_decision", target="format_report", label=""),
    TopologyEdge(source="escalate", target="format_report", label=""),
    TopologyEdge(source="format_report", target="__end__", label=""),
]

# strict 模式额外节点
STRICT_EXTRA_NODES = [
    TopologyNode(
        id="clause_cross_validation", name="条款交叉验证", type="analyze",
        description="将合同条款与行业标准模板和历史合同进行交叉验证，识别异常条款模式",
        required=True, inputs=["clause_list", "classification_result"], outputs=["cross_validation_result"],
    ),
    TopologyNode(
        id="legal_compliance_check", name="法律合规专项检查", type="check",
        description="深度检查法律合规性：公司法条款、劳动法条款、知识产权条款、反垄断条款等",
        required=True, inputs=["contract_data", "cross_validation_result"], outputs=["legal_compliance_result"],
    ),
]

# strict 模式边定义
STRICT_EDGES = [
    TopologyEdge(source="__start__", target="contract_ocr", label=""),
    TopologyEdge(source="contract_ocr", target="clause_extraction", label=""),
    TopologyEdge(source="clause_extraction", target="compliance_check", label=""),
    TopologyEdge(source="compliance_check", target="clause_cross_validation", label=""),
    TopologyEdge(source="clause_cross_validation", target="risk_clause_analysis", label=""),
    TopologyEdge(source="risk_clause_analysis", target="legal_compliance_check", label=""),
    TopologyEdge(source="legal_compliance_check", target="legal_review", label=""),
    TopologyEdge(source="legal_review", target="risk_assessment", label=""),
    # 条件分支
    TopologyEdge(source="risk_assessment", target="auto_approve", condition="risk_level == 'low'", label="低风险"),
    TopologyEdge(source="risk_assessment", target="legal_review_decision", condition="risk_level == 'medium'", label="中等风险"),
    TopologyEdge(source="risk_assessment", target="escalate", condition="risk_level in ['high', 'critical']", label="高风险"),
    # 分支汇聚
    TopologyEdge(source="auto_approve", target="format_report", label=""),
    TopologyEdge(source="legal_review_decision", target="format_report", label=""),
    TopologyEdge(source="escalate", target="format_report", label=""),
    TopologyEdge(source="format_report", target="__end__", label=""),
]


# =============================================================================
# 拓扑查询端点
# =============================================================================

@topology_router.get(
    "/contract",
    response_model=ContractTopologyResponse,
    summary="获取合同审核流程拓扑",
    description="返回指定审核模式的合同审核流程拓扑结构",
)
async def get_contract_topology(mode: str = "normal") -> ContractTopologyResponse:
    """获取合同审核流程拓扑端点

    返回审核流程的完整拓扑结构，供前端渲染流程可视化图。
    """
    if mode not in ("normal", "strict"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"无效的审核模式 '{mode}'，仅支持 normal 或 strict",
        )

    if mode == "normal":
        nodes = NORMAL_NODES
        edges = NORMAL_EDGES
        description = (
            "智能合同审核标准流程：合同 OCR -> 条款提取 -> 合规性检查 -> "
            "风险条款分析 -> 法律审核 -> 风险评估 -> [条件分支: 低风险自动通过 / "
            "中等风险法律审核决策 / 高风险上报审批] -> 报告生成 -> 结束"
        )
    else:
        nodes = NORMAL_NODES + STRICT_EXTRA_NODES
        edges = STRICT_EDGES
        description = (
            "智能合同审核严格流程（增加法律合规专项检查）：合同 OCR -> 条款提取 -> "
            "合规性检查 -> 条款交叉验证 -> 风险条款分析 -> 法律合规专项检查 -> "
            "法律审核 -> 风险评估 -> [条件分支] -> 报告生成 -> 结束"
        )

    return ContractTopologyResponse(
        name="智能合同审核流程",
        mode=mode,
        description=description,
        nodes=nodes,
        edges=edges,
    )
