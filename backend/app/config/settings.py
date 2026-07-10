"""
合同智能审核系统 — 全局配置模块

本模块基于 Pydantic Settings 实现统一配置管理，所有配置项均从环境变量加载，
支持多环境部署（开发/测试/预发/生产）。配置采用单例模式确保全局唯一实例，
避免重复加载与配置漂移。

模块包含以下配置类：
- LLMConfig        — 大语言模型多供应商配置（DeepSeek / 通义千问 / OpenAI / 豆包）
- OCRConfig        — OCR 识别服务配置
- ContractThresholdConfig — 合同审核风险阈值配置（盖章/金额/付款/风险条款/到期/异常条款）
- DatabaseConfig   — 数据库连接池配置
- JWTConfig        — JWT 认证配置
- FileUploadConfig — 文件上传限制配置
- AppSettings      — 顶层配置聚合类（单例模式）

使用方式：
    from app.config.settings import get_app_settings
    settings = get_app_settings()
    api_key = settings.llm.deepseek.api_key

设计原则：
    1. 所有敏感信息（API Key、数据库密码、JWT Secret）必须通过环境变量注入，
       严禁硬编码或写入代码仓库。
    2. 默认值仅供本地开发使用，生产环境必须覆盖。
    3. 配置项之间无循环依赖，按层级从上到下加载。

版权声明：开源项目，MIT License
"""

from functools import lru_cache
from typing import Dict, List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# ============================================================================
# LLM 多供应商配置
# ============================================================================


class SingleLLMProviderConfig(BaseSettings):
    """
    单个 LLM 供应商配置

    每个供应商（DeepSeek / 通义千问 / OpenAI / 豆包）独立的 API 连接参数。
    系统运行时根据任务类型选择不同供应商，实现成本优化与容灾切换。

    Attributes:
        api_key:     API 密钥，从环境变量注入，禁止硬编码
        base_url:    API 服务基础 URL，含协议与域名，不含路径部分
        model_name:  模型标识符，用于 API 请求的 model 参数
        temperature: 采样温度，0.0~2.0 之间；审核场景默认 0.1 以确保确定性输出
        max_tokens:  单次请求最大生成 token 数，防止无限生成导致资源浪费
    """

    model_config = SettingsConfigDict(populate_by_name=True)

    # API 密钥 — 必须通过环境变量注入，此处 "your-api-key" 仅作占位符
    api_key: str = Field(
        default="your-api-key",
        alias="LLM_API_KEY",
        description="LLM 供应商 API 密钥，从环境变量读取。"
                    "占位符 'your-api-key' 仅用于开发提示，生产环境必须替换为真实密钥。",
    )

    # API 基础 URL — 不同供应商的 API 入口地址不同
    base_url: str = Field(
        default="https://api.deepseek.com",
        alias="LLM_BASE_URL",
        description="LLM 供应商 API 基础 URL。包含协议和域名，不含接口路径。",
    )

    # 模型名称 — 用于 chat completion 请求中的 model 参数
    model_name: str = Field(
        default="deepseek-chat",
        alias="LLM_MODEL_NAME",
        description="LLM 模型标识符，对应 API 请求中 model 参数的值。",
    )

    # 采样温度 — 合同审核场景必须使用低温度（默认 0.1），确保输出确定性
    # 合同合规判定不可含随机性，同一合同不应因随机采样产出不同结论
    temperature: float = Field(
        default=0.1,
        ge=0.0,
        le=2.0,
        alias="LLM_TEMPERATURE",
        description="LLM 采样温度（0.0~2.0）。合同审核场景默认 0.1 —— "
                    "合规判定需要确定性输出，同一合同不应因随机采样产生不同结论。",
    )

    # 最大生成 token 数 — 合同审核结果通常较长（条款分析+风险评估+合规结论）
    max_tokens: int = Field(
        default=2048,
        ge=1,
        le=8192,
        alias="LLM_MAX_TOKENS",
        description="单次 LLM 请求最大生成 token 数。默认 2048 可覆盖大部分合同审核场景。",
    )


