"""
SSE 流式输出模块 — LangGraph 图执行的 Server-Sent Events 流式推送

本模块将 LangGraph 图的执行过程转换为 SSE 格式，
实现合同审核流程的实时流式输出。

合同审核 LangGraph 图节点流程：
contract_ocr → clause_extraction → essential_check → risk_clause_detect →
legal_compliance → risk_assessment → (条件路由) →
auto_approve / legal_review[interrupt] / legal_director[interrupt] →
format_report → END

回环：legal_review拒绝后 → clause_extraction重新提取 → 风险评估 → 再次分流

事件类型定义：
1. token     — LLM 输出的逐 token 流式推送
2. thinking  — LLM 思考过程的独立推送
3. tool_call — 工具调用事件（OCR识别、数据库查询等）
4. decision  — 条件路由决策事件
5. interrupt — 人工审核中断事件（核心功能）
6. error     — 执行错误事件
7. done      — 执行完成事件

版权声明：开源项目，MIT License
"""

import json
import logging
from typing import AsyncGenerator, Optional

from langgraph.types import Command

from app.config.settings import get_app_settings


# ============================================================================
# 日志配置
# ============================================================================
logger = logging.getLogger("smart-review-contract.streaming")


# ============================================================================
# 常量定义
# ============================================================================
TOKEN_BATCH_SIZE = 5


# ============================================================================
# Interrupt 辅助函数
# ============================================================================


def _interrupt_value(raw_interrupt) -> dict | str:
    """从 LangGraph Interrupt 事件中提取中断值

    合同审核场景中，interrupt 用于法律审核中断点：
    - legal_review: 法务审核人员审批决策
    - legal_director: 法务总监审批决策

    Args:
        raw_interrupt: LangGraph 原始 Interrupt 对象

    Returns:
        dict | str: 提取的中断值
    """
    if hasattr(raw_interrupt, "value"):
        return raw_interrupt.value
    if isinstance(raw_interrupt, dict):
        return raw_interrupt.get("value", raw_interrupt)
    return raw_interrupt


def _extract_interrupts(node_output) -> list[dict | str]:
    """从 LangGraph astream 输出中查找并提取所有 Interrupt 事件

    Args:
        node_output: astream 中某个节点的输出数据

    Returns:
        list[dict | str]: 所有提取的中断值列表
    """
    if isinstance(node_output, (list, tuple)):
        return [_interrupt_value(item) for item in node_output]

    if isinstance(node_output, dict) and "__interrupt__" in node_output:
        raw_interrupts = node_output.get("__interrupt__") or []
        if not isinstance(raw_interrupts, (list, tuple)):
            raw_interrupts = [raw_interrupts]
        return [_interrupt_value(item) for item in raw_interrupts]

    if hasattr(node_output, "interrupts") and node_output.interrupts:
        return [_interrupt_value(item) for item in node_output.interrupts]

    return []


# ============================================================================
# SSE 事件格式化辅助
# ============================================================================


def _format_sse_event(event_type: str, data: dict) -> str:
    """格式化单个 SSE 事件为标准 text/event-stream 格式

    Args:
        event_type: SSE 事件类型
        data: 事件数据字典

    Returns:
        str: 格式化后的 SSE 事件字符串
    """
    json_data = json.dumps(data, ensure_ascii=False)
    return f"event: {event_type}\ndata: {json_data}\n\n"


# ============================================================================
# 主流式输出函数
# ============================================================================


