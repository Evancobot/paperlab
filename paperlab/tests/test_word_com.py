"""Word COM 桥测试。

- 不依赖 Word 的逻辑/降级路径用 mock 验证，任何机器都能跑；
- 真实 docx→PDF 转换单独标记，仅在本机装了 Word 时执行（本机 Word 16.0）。
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from paperlab.bridge import word_com
from paperlab.bridge.word_com import WordBridge, WordNotAvailableError
from paperlab.report.assembler import ReportDraft
from paperlab.stats.golden import build_verify_dataset
from paperlab.stats.procedures import ttest  # noqa: F401 导入即注册
from paperlab.stats.registry import get_procedure, run_procedure


class TestWordBridgeLogic(unittest.TestCase):
    def setUp(self):
        # 每个用例独立桥实例，避免单例污染
        self.bridge = WordBridge()

    def test_missing_docx_raises_filenotfound(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                self.bridge.docx_to_pdf(Path(tmp) / "nope.docx")

    def test_export_pdf_without_pywin32_degrades(self):
        """pywin32 不可用时 is_available=False，export_pdf 抛降级异常且 docx 已落盘。"""
        ds = build_verify_dataset()
        spec = get_procedure("ttest_independent")
        table = run_procedure(spec.key, ds, {
            "test_variable": "score", "group_variable": "gender",
            "group_1": 1, "group_2": 2})
        draft = ReportDraft()
        draft.add_analysis(spec.key, spec.name, table, {
            "test_variable": "score", "group_variable": "gender",
            "group_1": 1, "group_2": 2})
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(WordBridge, "is_available", return_value=False):
                with self.assertRaises(WordNotAvailableError):
                    draft.export_pdf(Path(tmp) / "r.pdf")
            # docx 仍然生成，降级不丢内容
            self.assertTrue((Path(tmp) / "r.docx").exists())

    def test_connect_failure_wraps_not_available(self):
        """COM Dispatch 失败要统一转成 WordNotAvailableError。"""
        with mock.patch("win32com.client.Dispatch", side_effect=Exception("COM 拒绝")):
            bridge = WordBridge()
            with self.assertRaises(WordNotAvailableError):
                bridge.connect()

    def test_docx_to_pdf_calls_export_with_pdf_format(self):
        """mock 整个 Word COM，验证 Open/ExportAsFixedFormat/Close 调用与常量。"""
        with tempfile.TemporaryDirectory() as tmp:
            docx = Path(tmp) / "a.docx"
            docx.write_bytes(b"fake")  # 让存在性检查通过
            pdf = Path(tmp) / "a.pdf"

            fake_doc = mock.MagicMock()
            fake_app = mock.MagicMock()
            fake_app.Documents.Open.return_value = fake_doc

            bridge = WordBridge()
            with mock.patch.object(bridge, "connect", return_value=fake_app):
                # 模拟 Word 成功产出 PDF
                fake_export = fake_doc.ExportAsFixedFormat
                def _produce(*args, **kwargs):
                    Path(kwargs["OutputFileName"]).write_bytes(b"%PDF-1.4 fake")
                fake_export.side_effect = _produce
                out = bridge.docx_to_pdf(docx, pdf)

            self.assertEqual(out, pdf.resolve())
            # 导出格式常量必须是 PDF(17)
            _, kwargs = fake_export.call_args
            self.assertEqual(kwargs["ExportFormat"], word_com._WD_EXPORT_FORMAT_PDF)
            self.assertEqual(kwargs["ExportFormat"], 17)
            self.assertFalse(kwargs["OpenAfterExport"])
            # 文档以只读打开、用完即关且不保存
            fake_app.Documents.Open.assert_called_once()
            self.assertTrue(fake_app.Documents.Open.call_args.args[0].endswith("a.docx"))
            fake_doc.Close.assert_called_once_with(word_com._WD_DO_NOT_SAVE_CHANGES)

    def test_shutdown_quit_swallows_errors(self):
        fake_app = mock.MagicMock()
        fake_app.Quit.side_effect = RuntimeError("已退出")
        bridge = WordBridge()
        bridge._app = fake_app
        bridge.shutdown()  # 不抛异常
        fake_app.Quit.assert_called_once()
        self.assertIsNone(bridge._app)


@unittest.skipUnless(WordBridge.is_available(), "本机未安装 Word/pywin32")
class TestWordBridgeRealConversion(unittest.TestCase):
    def test_real_docx_to_pdf(self):
        """本机真转：含三线表的 docx 必须产出非空、以 %PDF 开头的文件。"""
        ds = build_verify_dataset()
        spec = get_procedure("ttest_independent")
        args = {"test_variable": "score", "group_variable": "gender",
                "group_1": 1, "group_2": 2}
        table = run_procedure(spec.key, ds, args)
        draft = ReportDraft(title="PDF 真转验证")
        draft.add_heading("结果")
        draft.add_analysis(spec.key, spec.name, table, args)

        with tempfile.TemporaryDirectory() as tmp:
            docx_path, pdf_path = draft.export_pdf(Path(tmp) / "real.pdf")
            self.assertTrue(docx_path.exists())
            self.assertTrue(pdf_path.exists())
            self.assertGreater(pdf_path.stat().st_size, 8000)
            with open(pdf_path, "rb") as f:
                self.assertTrue(f.read(5).startswith(b"%PDF"))
        WordBridge.instance().shutdown()


if __name__ == "__main__":
    unittest.main()
