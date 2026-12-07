"""QGIS Python: combine_cartographic(WORKING_ROOT).

Combine the four validated full maps without changing their print scales/page sizes.
Also produce a compact screen overview; all output remains in the working directory.
"""
import hashlib
import json
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from qgis.PyQt.QtCore import Qt, QRectF
from qgis.PyQt.QtGui import QImage, QPainter, QFont, QColor, QPen


def combine_cartographic(working_root):
    root=Path(working_root)
    destination=root/"01.1-batlow"/"results"
    book=destination/"cartographic-full-maps.pdf"
    if book.exists():raise FileExistsError(book)
    jobs=[("Batlow 2 m · 10 km","01.1-batlow/results/cartographic-10km-2m-v1"),
          ("Batlow 1 m · 5 km","01.1-batlow/results/cartographic-5km-1m-v1"),
          ("Lobs Hole 2 m · 12 km","01.2-lobs-hole/results/cartographic-12km-2m-v1"),
          ("Blowering Reservoir 2 m · 10 km","01.3-blowering-reservoir/results/cartographic-10km-2m-v1")]
    writer=PdfWriter();pages=[]
    overview=QImage(1800,1920,QImage.Format_RGB32);overview.fill(QColor("white"))
    painter=QPainter(overview);painter.setRenderHint(QPainter.SmoothPixmapTransform)
    for index,(title,relative) in enumerate(jobs):
        directory=root/relative
        metadata=json.loads((directory/"finish.json").read_text(encoding="utf-8"))
        validation=json.loads((directory/"validation.json").read_text(encoding="utf-8"))
        assert validation["packed_scene_reopened"] and validation["source_unchanged"]
        source=directory/"map.pdf"
        assert hashlib.sha256(source.read_bytes()).hexdigest()==metadata["pdf_sha256"]
        page=PdfReader(str(source)).pages[0]
        writer.add_page(page);writer.add_outline_item(title,index)
        pages.append({"title":title,"source":relative+"/map.pdf","paper":metadata["paper"],
            "page_mm":metadata["page_mm"],"scale_denominator":metadata["scale_denominator"],
            "sha256":metadata["pdf_sha256"]})
        x=20+(index%2)*900;y=20+(index//2)*960
        font=QFont("Arial");font.setPixelSize(28);font.setBold(True);painter.setFont(font)
        painter.setPen(QColor("#292929"));painter.drawText(x+8,y+29,title)
        font.setPixelSize(20);font.setBold(False);painter.setFont(font)
        painter.drawText(x+8,y+54,f"{metadata['paper']} · 1:{metadata['scale_denominator']:,} · {metadata['map_width_mm']} mm map frame")
        image=QImage(str(directory/"map-preview.webp"));assert not image.isNull()
        painter.drawImage(QRectF(x,y+68,860,860),image)
        painter.setPen(QPen(QColor("#999999"),1));painter.drawRect(QRectF(x,y+68,860,860))
    painter.end()
    assert overview.save(str(destination/"cartographic-full-maps-overview.webp"),"WEBP",88)
    assert overview.scaled(1000,1000,Qt.KeepAspectRatio,Qt.SmoothTransformation).save(
        str(destination/"cartographic-full-maps-overview-screen.webp"),"WEBP",90)
    writer.add_metadata({"/Title":"Full-map cartographic relief — Batlow, Lobs Hole and Blowering",
        "/Subject":"Three A2 pages and one A1 page. Print at actual size; choose paper by PDF page size."})
    with book.open("xb") as stream:writer.write(stream)
    check=PdfReader(str(book));assert len(check.pages)==4
    for page,expected in zip(check.pages,pages):
        actual=[float(page.mediabox.width)*25.4/72,float(page.mediabox.height)*25.4/72]
        assert all(abs(a-b)<0.0001 for a,b in zip(actual,expected["page_mm"]))
    report={"pages":pages,"book_sha256":hashlib.sha256(book.read_bytes()).hexdigest(),
        "print_instruction":"100% / actual size; choose paper by page size; disable fit-to-page"}
    book.with_suffix(".json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    return report