class LLMConfig(BaseSettings):
    """
    LLM 多供应商聚合配置

    系统支持四个 LLM 供应商，按任务类型与容灾策略分配：
    - deepseek: 主力供应商，负责条款提取、合规审查、风险评估等核心任务
    - qwen:     辅助供应商，用于意图解析、摘要生成等轻量任务
    - openai:   备选供应商，在 deepseek 服务不可用时自动切换
    - doubao:   特定场景供应商，用于 OCR 辅助识别与结构化提取
    """

    model_config = SettingsConfigDict(
        env_prefix="LLM_",
        env_nested_delimiter="__",
    )

    # DeepSeek — 主力合同审核引擎
    deepseek: SingleLLMProviderConfig = Field(
        default_factory=SingleLLMProviderConfig,
        description="DeepSeek 供应商配置 —— 系统主力合同审核引擎。",
    )

    # 通义千问 — 辅助轻量任务引擎
    qwen: SingleLLMProviderConfig = Field(
        default_factory=lambda: SingleLLMProviderConfig(
            api_key="your-api-key",
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            model_name="qwen-plus",
            temperature=0.3,
            max_tokens=1024,
        ),
        description="通义千问供应商配置 —— 辅助引擎。",
    )

    # OpenAI — 容灾备选引擎
    openai: SingleLLMProviderConfig = Field(
        default_factory=lambda: SingleLLMProviderConfig(
            api_key="your-api-key",
            base_url="https://api.openai.com/v1",
            model_name="gpt-4o-mini",
            temperature=0.1,
            max_tokens=2048,
        ),
        description="OpenAI 供应商配置 —— 容灾备选引擎。",
    )

    # 豆包 — OCR 辅助与结构化提取
    doubao: SingleLLMProviderConfig = Field(
        default_factory=lambda: SingleLLMProviderConfig(
            api_key="your-api-key",
            base_url="https://ark.cn-beijing.volces.com/api/v3",
            model_name="doubao-1.5-pro-32k",
            temperature=0.2,
            max_tokens=4096,
        ),
        description="豆包供应商配置 —— OCR 辅助引擎。",
    )

    # 默认供应商名称
    default_provider: str = Field(
        default="deepseek",
        alias="LLM_DEFAULT_PROVIDER",
        description="默认 LLM 供应商标识。可选值：deepseek / qwen / openai / doubao。",
    )

    @field_validator("default_provider")
    @classmethod
    def validate_provider_name(cls, v: str) -> str:
        """校验供应商名称是否合法"""
        allowed = {"deepseek", "qwen", "openai", "doubao"}
        if v not in allowed:
            raise ValueError(
                f"LLM 供应商名称 '{v}' 不合法，可选值：{allowed}。"
                f"请通过环境变量 LLM_DEFAULT_PROVIDER 设置。"
            )
        return v


# ============================================================================
# OCR 服务配置
# ============================================================================


