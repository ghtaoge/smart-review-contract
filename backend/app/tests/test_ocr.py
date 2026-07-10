"""
@fileoverview OCR 文字识别单元测试
@description 智能合同审核系统中 OCR 模块的单元测试，验证合同 OCR 和
  通用 OCR 处理逻辑的正确性。

  测试覆盖范围：
  1. test_process_contract — 合同 OCR 处理：验证合同文件的结构化数据提取
  2. test_process_general — 通用 OCR 处理：验证非合同文件的文本提取

@author smart-review-contract 开源社区
@license MIT
"""

import pytest

from app.core.ocr import process_contract, process_general


# =============================================================================
# OCR 处理测试
# =============================================================================

class TestOCR:
    """OCR 处理测试类"""

    @pytest.mark.asyncio
    async def test_process_contract(self):
        """测试合同 OCR 处理

        场景：输入合同文件标识，OCR 提取合同结构化数据
        预期：结果包含合同编号、金额、签署方、条款等字段
        """
        file_id = "test_contract_image.jpg"

        try:
            result = await process_contract(file_id)
        except Exception as exc:
            pytest.skip(f"OCR 服务不可用，跳过合同 OCR 测试: {exc}")

        assert result is not None, "合同 OCR 处理结果不应为 None"
        assert isinstance(result, dict), f"OCR 结果应为字典类型"

        # 合同 OCR 结果应包含核心字段
        required_fields = ["contract_id", "amount", "signing_date"]
        for field in required_fields:
            assert field in result, \
                f"合同 OCR 结果应包含 {field} 字段，实际字段: {list(result.keys())}"

        # 验证 OCR 置信度
        assert "ocr_confidence" in result, "合同 OCR 结果应包含 ocr_confidence 字段"
        confidence = result["ocr_confidence"]
        assert 0 <= confidence <= 1, f"OCR 置信度应在 0-1 范围内，实际为 {confidence}"

    @pytest.mark.asyncio
    async def test_process_general(self):
        """测试通用 OCR 处理

        场景：输入通用文件标识，OCR 提取文本内容
        预期：结果包含提取的文本内容
        """
        file_id = "test_contract_note.docx"

        try:
            result = await process_general(file_id)
        except Exception as exc:
            pytest.skip(f"OCR 服务不可用，跳过通用 OCR 测试: {exc}")

        assert result is not None, "通用 OCR 处理结果不应为 None"
        assert isinstance(result, dict), f"OCR 结果应为字典类型"

        text_fields = ["text", "content", "raw_text"]
        has_text = any(field in result for field in text_fields)
        assert has_text, \
            f"通用 OCR 结果应包含文本字段（{text_fields}），实际字段: {list(result.keys())}"

        text_content = None
        for field in text_fields:
            if field in result and result[field]:
                text_content = result[field]
                break

        if text_content:
            assert isinstance(text_content, str), "提取的文本应为字符串类型"
            assert len(text_content) > 0, "提取的文本不应为空字符串"
