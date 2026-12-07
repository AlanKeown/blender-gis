"""QGIS Python: assemble_style_study(WORKDIR).

Blend the registered Blender passes and export an A3 comparison at 1:25,000.
Preserve the study's measured geography and record every tonal adjustment.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from osgeo import gdal
from qgis.PyQt.QtGui import QColor, QFont, QImage
from qgis.PyQt.QtCore import Qt
from qgis.core import (
    QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemPicture,
    QgsLayoutMeasurement, QgsLayoutPoint, QgsLayoutSize, QgsPrintLayout,
    QgsProject, QgsReadWriteContext,
)


def srgb_to_linear(values):
    return np.where(values <= 0.04045, values / 12.92, ((values + 0.055) / 1.055) ** 2.4)


def normalise_comparison_pdf(source, target, title="Batlow relief style study"):
    from pypdf import PdfReader, PdfWriter, Transformation
    from pypdf.generic import RectangleObject
    reader = PdfReader(str(source))
    assert len(reader.pages) == 1
    page = reader.pages[0]
    transforms = []
    for operands, operation in page.get_contents().operations:
        if operation != b"cm" or len(operands) != 6:
            continue
        a, b, c, d, e, f = map(float, operands)
        if a > 1 and abs(a - d) < 1e-6 and b == c == 0:
            if abs(e / a - 15) < 1e-4 and abs(f / a - 70) < 1e-4:
                transforms.append(a)
    assert transforms
    correction = (300 / 25.4) / transforms[0]
    assert abs(correction - 1) < 0.001
    width, height = 420 * 72 / 25.4, 297 * 72 / 25.4
    page.add_transformation(Transformation((correction, 0, 0, correction, 0,
        height - correction * float(page.mediabox.height))))
    page.mediabox = RectangleObject([0, 0, width, height])
    page.cropbox = RectangleObject([0, 0, width, height])
    writer = PdfWriter()
    writer.add_page(page)
    writer.add_metadata({"/Title": title + " — A3 comparison",
                         "/Subject": "Three registered crops, each 120 mm wide. Print at 100%."})
    with target.open("xb") as stream:
        writer.write(stream)
    check = PdfReader(str(target))
    assert abs(float(check.pages[0].mediabox.width) * 25.4 / 72 - 420) < 0.0001
    assert abs(float(check.pages[0].mediabox.height) * 25.4 / 72 - 297) < 0.0001
    return correction


def assemble_style_study(working_directory, study_name="batlow-style-study"):
    project = QgsProject.instance()
    initially_dirty = project.isDirty()
    directory = Path(working_directory) / "results" / study_name
    metadata = json.loads((directory / "study.json").read_text(encoding="utf-8"))
    render = json.loads((directory / "render.json").read_text(encoding="utf-8"))
    settings = metadata["config"]["style_study"]
    detailed = settings.get("baseline_mode", "existing") == "render"
    title = metadata["config"]["project"].get("title", "Batlow")
    scale_text = f"1:{settings['scale_denominator']:,}"
    crop_km = (settings["crop_bbox"][2] - settings["crop_bbox"][0]) / 1000
    for name in (["A-current.png"] if not detailed else ["A-current.tif"]) + ["B-generalised.tif", "C-cartographic.png",
                 "C-cartographic.tif", "comparison.pdf", "comparison-exporter-original.pdf",
                 "comparison.qpt", "comparison.webp", "comparison.json"]:
        if (directory / name).exists():
            raise FileExistsError(directory / name)
    for name, checksum in render["output_sha256"].items():
        assert hashlib.sha256((directory / name).read_bytes()).hexdigest() == checksum
    masks = np.load(directory / "composite-masks.npz")
    weights, aerial = masks["weights"], masks["aerial"]
    assert np.allclose(weights.sum(axis=0), 1, atol=1e-6)
    directional = []
    for azimuth in settings["lighting_azimuths_degrees"]:
        image = gdal.Open(str(directory / f"directional-{azimuth}.png"))
        assert image.GetRasterBand(1).DataType == gdal.GDT_UInt16
        directional.append(srgb_to_linear(image.GetRasterBand(1).ReadAsArray().astype(np.float64) / 65535))
    illumination = (np.stack(directional) * weights).sum(axis=0)
    flat = np.sin(np.radians(settings["lighting_elevation_degrees"]))
    darkness = (flat - illumination) / flat
    # A soft highlight shoulder preserves slope variation instead of clipping
    # every illuminated face to white. These tones are display-referred greys.
    tone = np.where(darkness >= 0,
        settings["paper_tone"] - settings["shadow_strength"] * aerial * darkness,
        settings["paper_tone"] + (1 - settings["paper_tone"]) * (1 - np.exp(3 * darkness)))
    tone = np.clip(tone, 0.08, 1)
    if "water" in masks and "preserve_water_level_m" in settings:
        tone[masks["water"]] = settings["paper_tone"]
    assert np.isfinite(tone).all() and tone.std() > 0.03
    crop = settings["crop_bbox"]
    if detailed:
        out = gdal.Translate(str(directory / "A-current.tif"), str(directory / "A-current.png"),
            outputSRS=settings["crs"], outputBounds=[crop[0], crop[3], crop[2], crop[1]],
            creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=2"])
        out = None
    reference = gdal.Open(str(directory / "A-current.tif"))
    output = gdal.GetDriverByName("GTiff").Create(str(directory / "C-cartographic.tif"),
        tone.shape[1], tone.shape[0], 1, gdal.GDT_UInt16,
        options=["TILED=YES", "COMPRESS=DEFLATE", "PREDICTOR=2"])
    output.SetGeoTransform(reference.GetGeoTransform())
    output.SetProjection(reference.GetProjection())
    output.GetRasterBand(1).WriteArray(np.rint(tone * 65535).astype(np.uint16))
    output = None
    out = gdal.Translate(str(directory / "C-cartographic.png"), str(directory / "C-cartographic.tif"), format="PNG")
    out = None
    if not detailed:
        out = gdal.Translate(str(directory / "A-current.png"), reference, format="PNG")
        out = None
    out = gdal.Translate(str(directory / "B-generalised.tif"), str(directory / "B-generalised.png"),
        outputSRS=settings["crs"], outputBounds=[crop[0], crop[3], crop[2], crop[1]],
        creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=2"])
    out = None
    statistics = {}
    for name in ("A-current", "B-generalised", "C-cartographic"):
        image = gdal.Open(str(directory / (name + ".tif")))
        assert [image.RasterXSize, image.RasterYSize] == settings["resolution"]
        assert np.allclose(image.GetGeoTransform(), reference.GetGeoTransform(), atol=1e-8)
        assert image.GetProjection() == reference.GetProjection()
        luminance = image.GetRasterBand(1).ReadAsArray() / 65535
        statistics[name] = {"mean": float(luminance.mean()), "standard_deviation": float(luminance.std()),
                            "white_fraction": float((luminance >= 0.999).mean())}
        im = QImage(str(directory / (name + ".png")))
        assert not im.isNull() and [im.width(), im.height()] == settings["resolution"]
        assert im.scaled(900, 900, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(
            str(directory / (name + ".webp")), "WEBP", 90)

    layout = QgsPrintLayout(QgsProject.instance())
    layout.initializeDefaults()
    layout.setName(title + " — cartographic style comparison")
    layout.pageCollection().page(0).setPageSize(QgsLayoutSize(420, 297))
    layout.renderContext().setDpi(300)

    def label(text, x, y, width, height, size=10, bold=False):
        item = QgsLayoutItemLabel(layout)
        item.setText(text)
        font = QFont("Arial", size)
        font.setBold(bold)
        item.setFont(font)
        item.setFontColor(QColor("#292929"))
        layout.addLayoutItem(item)
        item.attemptMove(QgsLayoutPoint(x, y))
        item.attemptResize(QgsLayoutSize(width, height))
        return item

    label(title.upper() + " / RELIEF STYLE STUDY", 15, 12, 390, 14, 20, True)
    label(f"Same {crop_km:g} × {crop_km:g} km crop  ·  North up  ·  1.5× vertical exaggeration  ·  Each panel 120 mm at {scale_text}", 15, 29, 390, 10, 11)
    resolution = metadata.get("native_resolution_m", 2)
    baseline_description = (f"{resolution:g} m DEM sampled as native-grid geometry.\nNorth-west sun: 315° azimuth, 30° elevation.\nRetains small surface features." if detailed else
                            "4 m geometry + 2 m residual bump.\nNorth-west sun: 315° azimuth, 30° elevation.\nRetains small surface features.")
    sigma1, sigma2 = settings["generalisation_sigma_m"]
    variants = [
        ("A-current", "A / Detailed baseline" if detailed else "A / Current render", "Physical terrain and cast shadows", baseline_description),
        ("B-generalised", "B / Generalised", "Simplified terrain; reference lighting",
         f"80% Gaussian σ{sigma1:g} m + 20% σ{sigma2:g} m terrain.\nSame grey material and light as A.\nSmall irregularities are suppressed."),
        ("C-cartographic", "C / Cartographic", "Local lighting and aerial perspective",
         "Same generalised terrain as B.\nBlended 285° / 315° / 345° slope illumination.\nHigher terrain has stronger contrast; no cast shadows."),
    ]
    for x, (stem, title, subtitle, description) in zip([15, 150, 285], variants):
        label(title, x, 46, 120, 9, 14, True)
        label(subtitle, x, 57, 120, 8, 10)
        picture = QgsLayoutItemPicture(layout)
        layout.addLayoutItem(picture)
        picture.setResizeMode(QgsLayoutItemPicture.Zoom)
        picture.setPicturePath(str(directory / (stem + ".png")))
        picture.attemptMove(QgsLayoutPoint(x, 70))
        picture.attemptResize(QgsLayoutSize(120, 120))
        picture.setFrameEnabled(True)
        picture.setFrameStrokeWidth(QgsLayoutMeasurement(0.15))
        label(description, x, 198, 120, 28, 10)
    label("PRINT AT 100% / ACTUAL SIZE", 15, 239, 390, 9, 12, True)
    label(f"A3 landscape (420 × 297 mm). Each {crop_km:g} km crop is 120 mm wide; approximately 300 dpi. Disable fit-to-page.", 15, 250, 390, 9, 10)
    label("C is an algorithmic study of manual relief principles. Gaussian smoothing can suppress small geographic features.", 15, 263, 390, 9, 9)
    footer = ("Reservoir: synthetic 370.7 m gap fill retained. Flat-water core inferred from elevation; not a surveyed shoreline."
              if "preserve_water_level_m" in settings else
              "Source: NSW Spatial Services DEMs; EPSG:7855; AHD71. Licence confirmation pending. Authoritative elevation data is unchanged.")
    label(footer, 15, 275, 390, 9, 9)
    assert layout.saveAsTemplate(str(directory / "comparison.qpt"), QgsReadWriteContext())
    exporter = QgsLayoutExporter(layout)
    pdf_settings = QgsLayoutExporter.PdfExportSettings()
    pdf_settings.dpi = 300
    pdf_settings.appendGeoreference = False
    raw_pdf, final_pdf = directory / "comparison-exporter-original.pdf", directory / "comparison.pdf"
    assert exporter.exportToPdf(str(raw_pdf), pdf_settings) == QgsLayoutExporter.Success
    correction = normalise_comparison_pdf(raw_pdf, final_pdf, title)
    raster = gdal.OpenEx(str(final_pdf), open_options=["DPI=72"])
    assert raster is not None
    proof = directory / "comparison-proof.png"
    out = gdal.Translate(str(proof), raster, format="PNG")
    out = None
    raster = None
    im = QImage(str(proof))
    assert im.scaled(1400, 1400, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(
        str(directory / "comparison.webp"), "WEBP", 92)
    assert im.scaled(1000, 1000, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(
        str(directory / "comparison-screen.webp"), "WEBP", 90)
    report = {"crop_bbox": crop, "crs": settings["crs"], "resolution": settings["resolution"],
        "print_page_mm": [420, 297], "panel_width_mm": 120, "scale_denominator": settings["scale_denominator"],
        "effective_dpi": settings["resolution"][0] / (120 / 25.4), "pdf_scale_correction": correction,
        "statistics": statistics, "settings": settings,
        "highlight_curve": "paper + (1-paper) * (1-exp(3*darkness)) for light-facing slopes",
        "source_terrain_sha256": metadata["source_terrain_sha256"],
        "pdf_sha256": hashlib.sha256(final_pdf.read_bytes()).hexdigest(),
        "variant_sha256": {name: hashlib.sha256((directory / (name + ".png")).read_bytes()).hexdigest()
                           for name, *_ in variants}}
    (directory / "comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    # The standalone layout is not registered with the project. Its construction
    # emits dirty signals, although no project layer or saved layout is changed.
    project.setDirty(initially_dirty)
    print(json.dumps(report, indent=2))
    return report