class OCRConfig(BaseSettings):
    """
    OCR 识别服务配置

    合同审核场景中，合同文件需先通过 OCR 提取文本信息，
    再由 LLM 进行条款分析与合规审查。

    支持的 OCR 供应商：
    - tencent:  腾讯云 OCR（通用印刷体/合同专用）
    - aliyun:   阿里云 OCR（表格识别/合同识别）
    - baidu:    百度云 OCR（通用文字/票据识别）
    - local:    本地 PaddleOCR（离线部署）

    Attributes:
        provider:          OCR 供应商标识
        api_key:           OCR API 密钥（local 模式可为空）
        base_url:          OCR API 基础 URL
        contract_ocr_endpoint: 合同专用 OCR 接口路径
        general_ocr_endpoint:  通用文字 OCR 接口路径
    """

    # OCR 供应商标识 — 决定调用哪个 OCR 服务的 API
    # 合同审核推荐 tencent（合同文本识别准确率高）
    provider: str = Field(
        default="tencent",
        alias="OCR_PROVIDER",
        description="OCR 供应商标识。可选值：tencent / aliyun / baidu / local。"
                    "合同审核推荐 tencent（合同文本识别准确率高）。",
    )

    api_key: str = Field(
        default="your-api-key",
        alias="OCR_API_KEY",
        description="OCR API 密钥。从云服务商控制台获取，local 模式可留空。",
    )

    base_url: str = Field(
        default="https://ocr.tencentcloudapi.com",
        alias="OCR_BASE_URL",
        description="OCR API 基础 URL。不同供应商地址不同。",
    )

    # 合同专用 OCR 接口路径 — 拼接在 base_url 后
    # 此接口针对合同格式优化，提取字段包括：
    #   合同标题、甲乙方信息、条款编号、金额、签署日期、盖章区域等
    contract_ocr_endpoint: str = Field(
        default="/contract/general",
        alias="OCR_CONTRACT_ENDPOINT",
        description="合同专用 OCR 接口路径，针对合同格式优化。"
                    "提取合同标题、甲乙方信息、条款编号、金额、签署日期等字段。",
    )

    # 通用文字 OCR 接口路径 — 用于非标准合同文件
    general_ocr_endpoint: str = Field(
        default="/general/basic",
        alias="OCR_GENERAL_ENDPOINT",
        description="通用文字 OCR 接口路径，用于非标准合同文件。",
    )


# ============================================================================
# 合同审核风险阈值配置
# ============================================================================


