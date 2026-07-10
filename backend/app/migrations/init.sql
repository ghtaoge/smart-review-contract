-- =============================================================================
-- 合同智能审核系统 - PostgreSQL 数据库初始化脚本
-- =============================================================================
-- 说明：此脚本用于创建合同审核应用所需的全部数据库表和索引
-- 版本：1.0.0
-- 数据库：PostgreSQL 15+
-- 注意：表名使用 contract_sessions / contract_messages / contract_files / contract_decisions
-- =============================================================================

-- 创建数据库（如需手动创建）
-- CREATE DATABASE smart_review_contract
--     WITH ENCODING = 'UTF8'
--     LC_COLLATE = 'zh_CN.UTF-8'
--     LC_CTYPE = 'zh_CN.UTF-8'
--     TEMPLATE = template0;

-- ------------------------------
-- 用户表：存储系统用户信息
-- ------------------------------
-- 用于认证和会话管理，支持多租户场景下的用户隔离
CREATE TABLE IF NOT EXISTS users (
    -- 主键：自增 ID
    id              BIGSERIAL        PRIMARY KEY,
    -- 用户名：唯一标识，用于登录认证
    username        VARCHAR(64)      NOT NULL UNIQUE,
    -- 密码哈希：bcrypt 加密存储，严禁存储明文密码
    hashed_password VARCHAR(128)     NOT NULL,
    -- 显示名称：用户在界面上的展示名称
    display_name    VARCHAR(64)      NOT NULL DEFAULT '',
    -- 租户 ID：多租户场景下的租户标识，0 表示超级管理员
    tenant_id       BIGINT           NOT NULL DEFAULT 0,
    -- 部门 ID：用户所属部门，用于数据权限过滤
    dept_id         BIGINT           NOT NULL DEFAULT 0,
    -- 用户角色：admin/legal_reviewer/submitter，决定功能权限
    --   admin: 系统管理员
    --   legal_reviewer: 法务审核人员
    --   submitter: 合同提交人员
    role            VARCHAR(32)      NOT NULL DEFAULT 'submitter',
    -- 是否启用：软禁用开关
    is_active       BOOLEAN          NOT NULL DEFAULT TRUE,
    -- 创建时间
    created_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW(),
    -- 更新时间
    updated_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW()
);

-- 用户名索引
CREATE INDEX IF NOT EXISTS idx_users_username ON users (username);
-- 租户+活跃状态复合索引
CREATE INDEX IF NOT EXISTS idx_users_tenant_active ON users (tenant_id, is_active);

-- ------------------------------
-- 合同审核会话表：存储每次合同审核的会话上下文
-- ------------------------------
-- 每个用户可以发起多次合同审核会话，每次会话对应一次完整的审核流程
-- 合同审核流程节点：contract_ocr → clause_extraction → essential_check →
-- risk_clause_detect → legal_compliance → risk_assessment →
-- (条件路由) → auto_approve / legal_review[interrupt] / legal_director[interrupt] →
-- format_report → END
CREATE TABLE IF NOT EXISTS contract_sessions (
    -- 主键：自增 ID
    id              BIGSERIAL        PRIMARY KEY,
    -- 用户 ID：关联发起审核的用户
    user_id         BIGINT           NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    -- 会话标题：用户或系统自动生成的会话描述
    title           VARCHAR(256)     NOT NULL DEFAULT '',
    -- 会话状态：active/completed/interrupted/error
    --   active: 正在审核中
    --   completed: 审核已完成
    --   interrupted: 等待法务审核决策（LangGraph interrupt）
    --   error: 审核流程异常终止
    status          VARCHAR(32)      NOT NULL DEFAULT 'active',
    -- 风险评分：0-100 加权评分，越高表示风险越大
    risk_score      FLOAT            NOT NULL DEFAULT 0.0,
    -- 风险等级：none/low/medium/high/critical
    --   none:     无风险（0~10），可自动通过（auto_approve）
    --   low:      低风险（10~30），留意但不阻断
    --   medium:   中风险（30~60），需法务审核（legal_review）
    --   high:     高风险（60~80），需法务总监审批（legal_director）
    --   critical: 严重风险（80~100），阻断合同签署
    risk_level      VARCHAR(16)      NOT NULL DEFAULT 'none',
    -- 会话元数据：JSON 字段，存储额外的会话级别信息
    metadata        JSONB            NOT NULL DEFAULT '{}',
    -- 创建时间
    created_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW(),
    -- 更新时间
    updated_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW()
);

-- 用户+状态复合索引
CREATE INDEX IF NOT EXISTS idx_contract_sessions_user_status ON contract_sessions (user_id, status);
-- 风险等级索引
CREATE INDEX IF NOT EXISTS idx_contract_sessions_risk_level ON contract_sessions (risk_level);
-- 创建时间降序索引
CREATE INDEX IF NOT EXISTS idx_contract_sessions_created_at ON contract_sessions (created_at DESC);

