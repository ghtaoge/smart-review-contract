"""
合同智能审核系统 — 文件上传存储模块
============================================================

本模块实现合同审核系统中合同文件的上传验证与本地存储功能。

文件上传验证流程：
    1. 检查文件扩展名是否在允许列表（白名单策略）
    2. 检查文件大小是否超过限制
    3. 根据文件扩展名推断文件类型分类
    4. 生成唯一存储文件名（时间戳前缀 + 原始扩展名）
    5. 确保上传目录存在
    6. 将文件内容异步写入本地磁盘

安全考虑：
    1. 白名单策略 — 只接受已知安全的文件类型
    2. 文件大小限制 — 默认 10MB
    3. 文件名唯一化 — 防止路径遍历攻击
    4. 存储目录隔离 — 上传文件与应用代码分离

版权声明：开源项目，MIT License
"""

import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional

import aiofiles

from app.config.settings import get_app_settings

# ============================================================================
# 日志记录器
# ============================================================================
logger = logging.getLogger("smart-review-contract.file_storage")


# ============================================================================
# 文件类型常量
# ============================================================================

# 允许上传的文件扩展名集合（白名单策略）
# 合同文件常见格式：pdf/doc/docx（电子合同）, jpg/jpeg/png（扫描件）
ALLOWED_EXTENSIONS: set = {
    "pdf",   # 电子合同（最常见）
    "doc",   # Word 合同草稿
    "docx",  # Word 合同草稿（2007+格式）
    "jpg",   # 合同扫描件
    "jpeg",  # 合同扫描件
    "png",   # 合同扫描件（无损压缩）
    "xlsx",  # 合同附件数据
    "xls",   # 合同附件数据（旧格式）
}

# 单文件最大大小限制（字节） — 默认 10MB
MAX_FILE_SIZE: int = 10 * 1024 * 1024


# ============================================================================
# 辅助函数
# ============================================================================


def _guess_file_type(filename: str) -> str:
    """
    根据文件名推断文件类型分类

    将文件扩展名映射为三大类型分类：
    - image:      图片类型（合同扫描件、照片）
    - document:   文档类型（PDF合同、Word草稿）
    - spreadsheet: 表格类型（合同附件数据）

    Args:
        filename: 文件名（含扩展名）

    Returns:
        str: 文件类型分类（"image" / "document" / "spreadsheet" / "unknown")
    """
    ext = Path(filename).suffix.lower().lstrip(".")

    if ext in {"jpg", "jpeg", "png"}:
        return "image"
    if ext in {"pdf", "doc", "docx"}:
        return "document"
    if ext in {"xlsx", "xls", "csv"}:
        return "spreadsheet"

    logger.warning("无法识别的文件扩展名: ext=%s, filename=%s", ext, filename)
    return "unknown"


# ============================================================================
# 文件上传存储主函数
# ============================================================================


async def save_upload_file(
    file_content: bytes,
    upload_dir: Optional[str] = None,
    filename: Optional[str] = None,
) -> Dict[str, Any]:
    """
    保存上传文件到本地磁盘

    处理流程：
    1. 验证文件扩展名（白名单策略）
    2. 验证文件大小
    3. 推断文件类型分类
    4. 生成唯一存储文件名
    5. 确保上传目录存在
    6. 异步写入文件内容

    Args:
        file_content: 文件二进制内容
        upload_dir:   文件存储目录路径（可选）
        filename:     原始文件名（可选）

    Returns:
        Dict[str, Any]: 文件存储信息字典

    Raises:
        ValueError: 文件扩展名不在白名单中
        ValueError: 文件大小超过限制
    """
    settings = get_app_settings()
    file_config = settings.file_upload

    original_name = filename or "unnamed"

    # 验证文件扩展名
    ext = Path(original_name).suffix.lower().lstrip(".")
    allowed_exts = set(file_config.allowed_extensions) | ALLOWED_EXTENSIONS

    if not ext or ext not in allowed_exts:
        logger.warning(
            "文件扩展名不在允许列表中: ext=%s, filename=%s",
            ext, original_name,
        )
        raise ValueError(
            f"文件扩展名 '{ext}' 不在允许列表中。"
            f"允许的扩展名：{sorted(allowed_exts)}。"
        )

    # 验证文件大小
    max_size = file_config.max_size_mb * 1024 * 1024
    file_size = len(file_content)

    if file_size > max_size:
        raise ValueError(
            f"文件大小 {file_size / (1024 * 1024):.1f} MB "
            f"超过限制 {file_config.max_size_mb} MB。"
        )

    # 推断文件类型分类
    file_type = _guess_file_type(original_name)

    # 确保上传目录存在
    target_dir = upload_dir or file_config.upload_dir
    os.makedirs(target_dir, exist_ok=True)

    # 生成唯一存储文件名（时间戳前缀防止路径遍历攻击）
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    safe_original_name = Path(original_name).name
    unique_filename = f"{timestamp}_{safe_original_name}"

    file_path = os.path.join(target_dir, unique_filename)

    # 异步写入文件内容
    async with aiofiles.open(file_path, "wb") as f:
        await f.write(file_content)

    logger.info(
        "文件上传保存成功: file_path=%s, file_type=%s, "
        "file_size=%d bytes, original_name=%s",
        file_path, file_type, file_size, original_name,
    )

    return {
        "file_path": file_path,
        "file_type": file_type,
        "file_size": file_size,
        "original_name": original_name,
    }
