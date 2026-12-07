"""QGIS Python: export_print_layout(WORKDIR).

Georeference the rendered map and save an A2 layout with a 400 mm square map frame.
The PDF's physical map frame establishes the exact scale. Print at 100 percent.
"""
import hashlib
import json
from pathlib import Path
import shutil

from osgeo import gdal
from qgis.PyQt.QtGui import QColor, QFont
from qgis.core import (
    Qgis, QgsCoordinateReferenceSystem, QgsLayoutExporter, QgsLayoutItemLabel,
    QgsLayoutItemMap, QgsLayoutItemScaleBar, QgsLayoutMeasurement, QgsLayoutPoint, QgsLayoutSize,
    QgsMultiBandColorRenderer, QgsPrintLayout, QgsProject, QgsRasterLayer,
    QgsRectangle,
)


def normalise_pdf_scale(raw_pdf, final_pdf, page_mm, dpi):
    """Remove Qt/QGIS subpixel page scaling so the physical map is exactly 400 mm.

    Uses OSGeo4W's pypdf. The original exporter PDF is retained for audit.
    This is an ordinary print PDF; georeferencing is supplied separately as GeoTIFF.
    """
    from pypdf import PdfReader, PdfWriter, Transformation
    from pypdf.generic import RectangleObject
    if final_pdf.exists():
        raise FileExistsError(final_pdf)
    reader = PdfReader(str(raw_pdf))
    assert len(reader.pages) == 1
    page = reader.pages[0]
    # Identify the 400 mm map's item transform, at x=10 mm, y=70 mm.
    scales = []
    for operands, operator in page.get_contents().operations:
        if operator != b"cm" or len(operands) != 6:
            continue
        a, b, c, d, e, f = map(float, operands)
        if a > 1 and abs(a - d) < 1e-6 and b == c == 0:
            if abs(e / a - 10) < 1e-4 and abs(f / a - 70) < 1e-4:
                scales.append(a)
    assert scales and max(scales) - min(scales) < 1e-6
    original_mm_to_pixels = scales[0]
    correction = (dpi / 25.4) / original_mm_to_pixels
    assert abs(correction - 1) < 0.001
    width_points, height_points = [mm * 72 / 25.4 for mm in page_mm]
    original_height_points = float(page.mediabox.height)
    page.add_transformation(Transformation((correction, 0, 0, correction, 0,
        height_points - correction * original_height_points)))
    page.mediabox = RectangleObject([0, 0, width_points, height_points])
    page.cropbox = RectangleObject([0, 0, width_points, height_points])
    writer = PdfWriter()
    writer.add_page(page)
    writer.add_metadata({"/Title": "Batlow shaded relief — A2 / 1:25,000",
                         "/Subject": "400 mm map frame. Print at 100% / actual size."})
    with final_pdf.open("xb") as stream:
        writer.write(stream)
    check = PdfReader(str(final_pdf))
    actual_page = [float(check.pages[0].mediabox.width) * 25.4 / 72,
                   float(check.pages[0].mediabox.height) * 25.4 / 72]
    assert all(abs(a - b) < 0.0001 for a, b in zip(actual_page, page_mm))
    return {"raw_export_map_width_mm": original_mm_to_pixels * 400 * 25.4 / dpi,
            "pdf_scale_correction": correction, "corrected_page_mm": actual_page,
            "corrected_map_width_mm": 400.0}


