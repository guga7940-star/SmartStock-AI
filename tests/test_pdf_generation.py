import importlib
import runpy
import shutil
from pathlib import Path

import pytest


def test_generated_manual_preserves_text_and_fits_rendered_page(tmp_path):
    project_root = Path(__file__).resolve().parents[1]
    data_dir = project_root / "data"
    for filename in ("create_manual_pdf.py", "manual_politicas_demo.md"):
        shutil.copyfile(data_dir / filename, tmp_path / filename)

    runpy.run_path(str(tmp_path / "create_manual_pdf.py"))

    pymupdf = importlib.import_module("pymupdf")
    assert Path(pymupdf.__file__).is_file()
    pdf_path = tmp_path / "manual_politicas_demo.pdf"
    with pymupdf.open(pdf_path) as document:
        assert len(document) == 1
        page = document[0]
        extracted_text = page.get_text()
        source_text = (tmp_path / "manual_politicas_demo.md").read_text(
            encoding="utf-8"
        )
        normalize = lambda text: " ".join(text.split())
        assert normalize(extracted_text) == normalize(source_text)
        assert all(character in extracted_text for character in "áéíóúñ")

        image_path = tmp_path / "manual-page.png"
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
        pixmap.save(image_path)
        assert image_path.is_file() and image_path.stat().st_size > 0

        page_bounds = page.rect
        text_page = page.get_text("dict")
        for block in text_page["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    assert page_bounds.contains(pymupdf.Rect(span["bbox"]))


def test_generated_manual_rejects_characters_outside_latin1(tmp_path):
    project_root = Path(__file__).resolve().parents[1]
    data_dir = project_root / "data"
    for filename in ("create_manual_pdf.py", "manual_politicas_demo.md"):
        shutil.copyfile(data_dir / filename, tmp_path / filename)

    source_path = tmp_path / "manual_politicas_demo.md"
    source = source_path.read_text(encoding="utf-8")
    source_path.write_text(f"{source}\nCarácter no representable: 😀\n", encoding="utf-8")

    with pytest.raises(UnicodeEncodeError):
        runpy.run_path(str(tmp_path / "create_manual_pdf.py"))
