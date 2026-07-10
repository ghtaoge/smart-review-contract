"""
@fileoverview LangGraph 图结构单元测试
@description 智能合同审核系统中 LangGraph 合同审核流程图的单元测试，验证图构建和
  执行的正确性。

  测试覆盖范围：
  1. test_graph_builds_without_checkpointer — 验证图可以不依赖 Checkpointer 构建
  2. test_graph_entry_point — 验证图的入口节点为 __start__

  图结构说明：
  - 合同审核流程图是 LangGraph StateGraph，包含合同审核专用节点
  - 入口节点 __start__，条件分支根据风险等级选择审核路径
  - interrupt 节点（legal_review_decision、escalate）在执行前暂停等待人工决策

@author smart-review-contract 开源社区
@license MIT
"""

import pytest

from app.modules.contract.graph import build_contract_review_graph
from app.modules.contract.state import ContractState


# =============================================================================
# 图构建测试
# =============================================================================

class TestGraphBuilds:
    """合同审核图构建测试类"""

    @pytest.mark.asyncio
    async def test_graph_builds_without_checkpointer(self):
        """测试图可以不依赖 Checkpointer 构建

        说明：Checkpointer 仅用于状态持久化，不影响图拓扑结构。
        验证内容：图实例成功创建，包含所有合同审核节点。
        """
        # 构建 LangGraph StateGraph（不提供 Checkpointer）
        contract_graph = build_contract_review_graph(
            checkpointer=None,
            store=None,
        )

        assert contract_graph is not None, "图实例不应为 None"

        # 编译图（使用内存检查点）
        from langgraph.checkpoint.memory import MemorySaver
        compiled_graph = contract_graph.compile(checkpointer=MemorySaver())

        assert compiled_graph is not None, "编译后的图实例不应为 None"

        # 验证核心合同审核节点存在
        node_names = list(compiled_graph.nodes.keys())
        required_nodes = [
            "contract_ocr",          # 合同 OCR 识别节点
            "clause_extraction",     # 条款提取节点
            "compliance_check",      # 合规性检查节点
            "risk_clause_analysis",  # 风险条款分析节点
            "risk_assessment",       # 风险评估节点
            "format_report",         # 报告生成节点
        ]

        for node_name in required_nodes:
            assert node_name in node_names, \
                f"图应包含节点 '{node_name}'，当前节点列表: {node_names}"

        # 验证条件分支节点存在
        conditional_nodes = ["auto_approve", "legal_review_decision", "escalate"]
        for node_name in conditional_nodes:
            assert node_name in node_names, \
                f"图应包含条件分支节点 '{node_name}'"

    @pytest.mark.asyncio
    async def test_graph_entry_point(self):
        """测试图的入口节点为 __start__

        验证：图包含 __start__ 和 __end__ 节点，执行结果包含初始字段。
        """
        contract_graph = build_contract_review_graph(
            checkpointer=None, store=None,
        )

        from langgraph.checkpoint.memory import MemorySaver
        compiled_graph = contract_graph.compile(checkpointer=MemorySaver())

        node_names = list(compiled_graph.nodes.keys())
        assert "__start__" in node_names, "图应包含 __start__ 入口节点"
        assert "__end__" in node_names, "图应包含 __end__ 终止节点"

        # 构建最小初始状态，验证执行
        initial_state = ContractState(
            file_id="test_contract.pdf",
            mode="normal",
            description="",
            user_id=1,
            username="test_user",
            messages=[],
            risk_level="low",
            risk_score=0.0,
        )

        config = {"configurable": {"thread_id": "test_contract_thread"}}
        result = await compiled_graph.ainvoke(initial_state, config=config)

        assert result is not None, "图执行结果不应为 None"
        assert "file_id" in result, "执行结果应包含 file_id 字段"
        assert result["file_id"] == "test_contract.pdf", "file_id 应保持初始值"