async def stream_graph_execution(
    graph,
    config: dict,
    input_data: dict | Command,
    session_id: str,
) -> AsyncGenerator[str, None]:
    """SSE 流式执行 LangGraph 图 — 将合同审核流程实时推送到前端

    此函数是 SSE 流式输出的核心入口。

    合同审核图的节点流程：
    contract_ocr → clause_extraction → essential_check →
    risk_clause_detect → legal_compliance → risk_assessment →
    (条件路由) → auto_approve / legal_review / legal_director →
    format_report → END

    条件路由标准：
    - 风险评分 0~20 → auto_approve（自动通过）
    - 风险评分 20~50 → legal_review（法务审核，interrupt）
    - 风险评分 50~80 → legal_director（法务总监审批，interrupt）
    - 风险评分 80~100 → 阻断合同签署

    回环处理：
    - legal_review 拒绝后 → clause_extraction 重新提取 → 风险评估 → 再次分流

    Args:
        graph: 编译后的 LangGraph 图实例
        config: LangGraph 执行配置 dict
        input_data: 图输入数据（dict 或 Command）
        session_id: 审核会话 ID

    Yields:
        str: SSE 格式的事件字符串
    """
    is_resume = isinstance(input_data, Command)

    # Token 批次缓冲区
    token_buffer: list[str] = []
    current_token_type: str = "output"
    current_node: str = ""

    # 发送开始事件
    if not is_resume:
        yield _format_sse_event("start", {
            "session_id": session_id,
            "status": "合同审核流程启动",
            "mode": "new",
        })
    else:
        yield _format_sse_event("start", {
            "session_id": session_id,
            "status": "恢复合同审核流程",
            "mode": "resume",
        })

    # 辅助函数：flush token 缓冲区
    async def flush_token_buffer() -> Optional[str]:
        if not token_buffer:
            return None
        merged_content = "".join(token_buffer)
        token_buffer.clear()
        return _format_sse_event("token", {
            "content": merged_content,
            "token_type": current_token_type,
            "node": current_node,
        })

    try:
        stream = graph.astream(input_data, config=config, stream_mode=["updates", "custom"])

        async for chunk in stream:
            mode, data = chunk

            # custom 模式事件处理 — Token 级别流式推送
            if mode == "custom":
                if not isinstance(data, dict):
                    yield _format_sse_event("custom", {"data": str(data)})
                    continue

                if "token" in data:
                    token_content = data["token"]
                    node_name = data.get("node", current_node)
                    token_type = data.get("token_type", "output")

                    if token_type != current_token_type and token_buffer:
                        sse_event = await flush_token_buffer()
                        if sse_event:
                            yield sse_event
                        current_token_type = token_type

                    current_node = node_name

                    if "\n" in token_content:
                        sse_event = await flush_token_buffer()
                        if sse_event:
                            yield sse_event
                        yield _format_sse_event("token", {
                            "content": token_content,
                            "token_type": token_type,
                            "node": node_name,
                        })
                        continue

                    token_buffer.append(token_content)

                    if len(token_buffer) >= TOKEN_BATCH_SIZE:
                        sse_event = await flush_token_buffer()
                        if sse_event:
                            yield sse_event

                elif "thinking_token" in data:
                    thinking_content = data["thinking_token"]
                    node_name = data.get("node", current_node)

                    if current_token_type != "thinking" and token_buffer:
                        sse_event = await flush_token_buffer()
                        if sse_event:
                            yield sse_event
                        current_token_type = "thinking"

                    current_node = node_name
                    token_buffer.append(thinking_content)

                    if len(token_buffer) >= TOKEN_BATCH_SIZE:
                        sse_event = await flush_token_buffer()
                        if sse_event:
                            yield sse_event

                elif "tool_call" in data:
                    sse_event = await flush_token_buffer()
                    if sse_event:
                        yield sse_event
                    yield _format_sse_event("tool_call", {
                        "tool": data["tool_call"].get("name", ""),
                        "args": data["tool_call"].get("args", {}),
                        "node": data.get("node", current_node),
                    })
                else:
                    yield _format_sse_event("custom", data)

            # updates 模式事件处理 — 节点级输出与 Interrupt 检测
            elif mode == "updates":
                for node_name, node_output in data.items():

                    # Interrupt 检测 — 人工审核中断点
                    # 合同审核的 interrupt 用于：legal_review / legal_director
                    interrupt_payloads = _extract_interrupts(node_output)

                    if node_name == "__interrupt__" and not interrupt_payloads:
                        state = await graph.aget_state(config)
                        for task in state.tasks:
                            if task.interrupts:
                                interrupt_payloads.append(_interrupt_value(task.interrupts[0]))
                                node_name = task.name
                                break

                    # 处理 Interrupt 事件
                    if interrupt_payloads:
                        sse_event = await flush_token_buffer()
                        if sse_event:
                            yield sse_event

                        interrupt_value = interrupt_payloads[0]
                        question_json = (
                            json.dumps(interrupt_value, ensure_ascii=False)
                            if isinstance(interrupt_value, dict)
                            else str(interrupt_value)
                        )

                        yield _format_sse_event("interrupt", {
                            "node": node_name,
                            "question": question_json,
                            "value": interrupt_value if isinstance(interrupt_value, dict) else {},
                            "session_id": session_id,
                        })
                        return

                    # 正常节点输出
                    yield _format_sse_event("node_start", {"node": node_name})

                    # 条件路由决策事件
                    # 合同审核条件路由：risk_assessment → auto_approve / legal_review / legal_director
                    if node_name == "route_after_risk" and isinstance(node_output, dict):
                        risk_level = node_output.get("risk_level", "")
                        next_node = node_output.get("next_node", "")
                        reason = node_output.get("reason", "")

                        if risk_level and next_node:
                            yield _format_sse_event("decision", {
                                "from_node": "risk_assessment",
                                "to_node": next_node,
                                "risk_level": risk_level,
                                "reason": reason,
                            })

                    current_node = node_name
                    yield _format_sse_event("node_end", {"node": node_name})

    except Exception as e:
        logger.error(f"图执行流式输出错误: {e}", exc_info=True)
        sse_event = await flush_token_buffer()
        if sse_event:
            yield sse_event

        yield _format_sse_event("error", {
            "message": str(e)[:500],
            "node": current_node,
            "session_id": session_id,
        })

        yield _format_sse_event("done", {
            "session_id": session_id,
            "status": "error",
            "error_message": str(e)[:200],
        })
        return

    # 流结束处理
    sse_event = await flush_token_buffer()
    if sse_event:
        yield sse_event

    state = await graph.aget_state(config)

    # 再次检查 Interrupt（兜底逻辑）
    if state.tasks:
        for task in state.tasks:
            if task.interrupts:
                interrupt_value = task.interrupts[0].value
                question_json = (
                    json.dumps(interrupt_value, ensure_ascii=False)
                    if isinstance(interrupt_value, dict)
                    else str(interrupt_value)
                )

                yield _format_sse_event("interrupt", {
                    "node": task.name,
                    "question": question_json,
                    "value": interrupt_value if isinstance(interrupt_value, dict) else {},
                    "session_id": session_id,
                })
                return

    # 图正常完成
    final_state = state.values

    review_report = final_state.get("review_report", "")
    risk_level = final_state.get("risk_level", "")
    approval_decision = final_state.get("approval_decision", "")

    yield _format_sse_event("done", {
        "session_id": session_id,
        "status": "completed",
        "review_report": review_report,
        "risk_level": risk_level,
        "approval_decision": approval_decision,
    })
