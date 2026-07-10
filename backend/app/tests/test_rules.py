"""
@fileoverview 合同合规规则单元测试
@description 智能合同审核系统中合规规则引擎的单元测试，验证合同风险评分计算和
  合同合规检查逻辑的正确性。

  测试覆盖范围：
  1. test_calculate_contract_risk_score_low — 低风险评分计算
  2. test_calculate_contract_risk_score_medium — 中等风险评分计算
  3. test_calculate_contract_risk_score_high — 高风险评分计算
  4. test_check_contract_compliance_pass — 合同合规检查通过
  5. test_check_contract_compliance_clause_risk — 合同条款风险检查

  合同风险评分算法说明：
  - 基础评分 0 分（完全合规）
  - 违约金过高（超过合同金额 20%）+15 分
  - 单方终止权条款 +10 分
  - 保密义务不对称 +10 分
  - 知识产权归属不清 +15 分
  - 竞业限制过宽 +10 分
  - 付款条款异常（无预付/全额后付）+10 分
  - 合同金额超过阈值（warning: 100000元 +10分, critical: 500000元 +30分）
  - 合计评分映射到风险等级：low(0-30)/medium(30-60)/high(60-80)/critical(80-100)

@author smart-review-contract 开源社区
@license MIT
"""

import pytest

from app.config.rules import calculate_contract_risk_score, check_contract_compliance, ComplianceResult, RiskLevel


# =============================================================================
# 风险评分计算测试
# =============================================================================

class TestCalculateContractRiskScore:
    """合同风险评分计算测试类"""

    @pytest.mark.asyncio
    async def test_calculate_contract_risk_score_low(self):
        """测试低风险合同评分计算

        场景：标准采购合同，所有条款合规，金额低于阈值
        预期：评分 0 分，风险等级 LOW
        """
        contract_data = {
            "amount": 50000.0,               # 合同金额：50000 元，低于 100000 元 warning 阈值
            "penalty_ratio": 5.0,            # 违约金比例：5%，低于 20% 阈值
            "has_unilateral_termination": False,  # 无单方终止权条款
            "confidentiality_asymmetric": False,   # 保密义务对称
            "ip_ownership_clear": True,          # 知识产权归属明确
            "restrictive_competition_scope": 0.0, # 无竞业限制条款
            "payment_terms_type": "standard",     # 标准付款条款
        }

        result = await calculate_contract_risk_score(contract_data)

        assert result.score == 0, f"低风险合同评分应为 0，实际为 {result.score}"
        assert result.level == RiskLevel.LOW, f"风险等级应为 LOW，实际为 {result.level}"

    @pytest.mark.asyncio
    async def test_calculate_contract_risk_score_medium(self):
        """测试中等风险合同评分计算

        场景：合同金额超过 warning 阈值，存在单方终止权条款
        预期：评分 >= 10（金额超标 +10 + 单方终止权 +10），等级 medium
        """
        contract_data = {
            "amount": 150000.0,              # 合同金额：150000 元，超过 warning 阈值 100000
            "penalty_ratio": 8.0,            # 违约金比例：8%，低于 20% 阈值（合规）
            "has_unilateral_termination": True,   # 存在单方终止权条款（+10分）
            "confidentiality_asymmetric": False,
            "ip_ownership_clear": True,
            "restrictive_competition_scope": 0.0,
            "payment_terms_type": "standard",
        }

        result = await calculate_contract_risk_score(contract_data)

        assert result.score >= 10, f"中等风险合同评分应 >= 10，实际为 {result.score}"
        assert result.score < 60, f"中等风险合同评分应 < 60，实际为 {result.score}"

    @pytest.mark.asyncio
    async def test_calculate_contract_risk_score_high(self):
        """测试高风险合同评分计算

        场景：合同金额超过 critical 阈值，违约金过高，知识产权归属不清
        预期：评分 >= 60（金额 +30 + 违约金 +15 + IP归属 +15 = 60），等级 HIGH/CRITICAL
        """
        contract_data = {
            "amount": 600000.0,              # 合同金额：600000 元，超过 critical 阈值 500000（+30分）
            "penalty_ratio": 25.0,           # 违约金比例：25%，超过 20% 阈值（+15分）
            "has_unilateral_termination": True,   # 单方终止权（+10分）
            "confidentiality_asymmetric": True,    # 保密义务不对称（+10分）
            "ip_ownership_clear": False,          # 知识产权归属不清（+15分）
            "restrictive_competition_scope": 2.0, # 竞业限制范围过宽（+10分）
            "payment_terms_type": "full_post_payment",  # 全额后付（+10分）
        }

        result = await calculate_contract_risk_score(contract_data)

        assert result.score >= 60, f"高风险合同评分应 >= 60，实际为 {result.score}"
        assert result.level in (RiskLevel.HIGH, RiskLevel.CRITICAL), \
            f"高风险合同等级应为 HIGH/CRITICAL，实际为 {result.level}"


# =============================================================================
# 合同合规检查测试
# =============================================================================

class TestCheckContractCompliance:
    """合同合规检查测试类"""

    @pytest.mark.asyncio
    async def test_check_contract_compliance_pass(self):
        """测试合规合同检查通过场景

        场景：合同金额 50000 元（低于阈值），所有条款合规
        预期：合规检查通过（passed=True）
        """
        contract_data = {
            "contract_id": "CTR-2024-001",
            "amount": 50000.0,
            "penalty_ratio": 5.0,
            "has_unilateral_termination": False,
            "confidentiality_asymmetric": False,
            "ip_ownership_clear": True,
            "payment_terms_type": "standard",
            "signing_date": "2024-01-15",
            "parties": [
                {"name": "甲方公司", "role": "buyer"},
                {"name": "乙方公司", "role": "supplier"},
            ],
        }

        result = await check_contract_compliance(contract_data)

        assert result.passed is True, f"合规合同应通过检查，实际为 {result.passed}"
        # 验证金额合规维度
        amount_tags = [tag for tag in result.compliance_tags if tag.dimension == "金额合规"]
        assert len(amount_tags) > 0, "应包含金额合规维度标记"
        assert amount_tags[0].passed is True, "金额合规维度应通过"

    @pytest.mark.asyncio
    async def test_check_contract_compliance_clause_risk(self):
        """测试合同条款风险合规检查

        场景：合同包含单方终止权条款和保密义务不对称
        预期：合规检查不通过（passed=False）
        """
        contract_data = {
            "contract_id": "CTR-2024-002",
            "amount": 200000.0,               # 超过 warning 阈值
            "penalty_ratio": 5.0,
            "has_unilateral_termination": True,   # 单方终止权条款（违规）
            "confidentiality_asymmetric": True,    # 保密义务不对称（违规）
            "ip_ownership_clear": True,
            "payment_terms_type": "standard",
            "signing_date": "2024-01-15",
            "parties": [
                {"name": "甲方公司", "role": "buyer"},
                {"name": "乙方公司", "role": "supplier"},
            ],
        }

        result = await check_contract_compliance(contract_data)

        assert result.passed is False, f"条款风险合同应不通过检查，实际为 {result.passed}"
        # 验证条款合规维度
        clause_tags = [tag for tag in result.compliance_tags if tag.dimension in ("条款合规", "单方终止权")]
        assert len(clause_tags) > 0, "应包含条款合规维度标记"
