"""QGIS Python: finish_cartographic(OUTPUTDIR).

Composite the full-map passes into a registered 16-bit colour master and print PDF.
Save an independent QGIS project and layout; leave the live project untouched.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from osgeo import gdal
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import RectangleObject
from qgis.PyQt.QtGui import QColor, QFont, QImage
from qgis.PyQt.QtCore import Qt
from qgis.core import (
    Qgis, QgsProject, QgsCoordinateReferenceSystem, QgsRasterLayer,
    QgsMultiBandColorRenderer, QgsContrastEnhancement, QgsRectangle,
    QgsPrintLayout, QgsLayoutItemLabel, QgsLayoutItemMap, QgsLayoutItemScaleBar,
    QgsLayoutItemShape, QgsFillSymbol, QgsLayoutPoint, QgsLayoutSize,
    QgsLayoutMeasurement, QgsLayoutExporter, QgsReadWriteContext,
)


def file_hash(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def linear(values):
    return np.where(values <= 0.04045, values / 12.92, ((values + 0.055) / 1.055) ** 2.4)


def normalise_pdf(source, target, settings, map_xy):
    reader = PdfReader(str(source));page = reader.pages[0]
    scales = []
    for operands, operator in page.get_contents().operations:
        if operator != b"cm" or len(operands) != 6:continue
        a,b,c,d,e,f = map(float,operands)
        if a>1 and abs(a-d)<1e-6 and b==c==0:
            if abs(e/a-map_xy[0])<1e-4 and abs(f/a-map_xy[1])<1e-4:scales.append(a)
    assert scales and max(scales)-min(scales)<1e-6
    correction = (settings["dpi"]/25.4)/scales[0]
    assert abs(correction-1)<0.001
    width,height = [mm*72/25.4 for mm in settings["page_mm"]]
    page.add_transformation(Transformation((correction,0,0,correction,0,height-correction*float(page.mediabox.height))))
    page.mediabox=RectangleObject([0,0,width,height]);page.cropbox=RectangleObject([0,0,width,height])
    writer=PdfWriter();writer.add_page(page)
    writer.add_metadata({"/Title":settings["title"]+" — cartographic relief",
                         "/Subject":f"1:{settings['scale_denominator']:,}. Print at 100% / actual size."})
    with target.open("xb") as stream:writer.write(stream)
    return correction


def finish_cartographic(output_directory):
    directory=Path(output_directory)
    metadata=json.loads((directory/"map.json").read_text(encoding="utf-8"))
    render=json.loads((directory/"render.json").read_text(encoding="utf-8"))
    cfg=metadata["config"];settings=cfg["cartographic"]
    for name in ["map.tif","map.png","map.pdf","map.qgz","layout.qpt","finish.json"]:
        if (directory/name).exists():raise FileExistsError(directory/name)
    frame=metadata["render_frame_bbox"];nx,ny=settings["resolution"]
    masks=gdal.Warp("",str(directory/"tonal-masks.tif"),format="MEM",outputBounds=frame,
        width=nx,height=ny,resampleAlg="bilinear").ReadAsArray()
    masks[:3]/=masks[:3].sum(axis=0)
    illumination=np.zeros((ny,nx),dtype=np.float32)
    bounds=metadata["terrain_bbox"]
    normal_source=gdal.Translate("",str(directory/"world-normals.png"),format="VRT",
        outputSRS=cfg["aoi"]["crs"],outputBounds=[bounds[0],bounds[3],bounds[2],bounds[1]])
    normal_grid=gdal.Warp("",normal_source,format="MEM",outputBounds=frame,
        width=nx,height=ny,resampleAlg="bilinear")
    # Cycles' Lambert pass clips negative dot products. Recover those values from
    # the same normal field so away-facing slopes retain structure in the artistic
    # tone curve. Positive illumination still comes from the registered render.
    backface_counts={}
    for index,angle in enumerate(settings["lighting_azimuths_degrees"]):
        path=directory/f"directional-{angle}.png"
        assert file_hash(path)==render["passes_sha256"][str(angle)]
        image=gdal.Open(str(path))
        assert image.GetRasterBand(1).DataType==gdal.GDT_UInt16
        assert [image.RasterXSize,image.RasterYSize]==[nx,ny]
        values=image.GetRasterBand(1).ReadAsArray().astype(np.float32)/65535
        rendered=linear(values)
        az=np.radians(angle);el=np.radians(settings["lighting_elevation_degrees"])
        light=np.array([np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)],dtype=np.float32)
        count=0
        for first in range(0,ny,128):
            height=min(128,ny-first)
            normal=normal_grid.ReadAsArray(0,first,nx,height).astype(np.float32)/65535*2-1
            normal/=np.linalg.norm(normal,axis=0)
            negative=np.minimum(np.einsum("i,ijk->jk",light,normal),0)
            count+=int((negative < -1e-5).sum())
            illumination[first:first+height]+=(rendered[first:first+height]+negative)*masks[index,first:first+height]
        backface_counts[str(angle)]=count
    normal_grid=None;normal_source=None
    flat=np.sin(np.radians(settings["lighting_elevation_degrees"]))
    darkness=(flat-illumination)/flat
    max_ink=settings["paper_tone"]-0.12
    tone=np.where(darkness>=0,
        settings["paper_tone"]-max_ink*np.tanh(settings["shadow_strength"]*masks[3]*darkness/max_ink),
        settings["paper_tone"]+(1-settings["paper_tone"])*(1-np.exp(3*darkness)))
    tone=np.clip(tone,0.12,1).astype(np.float32)
    water=gdal.Warp("",str(directory/"water-core.tif"),format="MEM",outputBounds=frame,
        width=nx,height=ny,resampleAlg="average",outputType=gdal.GDT_Float32).ReadAsArray()
    water=np.clip(water,0,1)
    assert np.isfinite(tone).all() and np.isfinite(water).all()
    output=gdal.GetDriverByName("GTiff").Create(str(directory/"map.tif"),nx,ny,3,gdal.GDT_UInt16,
        options=["TILED=YES","COMPRESS=DEFLATE","PREDICTOR=2"])
    output.SetGeoTransform([frame[0],(frame[2]-frame[0])/nx,0,frame[3],0,-(frame[3]-frame[1])/ny])
    srs=QgsCoordinateReferenceSystem(cfg["aoi"]["crs"])
    output.SetProjection(srs.toWkt())
    effective_dpi=nx/(settings["map_width_mm"]/25.4)
    output.SetMetadataItem("TIFFTAG_RESOLUTIONUNIT","2")
    output.SetMetadataItem("TIFFTAG_XRESOLUTION",str(effective_dpi))
    output.SetMetadataItem("TIFFTAG_YRESOLUTION",str(effective_dpi))
    for index in range(3):
        colour=tone*settings["highlight_rgb"][index]+(1-tone)*settings["shadow_rgb"][index]
        colour=colour*(1-water)+settings["water_rgb"][index]*water
        band=output.GetRasterBand(index+1)
        band.WriteArray(np.rint(np.clip(colour,0,1)*65535).astype(np.uint16))
        band.SetColorInterpretation([gdal.GCI_RedBand,gdal.GCI_GreenBand,gdal.GCI_BlueBand][index])
    output.FlushCache();band=None;output=None
    png=gdal.Translate(str(directory/"map.png"),str(directory/"map.tif"),format="PNG",
                       creationOptions=["WORLDFILE=YES"]);png=None
    del masks,illumination,darkness,values,colour,rendered,normal,negative

    # Build a separate, editable map project with relative output references.
    project=QgsProject();project.setCrs(srs);project.setFileName(str(directory/"map.qgz"))
    project.setFilePathStorage(Qgis.FilePathType.Relative)
    project.setTitle(settings["title"]+" — cartographic relief")
    layer=QgsRasterLayer(str(directory/"map.tif"),"Cartographic relief","gdal");assert layer.isValid()
    renderer=QgsMultiBandColorRenderer(layer.dataProvider(),1,2,3)
    for setter in [renderer.setRedContrastEnhancement,renderer.setGreenContrastEnhancement,renderer.setBlueContrastEnhancement]:
        enhancement=QgsContrastEnhancement(layer.dataProvider().dataType(1))
        enhancement.setContrastEnhancementAlgorithm(QgsContrastEnhancement.StretchToMinimumMaximum)
        enhancement.setMinimumValue(0);enhancement.setMaximumValue(65535);setter(enhancement)
    layer.setRenderer(renderer);project.addMapLayer(layer)
    layout=QgsPrintLayout(project);layout.initializeDefaults();layout.setName("Full cartographic print")
    layout.pageCollection().page(0).setPageSize(QgsLayoutSize(*settings["page_mm"]))
    layout.renderContext().setDpi(settings["dpi"])
    page_w,page_h=settings["page_mm"];width=settings["map_width_mm"]
    x=(page_w-width)/2;y=130 if page_h>700 else 70
    map_xy=[x,y]
    def label_text(text,px,py,w,h,size=10,bold=False):
        item=QgsLayoutItemLabel(layout);item.setText(text)
        font=QFont("Arial",size);font.setBold(bold);item.setFont(font);item.setFontColor(QColor("#292929"))
        layout.addLayoutItem(item);item.attemptMove(QgsLayoutPoint(px,py));item.attemptResize(QgsLayoutSize(w,h))
        return item
    title=settings["title"].split(" / ")[0].upper()
    label_text(title,x,y-58,width-40,18,30,True)
    label_text(settings["title"]+"  ·  Cartographic shaded relief",x,y-35,width-40,11,13)
    label_text("New South Wales, Australia  ·  North up  ·  GDA2020 / MGA zone 55",x,y-22,width-40,10,10)
    label_text("N\n↑",x+width-23,y-58,20,25,19,True)
    map_item=QgsLayoutItemMap(layout);layout.addLayoutItem(map_item)
    map_item.attemptMove(QgsLayoutPoint(x,y));map_item.attemptResize(QgsLayoutSize(width,width))
    map_item.setCrs(srs);map_item.setLayers([layer]);map_item.setKeepLayerSet(True)
    map_item.setExtent(QgsRectangle(*frame));map_item.setMapRotation(0)
    map_item.setFrameEnabled(True);map_item.setFrameStrokeWidth(QgsLayoutMeasurement(0.15))
    assert abs(map_item.scale()-settings["scale_denominator"])<0.01
    bottom=y+width+10
    scale=QgsLayoutItemScaleBar(layout);scale.setStyle("Single Box");scale.setLinkedMap(map_item)
    scale.setUnits(Qgis.DistanceUnit.Kilometers);scale.setUnitsPerSegment(0.25 if settings["scale_denominator"]==12500 else 0.5)
    scale.setNumberOfSegments(4);scale.setNumberOfSegmentsLeft(0);scale.setUnitLabel("km")
    scale.setHeight(2.5);scale.setFont(QFont("Arial",9));layout.addLayoutItem(scale)
    scale.attemptMove(QgsLayoutPoint(x,bottom))
    label_text(f"1:{settings['scale_denominator']:,}  ·  Print at 100% / actual size",x+110,bottom,width-110,10,12,True)
    label_text(f"Map frame: {width} × {width} mm  ·  {nx:,} × {ny:,} pixels  ·  approximately 300 dpi",x+110,bottom+10,width-110,9,9)
    label_text("Refined terrain generalisation  ·  Local north-west illumination  ·  Vertical exaggeration 1.5×",x,bottom+30,width,10,10)
    label_text("EPSG:7855  ·  AHD71 elevations  ·  Source DEMs: NSW Spatial Services",x,bottom+43,width,9,10)
    sigma1,sigma2=settings["generalisation_sigma_m"]
    label_text(f"Generalisation σ{sigma1:g} / σ{sigma2:g} m with ridge enhancement; native-resolution slope normals. No cast shadows.",x,bottom+56,width,9,9)
    if metadata["water_core_cells"]:
        shape=QgsLayoutItemShape(layout);shape.setShapeType(QgsLayoutItemShape.Rectangle)
        rgb=','.join(str(round(c*255)) for c in settings["water_rgb"])
        shape.setSymbol(QgsFillSymbol.createSimple({'color':rgb,'outline_style':'no'}))
        layout.addLayoutItem(shape);shape.attemptMove(QgsLayoutPoint(x,bottom+70));shape.attemptResize(QgsLayoutSize(5,3))
        label_text("Water: inferred elevation-based core; not a surveyed or acquisition-date shoreline.",x+8,bottom+66,width-8,10,9)
    else:
        label_text("External terrain context is limited to supplied coverage; original acquisition seams may remain.",x,bottom+66,width,10,9)
    label_text("Based on NSW Spatial Services DEMs © Department Finance, Services and Innovation. CC BY 3.0 AU: creativecommons.org/licenses/by/3.0/au/",x,bottom+77,width,8,8)
    extraction_date=settings["source_extraction_date"]
    label_text(f"Modified: reprojection, infill where applicable, generalisation, exaggeration and shading. Derived 7 Dec 2026; source extracted {extraction_date} (TIFF Modified, Australia/Sydney).",x,bottom+86,width,8,8)
    paper="A1" if page_h>700 else "A2"
    label_text("Blender + QGIS  /  Shaded-relief project 01",x,page_h-18,width-100,8,9)
    label_text(f"{paper}  ·  {page_w} × {page_h} mm",x+width-95,page_h-18,95,8,9)
    project.layoutManager().addLayout(layout);assert project.write()
    context=QgsReadWriteContext();context.setPathResolver(project.pathResolver())
    assert layout.saveAsTemplate(str(directory/"layout.qpt"),context)
    exporter=QgsLayoutExporter(layout);pdf_settings=QgsLayoutExporter.PdfExportSettings()
    pdf_settings.dpi=settings["dpi"];pdf_settings.appendGeoreference=False
    assert exporter.exportToPdf(str(directory/"map-exporter-original.pdf"),pdf_settings)==QgsLayoutExporter.Success
    correction=normalise_pdf(directory/"map-exporter-original.pdf",directory/"map.pdf",settings,map_xy)
    proof=gdal.OpenEx(str(directory/"map.pdf"),open_options=["DPI=72"])
    image=gdal.Translate(str(directory/"print-proof.png"),proof,format="PNG");image=None;proof=None
    for source_file,output_file,size in [("map.png","map-preview.webp",1100),("print-proof.png","print-preview.webp",1000)]:
        image=QImage(str(directory/source_file));assert not image.isNull()
        assert image.scaled(size,size,Qt.KeepAspectRatio,Qt.SmoothTransformation).save(str(directory/output_file),"WEBP",90)
    check=QgsProject();assert check.read(str(directory/"map.qgz"))
    assert all(l.isValid() for l in check.mapLayers().values())
    assert check.layoutManager().layoutByName(layout.name()) is not None
    report={"title":settings["title"],"page_mm":settings["page_mm"],"paper":paper,
        "map_width_mm":width,"map_xy_mm":map_xy,"scale_denominator":map_item.scale(),
        "resolution":[nx,ny],"effective_dpi":effective_dpi,"pdf_scale_correction":correction,
        "frame_bbox":frame,"source_sha256":metadata["source_sha256"],
        "tone_range":[float(tone.min()),float(tone.max())],"tone_standard_deviation":float(tone.std()),
        "recovered_backface_pixels_per_pass":backface_counts,
        "shadow_curve":"Signed slope illumination with soft tanh ink limit; tone floor 0.12",
        "water_output_pixels":int((water>0.5).sum()),
        "map_png_sha256":file_hash(directory/"map.png"),"map_tif_sha256":file_hash(directory/"map.tif"),
        "pdf_sha256":file_hash(directory/"map.pdf"),"editable_project_reopened":True}
    (directory/"finish.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    return report
