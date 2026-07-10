"""
@fileoverview 数据库操作单元测试
@description 智能合同审核系统中数据库操作的单元测试，验证用户创建、合同审核会话创建
  和消息内容追加逻辑的正确性。

  测试覆盖范围：
  1. test_create_and_get_user — 用户创建与查询
  2. test_create_contract_session — 合同审核会话创建
  3. test_message_content_append — 消息内容追加机制

  数据库表：contract_sessions, contract_messages, contract_files, contract_decisions

@author smart-review-contract 开源社区
@license MIT
"""

import pytest

from app.core.database import (
    create_user,
    get_user_by_username,
    create_session,
    append_message_content,
    finalize_message,
    create_message,
)


# =============================================================================
# 用户操作测试
# =============================================================================

class TestUserOperations:
    """用户数据库操作测试类"""

    @pytest.mark.asyncio
    async def test_create_and_get_user(self, conn):
        """测试用户创建与查询

        场景：创建新用户，按用户名查询，验证结果一致
        """
        test_username = "test_contract_user_001"
        test_hashed_password = "$2b$12$test_bcrypt_hash_format_placeholder"
        test_display_name = "合同测试用户"

        user_id = await create_user(
            conn=conn,
            username=test_username,
            hashed_password=test_hashed_password,
            display_name=test_display_name,
            tenant_id=0,
            dept_id=0,
            role="submitter",
        )

        assert user_id is not None, "用户 ID 不应为 None"
        assert user_id > 0, f"用户 ID 应为正整数，实际为 {user_id}"

        user = await get_user_by_username(conn=conn, username=test_username)

        assert user is not None, f"按用户名 '{test_username}' 查询结果不应为 None"
        assert user["username"] == test_username, \
            f"查询的用户名应为 '{test_username}'"
        assert user["hashed_password"] == test_hashed_password, \
            "查询的密码哈希应与创建时一致"
        assert user["is_active"] is True, "新用户的 is_active 应为 True"
        assert user["role"] == "submitter", "新用户的 role 应为 'submitter'"


# =============================================================================
# 合同审核会话测试
# =============================================================================

class TestSessionOperations:
    """合同审核会话数据库操作测试类"""

    @pytest.mark.asyncio
    async def test_create_contract_session(self, conn):
        """测试合同审核会话创建

        场景：创建合同审核会话记录，验证默认值
        """
        # 先创建测试用户
        test_username = "test_session_user_001"
        user_id = await create_user(
            conn=conn,
            username=test_username,
            hashed_password="$2b$12$test_hash",
            display_name="会话测试用户",
            tenant_id=0, dept_id=0, role="submitter",
        )

        # 创建合同审核会话（写入 contract_sessions 表）
        session_id = await create_session(
            conn=conn,
            user_id=user_id,
            title="测试合同审核会话 - SaaS 服务合同",
            status="active",
            metadata={
                "thread_id": "thread_contract_test_001",
                "file_id": "test_contract.pdf",
                "mode": "normal",
            },
        )

        assert session_id is not None, "会话 ID 不应为 None"
        assert session_id > 0, f"会话 ID 应为正整数"

        # 查询验证会话字段
        session = await conn.fetchrow(
            "SELECT id, user_id, title, status, risk_score, risk_level FROM contract_sessions WHERE id = $1",
            session_id,
        )

        assert session is not None, "会话查询结果不应为 None"
        assert session["user_id"] == user_id, "会话的 user_id 应与创建时一致"
        assert session["title"] == "测试合同审核会话 - SaaS 服务合同"
        assert session["status"] == "active", "新会话状态应为 'active'"
        assert session["risk_score"] == 0.0, "新会话风险评分应为 0.0"
        assert session["risk_level"] == "low", "新会话风险等级应为 'low'"


# =============================================================================
# 消息内容追加测试
# =============================================================================

class TestMessageOperations:
    """合同审核消息数据库操作测试类"""

    @pytest.mark.asyncio
    async def test_message_content_append(self, conn):
        """测试消息内容追加机制

        场景：创建空内容消息，分次追加内容，最终标记完成
        预期：内容逐步拼接，is_final 最终为 True
        """
        # 创建测试用户和会话
        test_username = "test_msg_user_001"
        user_id = await create_user(
            conn=conn, username=test_username,
            hashed_password="$2b$12$test_hash",
            display_name="消息测试用户",
            tenant_id=0, dept_id=0, role="submitter",
        )

        session_id = await create_session(
            conn=conn, user_id=user_id,
            title="合同审核消息追加测试",
            status="active",
            metadata={"thread_id": "thread_msg_test"},
        )

        # 创建空内容消息
        message_id = await create_message(
            conn=conn, session_id=session_id,
            role="assistant", content="", thinking="", is_final=False,
        )

        assert message_id > 0, f"消息 ID 应为正整数"

        # 第一次追加：合同审核开始
        await append_message_content(
            conn=conn, message_id=message_id,
            content_chunk="合同审核开始...",
        )

        msg_after_first = await conn.fetchrow(
            "SELECT content, is_final FROM contract_messages WHERE id = $1",
            message_id,
        )
        assert msg_after_first["content"] == "合同审核开始...", \
            f"第一次追加后内容应为 '合同审核开始...'"

        # 第二次追加：条款合规分析
        await append_message_content(
            conn=conn, message_id=message_id,
            content_chunk="条款合规分析完成，违约条款风险可控...",
        )

        msg_after_second = await conn.fetchrow(
            "SELECT content FROM contract_messages WHERE id = $1",
            message_id,
        )
        assert msg_after_second["content"] == "合同审核开始...条款合规分析完成，违约条款风险可控...", \
            "第二次追加后内容应为拼接文本"

        # 第三次追加：审核结论
        await append_message_content(
            conn=conn, message_id=message_id,
            content_chunk="建议签署此合同。",
        )

        msg_after_third = await conn.fetchrow(
            "SELECT content FROM contract_messages WHERE id = $1",
            message_id,
        )
        assert msg_after_third["content"] == "合同审核开始...条款合规分析完成，违约条款风险可控...建议签署此合同。", \
            "第三次追加后内容应为完整拼接文本"

        # 标记消息为完成
        await finalize_message(conn=conn, message_id=message_id)

        msg_final = await conn.fetchrow(
            "SELECT content, is_final FROM contract_messages WHERE id = $1",
            message_id,
        )
        assert msg_final["is_final"] is True, "完成标记后 is_final 应为 True"
