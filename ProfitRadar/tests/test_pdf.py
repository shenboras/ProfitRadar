import unittest
from .paid import active_license
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

from profitradar.document import sections
from profitradar.reports import FIELDS, calculate, examples


@unittest.skipUnless(find_spec("reportlab") and find_spec("pdfplumber"), "reportlab, pdfplumber")
class PdfTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(active_license())

    def test_languages(self) -> None:
        import pdfplumber
        from profitradar.pdf import write_pdf

        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.pdf"
            for mode in FIELDS:
                for lang in ("tr", "en", "bg"):
                    data = sections(calculate(mode, examples(mode)), mode, lang)
                    write_pdf(path, data)
                    with pdfplumber.open(path) as pdf:
                        self.assertEqual(len(pdf.pages), len(data), (mode, lang))
                        for page, section in zip(pdf.pages, data):
                            text = page.extract_text()
                            self.assertIn(section.title, text)
                            self.assertIn(section.currency, text)
                            if mode == "standard":
                                self.assertIn(section.summary[3][1].text, text)

    def test_page_breaks(self) -> None:
        import pdfplumber
        from profitradar.pdf import write_pdf

        data = sections(calculate("standard", examples("standard")), "standard", "en")
        data[0].rows *= 20
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.pdf"
            write_pdf(path, data)
            with pdfplumber.open(path) as pdf:
                self.assertGreater(len(pdf.pages), 1)
                texts = [page.extract_text() for page in pdf.pages]
                self.assertTrue(all("Order" in text and "EUR" in text for text in texts))
                self.assertEqual("".join(texts).count("A-1006"), 20)
