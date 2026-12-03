import importlib
import importlib.metadata
import runpy
import shutil
from pathlib import Path

import pytest


def _copy_generator(tmp_path):
    project_root = Path(__file__).resolve().parents[1]
    data_dir = project_root / "data"
    for filename in ("create_manual_pdf.py", "manual_politicas_demo.md"):
        shutil.copyfile(data_dir / filename, tmp_path / filename)
    return tmp_path / "manual_politicas_demo.md"


def _expected_pdf_text(source):
    lines = []
    section_number = 0
    for line in source.splitlines():
        if line.startswith("## "):
            section_number += 1
            line = f"{section_number}. {line[3:].strip()}"
        elif line.startswith("# "):
            line = line[2:].strip()
        else:
            line = line.replace("**", "")
        if line:
            lines.append(line)
    return " ".join(" ".join(lines).split())


def test_generated_manual_preserves_text_and_fits_six_rendered_pages(tmp_path):
    source_path = _copy_generator(tmp_path)
    runpy.run_path(str(tmp_path / "create_manual_pdf.py"))

    pymupdf = importlib.import_module("pymupdf")
    installed_module = Path(
        importlib.metadata.distribution("PyMuPDF").locate_file("pymupdf/__init__.py")
    ).resolve()
    assert Path(pymupdf.__file__).resolve() == installed_module

    pdf_path = tmp_path / "manual_politicas_demo.pdf"
    expected_headings = [
        "1. Stock de seguridad",
        "2. Tiempos de entrega y reabastecimiento",
        "3. Manejo de perecederos",
        "4. Mermas",
        "5. Devoluciones y garantías",
        "6. Seguimiento",
    ]
    with pymupdf.open(pdf_path) as document:
        assert len(document) == 6
        extracted_pages = []
        for number, (page, heading) in enumerate(zip(document, expected_headings), 1):
            extracted_text = page.get_text()
            assert heading in extracted_text
            assert "#" not in extracted_text
            extracted_pages.append(extracted_text)

            image_path = tmp_path / f"manual-page-{number}.png"
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
            pixmap.save(image_path)
            assert image_path.is_file() and image_path.stat().st_size > 0

            page_bounds = page.rect
            text_page = page.get_text("dict")
            for block in text_page["blocks"]:
                for line in block.get("lines", []):
                    for span in line["spans"]:
                        assert page_bounds.contains(pymupdf.Rect(span["bbox"]))

        extracted_text = " ".join(" ".join(extracted_pages).split())
        source_text = source_path.read_text(encoding="utf-8")
        assert extracted_text == _expected_pdf_text(source_text)
        assert all(character in extracted_text for character in "áéíóúñ")


def test_generated_manual_fails_explicitly_when_a_section_overflows(tmp_path):
    source_path = _copy_generator(tmp_path)
    source = source_path.read_text(encoding="utf-8")
    source_path.write_text(
        f"{source}\n## Sección demasiado extensa\n" + ("contenido " * 12000),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="excede el área imprimible de una página"):
        runpy.run_path(str(tmp_path / "create_manual_pdf.py"))


def test_generated_manual_rejects_characters_outside_latin1(tmp_path):
    source_path = _copy_generator(tmp_path)
    source = source_path.read_text(encoding="utf-8")
    source_path.write_text(
        f"{source}\nCarácter no representable: 😀\n",
        encoding="utf-8",
    )

    with pytest.raises(UnicodeEncodeError):
        runpy.run_path(str(tmp_path / "create_manual_pdf.py"))
