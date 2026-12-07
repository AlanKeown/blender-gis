"""QGIS Python: apply_project_closeout(WORKING_ROOT).

Record the accepted review and supplied-metadata attribution on the completed prints.
Preserve reviewed artwork, scales and the pre-closeout edition; update credits only.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil

from pypdf import PdfReader
from qgis.PyQt.QtGui import QFont, QImage
from qgis.PyQt.QtCore import Qt
from qgis.core import (QgsProject, QgsLayoutItemLabel, QgsLayoutPoint, QgsLayoutSize,
    QgsLayoutExporter, QgsReadWriteContext)
from osgeo import gdal


def sha(path):
    digest=hashlib.sha256()
    with open(path,"rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):digest.update(block)
    return digest.hexdigest()


def apply_project_closeout(working_root, update_extraction_dates=False):
    root=Path(working_root)
    helper=root/"01.1-batlow/results/cartographic-10km-2m-v1/finish_cartographic.py"
    spec=importlib.util.spec_from_file_location("cartographic_finish_closeout",helper)
    finish_module=importlib.util.module_from_spec(spec);spec.loader.exec_module(finish_module)
    jobs=[("01.1-batlow/results/cartographic-10km-2m-v1","Tumut 2017 / Yarrangobilly 2018 DEMs, with 2013 infill"),
          ("01.1-batlow/results/cartographic-5km-1m-v1","Tumut / Yarrangobilly 2013 1 m DEMs"),
          ("01.2-lobs-hole/results/cartographic-12km-2m-v1","Yarrangobilly 2018 2 m DEM"),
          ("01.3-blowering-reservoir/results/cartographic-10km-2m-v1","Tumut 2017 2 m DEM, with synthetic water-gap fill")]
    records=[]
    for relative,title in jobs:
        directory=root/relative
        archive=directory/("before-source-extraction-dates" if update_extraction_dates else "before-licence-closeout")
        if archive.exists():raise FileExistsError(archive)
        metadata=json.loads((directory/"map.json").read_text(encoding="utf-8"))
        report=json.loads((directory/"finish.json").read_text(encoding="utf-8"))
        assert sha(directory/"map.pdf")==report["pdf_sha256"]
        assert sha(directory/"map.png")==report["map_png_sha256"]
        assert sha(directory/"map.tif")==report["map_tif_sha256"]
        artwork={name:sha(directory/name) for name in ["map.png","map.tif","cartographic.blend"]}
        project=QgsProject();assert project.read(str(directory/"map.qgz"))
        layout=project.layoutManager().layoutByName("Full cartographic print");assert layout
        labels=[item for item in layout.items() if isinstance(item,QgsLayoutItemLabel)
                and item.text().startswith("Modified:" if update_extraction_dates else "Source licence confirmation pending.")]
        assert len(labels)==1
        archive.mkdir()
        for name in ["map.pdf","map-exporter-original.pdf","map.qgz","layout.qpt","finish.json",
                     "validation.json","print-proof.png","print-preview.webp","ATTRIBUTION.txt","map.json"]:
            if (directory/name).exists():shutil.copy2(directory/name,archive/name)
        settings=metadata["config"]["cartographic"]
        x,y=report["map_xy_mm"];bottom=y+settings["map_width_mm"]+10;width=settings["map_width_mm"]
        credit=f"Based on NSW Spatial Services {title}. © Department Finance, Services and Innovation. CC BY 3.0 AU."
        licence_url="https://creativecommons.org/licenses/by/3.0/au/"
        if update_extraction_dates:
            notice=labels[0]
        else:
            label=labels[0];label.setText(credit+" "+licence_url)
            label.setFont(QFont("Arial",8));label.attemptMove(QgsLayoutPoint(x,bottom+77));label.attemptResize(QgsLayoutSize(width,8))
            notice=QgsLayoutItemLabel(layout);layout.addLayoutItem(notice)
        extraction_date=settings["source_extraction_date"]
        changes=f"Modified: reprojection, infill where applicable, generalisation, 1.5× exaggeration and shading. Derived 7 Dec 2026; source extracted {extraction_date} (TIFF Modified, Australia/Sydney)."
        notice.setText(changes);notice.setFont(QFont("Arial",8))
        notice.attemptMove(QgsLayoutPoint(x,bottom+86));notice.attemptResize(QgsLayoutSize(width,8))
        exporter=QgsLayoutExporter(layout);options=QgsLayoutExporter.PdfExportSettings()
        options.dpi=settings["dpi"];options.appendGeoreference=False
        raw=directory/"map-attribution-export.pdf";normalised=directory/"map-attribution-normalised.pdf"
        assert not raw.exists() and not normalised.exists()
        assert exporter.exportToPdf(str(raw),options)==QgsLayoutExporter.Success
        correction=finish_module.normalise_pdf(raw,normalised,settings,[x,y])
        page=PdfReader(str(normalised)).pages[0]
        actual=[float(page.mediabox.width)*25.4/72,float(page.mediabox.height)*25.4/72]
        assert all(abs(a-b)<0.0001 for a,b in zip(actual,settings["page_mm"]))
        normalised.replace(directory/"map.pdf");raw.replace(directory/"map-exporter-original.pdf")
        assert project.write()
        context=QgsReadWriteContext();context.setPathResolver(project.pathResolver())
        assert layout.saveAsTemplate(str(directory/"layout.qpt"),context)
        proof=gdal.OpenEx(str(directory/"map.pdf"),open_options=["DPI=72"])
        out=gdal.Translate(str(directory/"print-proof.png"),proof,format="PNG");out=None;proof=None
        image=QImage(str(directory/"print-proof.png"))
        assert image.scaled(1000,1000,Qt.KeepAspectRatio,Qt.SmoothTransformation).save(str(directory/"print-preview.webp"),"WEBP",90)
        assert all(sha(directory/name)==checksum for name,checksum in artwork.items())
        attribution={"source":title,"custodian":"NSW Spatial Services",
            "copyright":"© Department Finance, Services and Innovation","licence":"CC BY 3.0 AU",
            "licence_url":licence_url,"source_database_extraction_date":extraction_date,
            "source_extraction_date_basis":"Source TIFF Modified property, confirmed by user; Australia/Sydney",
            "source_extraction_timestamp_manifest":"source-extraction-dates.json",
            "derived_on":"2026-12-07","modifications":changes,
            "review":{"status":"passed","accepted_by":"user","date":"2026-12-07"}}
        report.update(pdf_sha256=sha(directory/"map.pdf"),pdf_scale_correction=correction,
                      attribution=attribution,review=attribution["review"])
        (directory/"finish.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        text=credit+"\n"+licence_url+"\n"+changes+"\n\nRetain this attribution with standalone raster images, scenes and derivative outputs.\nExtraction dates use source TIFF Modified properties as confirmed by the user, in Australia/Sydney time. Exact per-file timestamps are recorded in source-extraction-dates.json.\n"
        (directory/"ATTRIBUTION.txt").write_text(text,encoding="utf-8")
        validation=json.loads((directory/"validation.json").read_text(encoding="utf-8"))
        validation.update(review=attribution["review"],attribution_recorded=True,
                          reviewed_artwork_unchanged=True,attributed_pdf_sha256=report["pdf_sha256"],
                          source_extraction_date=extraction_date,source_extraction_date_basis=attribution["source_extraction_date_basis"])
        (directory/"validation.json").write_text(json.dumps(validation,indent=2)+"\n",encoding="utf-8")
        record={"output_directory":relative,"review_passed":True,"artwork_unchanged":True,
                "print_scale_unchanged":True,"licence":attribution["licence"],"pdf_sha256":report["pdf_sha256"],
                "source_extraction_date":extraction_date}
        records.append(record);print(json.dumps(record))
    report={"project":"01 Shaded-relief map","status":"complete","review_date":"2026-12-07",
        "outputs":records,"publication_note":"Source extraction dates are recorded from source TIFF Modified properties as confirmed by the user, in Australia/Sydney time; exact per-file timestamps are retained."}
    (root/"01.1-batlow/results/project-01-closeout.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    return report