def export_print_layout(working_directory):
    directory = Path(working_directory)
    project = QgsProject.instance()
    project_path = Path(project.fileName())
    assert project_path.parent == directory
    assert project_path.name == "01.1-batlow.qgz" and not project.isDirty()
    result = directory / "results"
    render = result / "batlow-10km-2m-print.png"
    report = json.loads((result / "batlow-10km-2m-print.json").read_text(encoding="utf-8"))
    settings = report["print_settings"]
    bbox = report["georeferencing"]["render_frame_bbox"]
    assert hashlib.sha256(render.read_bytes()).hexdigest() == report["render_sha256"]
    source = gdal.Open(str(render))
    assert [source.RasterXSize, source.RasterYSize] == settings["resolution"]
    assert source.GetRasterBand(1).DataType == gdal.GDT_UInt16
    pdf = result / "batlow-10km-2m-A2-25000.pdf"
    raw_pdf = result / "batlow-10km-2m-A2-exporter-original.pdf"
    tif = result / "batlow-10km-2m-print-georeferenced.tif"
    audit = result / "batlow-10km-2m-A2-25000.json"
    preview = result / "batlow-10km-2m-A2-proof.png"
    backup = Path(str(project_path) + ".pre-A2-print")
    layout_name = "Batlow — A2 / 1-25000"
    for path in (pdf, raw_pdf, tif, audit, preview, backup):
        if path.exists():
            raise FileExistsError(path)
    assert project.layoutManager().layoutByName(layout_name) is None
    rendered = gdal.Translate(str(tif), source, format="GTiff",
        outputSRS="EPSG:7855", outputBounds=[bbox[0], bbox[3], bbox[2], bbox[1]],
        creationOptions=["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=2"])
    rendered = None
    source = None
    layer = QgsRasterLayer(str(tif), "Batlow — print relief 1:25,000", "gdal")
    assert layer.isValid()
    layer.setRenderer(QgsMultiBandColorRenderer(layer.dataProvider(), 1, 2, 3))
    # PNG samples already contain display-referred colour; display their full UInt16 range.
    from qgis.core import QgsContrastEnhancement
    renderer = layer.renderer()
    for setter in (renderer.setRedContrastEnhancement, renderer.setGreenContrastEnhancement,
                   renderer.setBlueContrastEnhancement):
        enhancement = QgsContrastEnhancement(layer.dataProvider().dataType(1))
        enhancement.setContrastEnhancementAlgorithm(QgsContrastEnhancement.StretchToMinimumMaximum)
        enhancement.setMinimumValue(0)
        enhancement.setMaximumValue(65535)
        setter(enhancement)

    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(layout_name)
    layout.renderContext().setDpi(settings["dpi"])
    layout.pageCollection().page(0).setPageSize(QgsLayoutSize(*settings["page_mm"]))

    def label(text, x, y, width, height, points=10, bold=False, colour="#292929"):
        item = QgsLayoutItemLabel(layout)
        item.setText(text)
        font = QFont("Arial", points)
        font.setBold(bold)
        item.setFont(font)
        item.setFontColor(QColor(colour))
        layout.addLayoutItem(item)
        item.attemptMove(QgsLayoutPoint(x, y))
        item.attemptResize(QgsLayoutSize(width, height))
        return item

    label("BATLOW", 10, 14, 330, 18, 30, True)
    label("Shaded relief  /  New South Wales, Australia", 10, 35, 330, 10, 13)
    label("10 × 10 km  ·  GDA2020 / MGA zone 55", 10, 48, 330, 9, 10)
    label("N\n↑", 387, 18, 20, 25, 19, True)
    map_item = QgsLayoutItemMap(layout)
    layout.addLayoutItem(map_item)
    map_item.setId("Batlow_400mm_map")
    map_item.attemptMove(QgsLayoutPoint(10, 70))
    map_item.attemptResize(QgsLayoutSize(settings["map_width_mm"], settings["map_width_mm"]))
    map_item.setCrs(QgsCoordinateReferenceSystem("EPSG:7855"))
    map_item.setLayers([layer])
    map_item.setKeepLayerSet(True)
    map_item.setExtent(QgsRectangle(*bbox))
    map_item.setMapRotation(0)
    map_item.setFrameEnabled(True)
    map_item.setFrameStrokeWidth(QgsLayoutMeasurement(0.15))
    # QGIS scales are computed in projected metres for this map.
    assert abs(map_item.scale() - settings["scale_denominator"]) < 0.01

    scale = QgsLayoutItemScaleBar(layout)
    scale.setStyle("Single Box")
    scale.setLinkedMap(map_item)
    scale.setUnits(Qgis.DistanceUnit.Kilometers)
    scale.setUnitsPerSegment(0.5)
    scale.setNumberOfSegments(4)
    scale.setNumberOfSegmentsLeft(0)
    scale.setUnitLabel("km")
    scale.setHeight(2.5)
    scale.setFont(QFont("Arial", 9))
    layout.addLayoutItem(scale)
    scale.attemptMove(QgsLayoutPoint(10, 480))
    label("1:25,000  ·  Print at 100% / actual size", 120, 480, 290, 10, 12, True)
    label("Map frame: 400 × 400 mm  ·  4,724 × 4,724 pixels  ·  approximately 300 dpi", 120, 490, 290, 9, 9)
    label("Vertical exaggeration 1.5×  ·  Sun: azimuth 315°, elevation 30°", 10, 510, 400, 9, 11)
    label("Height datum: AHD71  ·  Horizontal CRS: GDA2020 / MGA zone 55 (EPSG:7855)", 10, 523, 400, 9, 10)
    label("Elevation source: NSW Spatial Services 2 m DEMs (2017/2018), with resampled 2013 infill.", 10, 536, 400, 9, 10)
    label("4 m terrain geometry with 2 m residual surface shading. No terrain padding north of the map.", 10, 549, 400, 9, 9)
    label("Source licence confirmation pending. Mixed acquisition dates may leave seams.", 10, 559, 400, 9, 9)
    label("Shaded-relief demonstration 01.1  /  Blender + QGIS", 10, 577, 315, 8, 9)
    label("A2  ·  420 × 594 mm", 338, 577, 72, 8, 9)

    exporter = QgsLayoutExporter(layout)
    pdf_settings = QgsLayoutExporter.PdfExportSettings()
    pdf_settings.dpi = settings["dpi"]
    pdf_settings.exportMetadata = True
    pdf_settings.appendGeoreference = False
    assert exporter.exportToPdf(str(raw_pdf), pdf_settings) == QgsLayoutExporter.Success
    pdf_dimensions = normalise_pdf_scale(raw_pdf, pdf, settings["page_mm"], settings["dpi"])
    proof_settings = QgsLayoutExporter.ImageExportSettings()
    proof_settings.dpi = 72
    assert exporter.exportToImage(str(preview), proof_settings) == QgsLayoutExporter.Success
    # Back up immediately before saving the new layer and layout.
    shutil.copy2(project_path, backup)
    project.addMapLayer(layer, False)
    project.layerTreeRoot().findGroup("Blender exports").addLayer(layer).setItemVisibilityChecked(False)
    project.layoutManager().addLayout(layout)
    assert project.write()
    reopened = QgsProject()
    assert reopened.read(str(project_path))
    assert reopened.layoutManager().layoutByName(layout_name) is not None
    assert all(l.isValid() for l in reopened.mapLayers().values())
    record = {"page_mm": settings["page_mm"], "map_frame_mm": [400, 400],
        "map_item_xy_mm": [10, 70], "scale_denominator": map_item.scale(),
        "render_resolution": settings["resolution"], "pdf_dpi": settings["dpi"],
        "effective_map_dpi": settings["resolution"][0] / (settings["map_width_mm"] / 25.4),
        "layout_name": layout_name, "map_bbox": bbox, "pdf_dimensions": pdf_dimensions,
        "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "render_sha256": report["render_sha256"], "print_instruction": "100% / actual size; disable fit-to-page"}
    audit.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))
    return record