class ContractThresholdConfig(BaseSettings):
    """
    合同审核风险阈值配置

    定义合同审核中各类风险的量化判定标准。阈值分为两个等级：
    - warning（预警级）：提示性风险，需人工复核但不阻断流程
    - critical（严重级）：阻断性风险，自动拦截并强制法律审批

    合同审核特有的风险维度：
    - 缺少盖章：合同缺少双方盖章/签字，法律效力存疑
    - 缺少金额条款：合同缺少金额/价格条款，核心条款缺失
    - 缺少付款条款：合同缺少付款方式/时间条款，执行风险
    - 风险条款检测：合同中包含不利条款（如单方解除权、高额违约金）
    - 合同到期风险：合同即将到期或已过期，续签风险
    - 异常条款：合同中出现不常见的异常条款组合

    Attributes:
        missing_seal_threshold:              缺少盖章判定阈值
        missing_amount_threshold:            缺少金额条款判定阈值
        missing_payment_terms_threshold:     缺少付款条款判定阈值
        risk_clause_detection_threshold:     风险条款检测置信度阈值
        contract_expiry_risk_days:           合同到期风险天数阈值
        abnormal_clause_threshold:           异常条款判定置信度阈值
    """

    # ---- 缺少盖章阈值 ----
    # 业务背景：合同缺少盖章/签字是法律效力缺陷，属严重合规问题
    # threshold=0 表示布尔型规则：任何缺失即触发 critical 级风险
    # 合同盖章是法律有效性的基本要求，缺失则合同可能无效
    missing_seal_threshold: float = Field(
        default=0.0,
        ge=0.0,
        alias="CONTRACT_MISSING_SEAL_THRESHOLD",
        description="缺少盖章判定阈值。threshold=0 表示布尔型规则，"
                    "任何缺失即触发 critical 级风险。合同盖章是法律有效性的基本要求。",
    )

    # ---- 缺少金额条款阈值 ----
    # 业务背景：合同缺少金额/价格条款是核心条款缺失，无法执行合同
    # threshold=0 表示布尔型规则：任何缺失即触发 critical 级风险
    # 金额条款是合同的核心商业条款，缺失导致合同无法执行
    missing_amount_threshold: float = Field(
        default=0.0,
        ge=0.0,
        alias="CONTRACT_MISSING_AMOUNT_THRESHOLD",
        description="缺少金额条款判定阈值。threshold=0 表示布尔型规则，"
                    "任何缺失即触发 critical 级风险。金额条款是合同核心商业条款。",
    )

    # ---- 缺少付款条款阈值 ----
    # 业务背景：合同缺少付款方式/时间条款影响合同执行
    # warning级：可补充约定，但需提示复核
    # threshold=0 表示布尔型规则：任何缺失即触发 warning 级风险
    missing_payment_terms_threshold: float = Field(
        default=0.0,
        ge=0.0,
        alias="CONTRACT_MISSING_PAYMENT_TERMS_THRESHOLD",
        description="缺少付款条款判定阈值。threshold=0 表示布尔型规则，"
                    "任何缺失即触发 warning 级风险。付款条款可补充约定但需复核。",
    )

    # ---- 风险条款检测阈值 ----
    # 业务背景：LLM 对合同条款进行风险检测，置信度超过阈值时标记为风险条款
    # 风险条款示例：单方解除权、高额违约金、免责条款、排他性条款
    # threshold=0.6：LLM 判定风险置信度超过60%时标记为风险条款
    risk_clause_detection_threshold: float = Field(
        default=0.6,
        ge=0.0,
        le=1.0,
        alias="CONTRACT_RISK_CLAUSE_THRESHOLD",
        description="风险条款检测置信度阈值（0~1）。LLM判定风险置信度超过0.6时"
                    "标记为风险条款。示例：单方解除权、高额违约金、免责条款。",
    )

    # ---- 合同到期风险天数阈值 ----
    # 业务背景：合同即将到期或已过期需续签/重新审核
    # 默认90天：合同到期前90天触发预警，提前准备续签
    # 过期合同涉及法律风险（自动续约条款/终止义务）
    contract_expiry_risk_days: int = Field(
        default=90,
        ge=1,
        alias="CONTRACT_EXPIRY_RISK_DAYS",
        description="合同到期风险天数阈值。合同到期前90天触发预警，"
                    "提前准备续签。过期合同涉及自动续约/终止义务风险。",
    )

    # ---- 异常条款阈值 ----
    # 业务背景：合同中出现不常见的异常条款组合需人工判断
    # LLM 判定异常置信度超过0.6时标记为异常条款
    # 异常条款示例：过度限制性条款、不可协商条款、与行业惯例不符条款
    abnormal_clause_threshold: float = Field(
        default=0.6,
        ge=0.0,
        le=1.0,
        alias="CONTRACT_ABNORMAL_CLAUSE_THRESHOLD",
        description="异常条款判定置信度阈值（0~1）。LLM判定异常置信度超过0.6时"
                    "标记为异常条款。示例：过度限制性条款、与行业惯例不符条款。",
    )


# ============================================================================
# 数据库配置
# ============================================================================


class DatabaseConfig(BaseSettings):
    """
    数据库连接与连接池配置

    使用 PostgreSQL 作为主数据库，存储合同审核记录、条款信息、风险日志等业务数据。
    asyncpg 连接池参数需根据并发量与服务器资源合理设置。

    Attributes:
        host:            数据库主机地址
        port:            数据库端口
        database:        数据库名称
        user:            数据库用户名
        password:        数据库密码（从环境变量注入）
        min_connections:  连接池最小连接数
        max_connections:  连接池最大连接数
    """

    host: str = Field(
        default="localhost",
        alias="DB_HOST",
        description="PostgreSQL 数据库主机地址。",
    )

    port: int = Field(
        default=5432,
        ge=1,
        le=65535,
        alias="DB_PORT",
        description="PostgreSQL 数据库端口。默认 5432。",
    )

    # 合同审核专用数据库 — 建议命名：smart_review_contract
    database: str = Field(
        default="smart_review_contract",
        alias="DB_DATABASE",
        description="PostgreSQL 数据库名称。合同审核专用数据库，默认 smart_review_contract。",
    )

    user: str = Field(
        default="postgres",
        alias="DB_USER",
        description="PostgreSQL 数据库用户名。",
    )

    password: str = Field(
        default="your-db-password",
        alias="DB_PASSWORD",
        description="PostgreSQL 数据库密码。必须通过环境变量注入。",
    )

    min_connections: int = Field(
        default=2,
        ge=1,
        alias="DB_MIN_CONNECTIONS",
        description="连接池最小连接数。默认 2。",
    )

    max_connections: int = Field(
        default=10,
        ge=1,
        alias="DB_MAX_CONNECTIONS",
        description="连接池最大连接数。默认 10。",
    )

    def get_dsn(self) -> str:
        """构建 PostgreSQL 连接 DSN 字符串

        返回格式：postgresql://user:password@host:port/database

        Returns:
            str: PostgreSQL 连接 DSN 字符串
        """
        return (
            f"postgresql://{self.user}:{self.password}"
            f"@{self.host}:{self.port}/{self.database}"
        )