-- ------------------------------
-- 合同审核消息表：存储会话中的对话消息
-- ------------------------------
-- 支持流式写入和思考过程记录
CREATE TABLE IF NOT EXISTS contract_messages (
    -- 主键：自增 ID
    id              BIGSERIAL        PRIMARY KEY,
    -- 会话 ID：关联所属审核会话
    session_id      BIGINT           NOT NULL REFERENCES contract_sessions(id) ON DELETE CASCADE,
    -- 消息角色：user/assistant/system/tool
    role            VARCHAR(32)      NOT NULL,
    -- 消息内容：LLM 输出的审核分析文本，支持流式追加
    content         TEXT             NOT NULL DEFAULT '',
    -- 思考过程：LLM 的内部推理过程
    thinking        TEXT             NOT NULL DEFAULT '',
    -- 消息元数据：JSON 字段
    metadata        JSONB            NOT NULL DEFAULT '{}',
    -- 是否完成：流式写入完成标记
    is_final        BOOLEAN          NOT NULL DEFAULT FALSE,
    -- 创建时间
    created_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW(),
    -- 更新时间
    updated_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW()
);

-- 会话 ID 索引
CREATE INDEX IF NOT EXISTS idx_contract_messages_session_id ON contract_messages (session_id);
-- 角色+会话复合索引
CREATE INDEX IF NOT EXISTS idx_contract_messages_session_role ON contract_messages (session_id, role);
-- 创建时间索引
CREATE INDEX IF NOT EXISTS idx_contract_messages_created_at ON contract_messages (created_at);

-- ------------------------------
-- 合同文件表：存储用户上传的合同文件信息
-- ------------------------------
CREATE TABLE IF NOT EXISTS contract_files (
    -- 主键：自增 ID
    id              BIGSERIAL        PRIMARY KEY,
    -- 会话 ID：关联所属审核会话
    session_id      BIGINT           NOT NULL REFERENCES contract_sessions(id) ON DELETE CASCADE,
    -- 存储文件名：服务器上的唯一文件名（含时间戳前缀）
    filename        VARCHAR(256)     NOT NULL,
    -- 原始文件名：用户上传时的原始文件名
    original_name   VARCHAR(256)     NOT NULL,
    -- 文件类型：image/document/spreadsheet
    file_type       VARCHAR(32)      NOT NULL DEFAULT 'document',
    -- 文件大小（字节）
    file_size       BIGINT           NOT NULL DEFAULT 0,
    -- OCR 处理状态：pending/processing/completed/failed
    ocr_status      VARCHAR(32)      NOT NULL DEFAULT 'pending',
    -- OCR 识别结果：JSON 字段，存储 OCR 提取的结构化合同数据
    -- 包含：合同标题、甲乙方信息、条款编号、金额、签署日期等
    ocr_result      JSONB            NOT NULL DEFAULT '{}',
    -- 创建时间
    created_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW(),
    -- 更新时间
    updated_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW()
);

-- 会话 ID 索引
CREATE INDEX IF NOT EXISTS idx_contract_files_session_id ON contract_files (session_id);
-- OCR 状态索引
CREATE INDEX IF NOT EXISTS idx_contract_files_ocr_status ON contract_files (ocr_status);

-- ------------------------------
-- 合同审核决策表：存储审核流程中的关键决策节点
-- ------------------------------
-- 记录 LLM 或法务审核的决策结果，用于审计追溯和合规报告
-- 合同审核特有的决策类型：
--   auto_approve:    自动通过（低风险）
--   legal_review:    法务审核（中风险，interrupt等待法务意见）
--   legal_director:  法务总监审批（高风险，interrupt等待总监决策）
--   reject:          拒绝签署（严重风险）
CREATE TABLE IF NOT EXISTS contract_decisions (
    -- 主键：自增 ID
    id              BIGSERIAL        PRIMARY KEY,
    -- 会话 ID：关联所属审核会话
    session_id      BIGINT           NOT NULL REFERENCES contract_sessions(id) ON DELETE CASCADE,
    -- 决策类型：auto_approve/legal_review/legal_director/reject/escalate/modify
    decision_type   VARCHAR(32)      NOT NULL,
    -- 决策结果：JSON 字段，存储决策详情
    decision_result JSONB            NOT NULL DEFAULT '{}',
    -- 风险条目：JSON 字段，存储触发此决策的风险项列表
    risk_items      JSONB            NOT NULL DEFAULT '[]',
    -- 创建时间
    created_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW()
);

-- 会话 ID 索引
CREATE INDEX IF NOT EXISTS idx_contract_decisions_session_id ON contract_decisions (session_id);
-- 决策类型索引
CREATE INDEX IF NOT EXISTS idx_contract_decisions_type ON contract_decisions (decision_type);

-- ------------------------------
-- LangGraph Checkpoint 表（由 langgraph-checkpoint-postgres 自动创建）
-- ------------------------------
-- AsyncPostgresSaver 在首次初始化时会自动创建以下表：
--   checkpoints / checkpoint_blobs / checkpoint_writes
-- 此处无需手动创建

-- ------------------------------
-- LangGraph Store 表（由 langgraph-store-postgres 自动创建）
-- ------------------------------
-- PostgresStore 在首次初始化时会自动创建 store 表
-- 此处无需手动创建

-- =============================================================================
-- 初始化完成
-- =============================================================================
-- 提示：生产环境建议启用 Row Level Security (RLS) 实现多租户数据隔离
-- 提示：建议配置定期备份策略
-- =============================================================================
