"""Combine the four standalone style sheets, preserving their physical page sizes.

QGIS Python: combine_style_studies(shaded_relief_working_root).
"""
import hashlib
import json
from pathlib import Path

from pypdf import PdfReader, PdfWriter


def combine_style_studies(working_root):
    root = Path(working_root)
    output = root / "01.1-batlow" / "results" / "shaded-relief-style-studies.pdf"
    if output.exists():
        raise FileExistsError(output)
    sources = [("Batlow 2 m — 1:25,000", "01.1-batlow", "batlow-style-study"),
               ("Batlow 1 m — 1:12,500", "01.1-batlow", "batlow-1m-style-study"),
               ("Lobs Hole 2 m — 1:25,000", "01.2-lobs-hole", "lobs-hole-style-study"),
               ("Blowering 2 m — 1:25,000", "01.3-blowering-reservoir", "blowering-style-study")]
    writer = PdfWriter()
    manifest = []
    for index, (title, slug, study) in enumerate(sources):
        source = root / slug / "results" / study / "comparison.pdf"
        reader = PdfReader(str(source))
        assert len(reader.pages) == 1
        writer.add_page(reader.pages[0])
        writer.add_outline_item(title, index)
        manifest.append({"title": title, "source": str(source.relative_to(root)),
                         "sha256": hashlib.sha256(source.read_bytes()).hexdigest()})
    writer.add_metadata({"/Title": "Shaded relief — four model style studies",
                         "/Subject": "A3 landscape. Print at 100% / actual size. Scale stated on each page."})
    with output.open("xb") as stream:
        writer.write(stream)
    check = PdfReader(str(output))
    assert len(check.pages) == 4
    for page in check.pages:
        assert abs(float(page.mediabox.width) * 25.4 / 72 - 420) < 0.0001
        assert abs(float(page.mediabox.height) * 25.4 / 72 - 297) < 0.0001
    report = {"pages": manifest, "combined_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
              "page_mm": [420, 297], "print_instruction": "100% / actual size; disable fit-to-page"}
    output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report