# ============================================================================
# JWT 认证配置
# ============================================================================


class JWTConfig(BaseSettings):
    """
    JWT 认证配置

    合同审核系统使用 JWT 进行用户身份认证。
    Token 通过 HTTP 头 x-token 传递（与 SCRM 系统统一）。

    Attributes:
        secret:                JWT 签名密钥
        algorithm:             JWT 签名算法
        access_token_expire_minutes:  Access Token 过期时间（分钟）
        refresh_token_expire_minutes: Refresh Token 过期时间（分钟）
    """

    secret: str = Field(
        default="your-jwt-secret-change-in-production",
        alias="JWT_SECRET",
        description="JWT 签名密钥。必须通过环境变量注入，建议长度 >= 32 字符。"
                    "生产环境使用强随机密钥（openssl rand -hex 32 生成）。",
    )

    algorithm: str = Field(
        default="HS256",
        alias="JWT_ALGORITHM",
        description="JWT 签名算法。默认 HS256。",
    )

    # 合同审核系统操作时效性较强，120 分钟可覆盖完整的审核会话
    access_token_expire_minutes: int = Field(
        default=120,
        ge=1,
        alias="JWT_ACCESS_TOKEN_EXPIRE_MINUTES",
        description="Access Token 过期时间（分钟）。默认 120 分钟。",
    )

    refresh_token_expire_minutes: int = Field(
        default=10080,
        ge=1,
        alias="JWT_REFRESH_TOKEN_EXPIRE_MINUTES",
        description="Refresh Token 过期时间（分钟）。默认 10080 分钟（7 天）。",
    )


# ============================================================================
# 文件上传配置
# ============================================================================


class FileUploadConfig(BaseSettings):
    """
    文件上传限制配置

    合同审核涉及合同文件（PDF/Word/图片）上传。
    需合理限制文件大小与类型，防止恶意上传与存储资源滥用。

    Attributes:
        max_size_mb:          单文件最大尺寸（MB）
        allowed_extensions:   允许的文件扩展名列表
        upload_dir:           上传文件存储目录
        max_files_per_review: 单次审核最大附件数量
    """

    max_size_mb: int = Field(
        default=10,
        ge=1,
        le=100,
        alias="UPLOAD_MAX_SIZE_MB",
        description="单文件最大尺寸（MB）。默认 10MB。",
    )

    # 合同文件常见格式：
    # pdf：电子合同（最常见）
    # doc/docx：Word 合同草稿
    # jpg/jpeg/png：合同扫描件/照片
    # xls/xlsx：合同附件数据
    allowed_extensions: List[str] = Field(
        default=["pdf", "doc", "docx", "jpg", "jpeg", "png", "xls", "xlsx"],
        alias="UPLOAD_ALLOWED_EXTENSIONS",
        description="允许上传的文件扩展名白名单。合同常见格式：pdf/doc/docx/jpg/jpeg/png。",
    )

    upload_dir: str = Field(
        default="./uploads",
        alias="UPLOAD_DIR",
        description="上传文件本地存储目录。默认 ./uploads。",
    )

    max_files_per_review: int = Field(
        default=10,
        ge=1,
        le=50,
        alias="UPLOAD_MAX_FILES_PER_REVIEW",
        description="单次审核最大附件数量。默认 10。",
    )


