"""
@fileoverview 合同审核节点函数单元测试
@description 智能合同审核系统中审核节点函数的单元测试，验证合规检查节点和
  自动通过节点的逻辑正确性。

  测试覆盖范围：
  1. test_compliance_check_node — 合规检查节点：验证合同合规检查逻辑
  2. test_auto_approve_node — 自动通过节点：验证低风险合同的自动通过逻辑

  节点函数说明：
  - compliance_check_node：接收 OCR 结果和条款信息，执行合规检查
  - auto_approve_node：接收低风险状态，生成自动通过决策

@author smart-review-contract 开源社区
@license MIT
"""

import pytest

from app.modules.contract.nodes import compliance_check_node, auto_approve_node
from app.modules.contract.state import ContractState


# =============================================================================
# 合规检查节点测试
# =============================================================================

class TestComplianceCheckNode:
    """合同合规检查节点测试类"""

    @pytest.mark.asyncio
    async def test_compliance_check_node(self):
        """测试合同合规检查节点执行

        场景：输入包含 OCR 结果和条款提取信息，合同金额合规，条款合规
        预期：输出包含 compliance_result 和 compliance_tags
        """
        # 构建合规检查节点的输入状态
        state = ContractState(
            file_id="test_contract.pdf",
            mode="normal",
            description="",
            user_id=1,
            username="test_user",
            messages=[
                {"role": "tool", "content": "合同 OCR 识别完成"},
                {"role": "assistant", "content": "条款提取完成，分类为付款条款、违约条款"},
            ],
            ocr_result={
                "contract_id": "CTR-2024-001",
                "amount": 50000.0,
                "signing_date": "2024-01-15",
                "parties": ["甲方公司", "乙方公司"],
            },
            clause_list=[
                {"type": "payment", "content": "付款条款：30天内支付50%，验收后支付50%", "risk": "low"},
                {"type": "penalty", "content": "违约金：合同金额5%", "risk": "low"},
            ],
            classification_result={
                "contract_type": "service_purchase",
                "confidence": 0.92,
            },
            risk_level="low",
            risk_score=0.0,
        )

        result = await compliance_check_node(state)

        # 验证合规检查输出字段
        assert "compliance_result" in result, "合规检查结果应包含 compliance_result 字段"
        assert "compliance_tags" in result, "合规检查结果应包含 compliance_tags 字段"

        # 验证合规结果包含 passed 标记
        compliance_result = result["compliance_result"]
        assert "passed" in compliance_result, "合规结果应包含 passed 标记"

        # 验证合规标记非空
        compliance_tags = result["compliance_tags"]
        assert len(compliance_tags) > 0, "合规标记列表不应为空"

        # 验证合规标记维度
        tag_dimensions = [tag["dimension"] for tag in compliance_tags]
        assert "金额合规" in tag_dimensions, "合规标记应包含金额合规维度"
        assert "条款合规" in tag_dimensions, "合规标记应包含条款合规维度"


# =============================================================================
# 自动通过节点测试
# =============================================================================

class TestAutoApproveNode:
    """合同自动通过节点测试类"""

    @pytest.mark.asyncio
    async def test_auto_approve_node(self):
        """测试低风险合同自动通过节点执行

        场景：风险等级 low，合规检查通过，法律审核通过
        预期：输出 approve_result，决策类型 approve，结论 approved
        """
        state = ContractState(
            file_id="test_contract.pdf",
            mode="normal",
            description="",
            user_id=1,
            username="test_user",
            messages=[
                {"role": "assistant", "content": "合规检查全部通过"},
                {"role": "assistant", "content": "法律审核通过，无风险条款"},
            ],
            compliance_result={"passed": True, "details": "所有合规维度通过"},
            risk_clause_result={"risk_clauses": [], "overall_risk": "low"},
            legal_review_result={"approved": True, "suggestions": []},
            risk_level="low",
            risk_score=15.0,
        )

        result = await auto_approve_node(state)

        assert "approve_result" in result, "自动通过结果应包含 approve_result 字段"

        approve_result = result["approve_result"]
        assert approve_result.get("decision_type") == "approve", \
            f"自动通过决策类型应为 approve，实际为 {approve_result.get('decision_type')}"

        assert result.get("conclusion") == "approved", \
            f"审核结论应为 approved，实际为 {result.get('conclusion')}"