# ============================================================================
# 顶层配置聚合类（单例模式）
# ============================================================================


class AppSettings(BaseSettings):
    """
    合同智能审核系统 — 顶层配置聚合类

    将所有子模块配置聚合到一个对象中，通过单例模式确保全局唯一实例。
    配置优先级：环境变量 > .env 文件 > 默认值

    使用方式：
        from app.config.settings import get_app_settings
        settings = get_app_settings()

    Attributes:
        app_name:      应用名称
        app_version:   应用版本号
        environment:   运行环境标识（dev/fat/uat/prod）
        debug:         是否启用调试模式
        log_level:     日志级别
        llm:           LLM 多供应商配置
        ocr:           OCR 服务配置
        contract_threshold: 合同审核风险阈值配置
        database:      数据库配置
        jwt:           JWT 认证配置
        file_upload:   文件上传配置
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_file_extra=[".env.prod", ".env.uat", ".env.dev"],
        env_prefix="SMART_",
        env_nested_delimiter="__",
    )

    # ---- 应用基础信息 ----

    app_name: str = Field(
        default="smart-review-contract",
        alias="SMART_APP_NAME",
        description="应用名称。默认 smart-review-contract。",
    )

    app_version: str = Field(
        default="1.0.0",
        alias="SMART_APP_VERSION",
        description="应用版本号，遵循 SemVer 规范。",
    )

    environment: str = Field(
        default="dev",
        alias="SMART_ENVIRONMENT",
        description="运行环境标识。可选值：dev / fat / uat / prod。",
    )

    debug: bool = Field(
        default=False,
        alias="SMART_DEBUG",
        description="调试模式开关。生产环境必须关闭。",
    )

    log_level: str = Field(
        default="INFO",
        alias="SMART_LOG_LEVEL",
        description="日志级别。可选 DEBUG / INFO / WARNING / ERROR / CRITICAL。",
    )

    # ---- 子模块配置聚合 ----

    llm: LLMConfig = Field(
        default_factory=LLMConfig,
        description="LLM 多供应商配置。",
    )

    ocr: OCRConfig = Field(
        default_factory=OCRConfig,
        description="OCR 服务配置。",
    )

    # 合同审核风险阈值配置 — 合规审查的量化判定标准
    contract_threshold: ContractThresholdConfig = Field(
        default_factory=ContractThresholdConfig,
        description="合同审核风险阈值配置，定义各类风险的 warning/critical 阈值。",
    )

    database: DatabaseConfig = Field(
        default_factory=DatabaseConfig,
        description="PostgreSQL 数据库连接配置。",
    )

    jwt: JWTConfig = Field(
        default_factory=JWTConfig,
        description="JWT 认证配置。",
    )

    file_upload: FileUploadConfig = Field(
        default_factory=FileUploadConfig,
        description="文件上传限制配置。",
    )

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        """校验运行环境标识是否合法"""
        allowed = {"dev", "fat", "uat", "prod"}
        if v not in allowed:
            raise ValueError(
                f"运行环境 '{v}' 不合法，可选值：{allowed}。"
            )
        return v

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """校验日志级别是否合法"""
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper_v = v.upper()
        if upper_v not in allowed:
            raise ValueError(
                f"日志级别 '{v}' 不合法，可选值：{allowed}。"
            )
        return upper_v


# ============================================================================
# 单例模式访问函数
# ============================================================================


@lru_cache(maxsize=1)
def get_app_settings() -> AppSettings:
    """
    获取全局配置单例

    使用 lru_cache(maxsize=1) 确保整个应用生命周期内只创建一个 AppSettings 实例。

    Returns:
        AppSettings: 全局配置唯一实例

    Example:
        settings = get_app_settings()
        print(settings.llm.deepseek.model_name)  # "deepseek-chat"
        print(settings.contract_threshold.risk_clause_detection_threshold)  # 0.6
    """
    return AppSettings()
