"""QGIS Python: validate_cartographic(OUTPUTDIR).

Independently check source integrity, full extent, lighting direction and print scale.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from osgeo import gdal
from scipy.ndimage import map_coordinates
from pypdf import PdfReader
from qgis.core import QgsCoordinateReferenceSystem


def file_hash(path):
    digest=hashlib.sha256()
    with open(path,"rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):digest.update(block)
    return digest.hexdigest()


def linear(values):
    return np.where(values<=0.04045,values/12.92,((values+0.055)/1.055)**2.4)


def validate_cartographic(output_directory, require_scene=True):
    directory=Path(output_directory)
    metadata=json.loads((directory/"map.json").read_text(encoding="utf-8"))
    finish=json.loads((directory/"finish.json").read_text(encoding="utf-8"))
    cfg=metadata["config"];settings=cfg["cartographic"]
    working=directory.parent.parent
    source=working/cfg["raster"]["output_directory"]/"terrain.tif"
    export=json.loads(source.with_name("export.json").read_text(encoding="utf-8"))
    assert file_hash(source)==metadata["source_sha256"]==export["terrain_sha256"]
    assert np.allclose(finish["frame_bbox"],export["render_frame_bbox"],rtol=0,atol=1e-7)
    image=gdal.Open(str(directory/"map.tif"));nx,ny=finish["resolution"]
    assert [image.RasterXSize,image.RasterYSize]==[nx,ny]
    assert image.RasterCount==3 and image.GetRasterBand(1).DataType==gdal.GDT_UInt16
    assert QgsCoordinateReferenceSystem(image.GetProjection()).authid()==cfg["aoi"]["crs"]
    frame=finish["frame_bbox"];gt=image.GetGeoTransform()
    assert abs(gt[0]-frame[0])<1e-7 and abs(gt[3]-frame[3])<1e-7
    assert abs(gt[0]+nx*gt[1]-frame[2])<1e-7
    assert abs(gt[3]+ny*gt[5]-frame[1])<1e-7
    assert file_hash(directory/"map.tif")==finish["map_tif_sha256"]
    assert file_hash(directory/"map.png")==finish["map_png_sha256"]
    assert file_hash(directory/"map.pdf")==finish["pdf_sha256"]
    # Point samples avoid GDAL downsampling kernels, testing the actual full-map
    # image-to-ground registration and north/south orientation of the lighting.
    row=np.linspace(20,ny-21,43).astype(int);col=np.linspace(20,nx-21,43).astype(int)
    yy,xx=np.meshgrid(row,col,indexing="ij")
    bounds=metadata["terrain_bbox"];resolution=metadata["native_resolution_m"]
    sx=(frame[0]+(xx+0.5)*(frame[2]-frame[0])/nx-bounds[0])/resolution-0.5
    sy=(bounds[3]-(frame[3]-(yy+0.5)*(frame[3]-frame[1])/ny))/resolution-0.5
    normal_ds=gdal.Open(str(directory/"world-normals.png"))
    normal=np.stack([map_coordinates(normal_ds.GetRasterBand(i).ReadAsArray().astype(np.float32)/65535,
        [sy,sx],order=1,mode="nearest",prefilter=False)*2-1 for i in range(1,4)])
    normal/=np.linalg.norm(normal,axis=0)
    errors={}
    mask_ds=gdal.Open(str(directory/"tonal-masks.tif"));mgt=mask_ds.GetGeoTransform()
    world_x=frame[0]+(xx+0.5)*(frame[2]-frame[0])/nx
    world_y=frame[3]-(yy+0.5)*(frame[3]-frame[1])/ny
    mx=(world_x-mgt[0])/mgt[1]-0.5;my=(mgt[3]-world_y)/abs(mgt[5])-0.5
    controls=np.stack([map_coordinates(mask_ds.GetRasterBand(i).ReadAsArray(),[my,mx],
        order=1,mode="nearest",prefilter=False) for i in range(1,5)])
    controls[:3]/=controls[:3].sum(axis=0)
    signed_illumination=np.zeros(xx.shape,dtype=np.float64)
    el=np.radians(settings["lighting_elevation_degrees"])
    for index,angle in enumerate(settings["lighting_azimuths_degrees"]):
        az=np.radians(angle);light=[np.sin(az)*np.cos(el),np.cos(az)*np.cos(el),np.sin(el)]
        expected=np.maximum(np.einsum("i,ijk->jk",light,normal),0)
        actual_ds=gdal.Open(str(directory/f"directional-{angle}.png"))
        actual=linear(actual_ds.GetRasterBand(1).ReadAsArray()[yy,xx].astype(np.float32)/65535)
        signed_illumination+=(actual+np.minimum(np.einsum("i,ijk->jk",light,normal),0))*controls[index]
        error=np.abs(actual-expected)
        median,p95=np.percentile(error,[50,95])
        assert median<0.005 and p95<0.025,(angle,float(median),float(p95))
        errors[str(angle)]={"median":float(median),"p95":float(p95)}
    darkness=(np.sin(el)-signed_illumination)/np.sin(el)
    max_ink=settings["paper_tone"]-0.12
    expected_tone=np.where(darkness>=0,
        settings["paper_tone"]-max_ink*np.tanh(settings["shadow_strength"]*controls[3]*darkness/max_ink),
        settings["paper_tone"]+(1-settings["paper_tone"])*(1-np.exp(3*darkness)))
    water=gdal.Open(str(directory/"water-core.tif")).ReadAsArray()
    iy=np.rint(sy).astype(int);ix=np.rint(sx).astype(int)
    neighbourhood=np.stack([water[np.clip(iy+dy,0,water.shape[0]-1),np.clip(ix+dx,0,water.shape[1]-1)]
        for dy in range(-2,3) for dx in range(-2,3)])
    stable=neighbourhood.min(axis=0)==neighbourhood.max(axis=0)
    water_control=neighbourhood[0]
    expected_rgb=np.stack([expected_tone*settings["highlight_rgb"][i]+(1-expected_tone)*settings["shadow_rgb"][i]
        for i in range(3)])
    for i in range(3):expected_rgb[i]=expected_rgb[i]*(1-water_control)+settings["water_rgb"][i]*water_control
    actual_rgb=np.stack([image.GetRasterBand(i).ReadAsArray()[yy,xx]/65535 for i in range(1,4)])
    composite_error=np.abs(actual_rgb[:,stable]-expected_rgb[:,stable])
    composite_median,composite_p95=np.percentile(composite_error,[50,95])
    assert composite_median<0.005 and composite_p95<0.015,(float(composite_median),float(composite_p95))
    page=PdfReader(str(directory/"map.pdf")).pages[0]
    page_mm=[float(page.mediabox.width)*25.4/72,float(page.mediabox.height)*25.4/72]
    assert np.allclose(page_mm,settings["page_mm"],rtol=0,atol=0.0001)
    physical_width=(frame[2]-frame[0])/settings["scale_denominator"]*1000
    assert abs(physical_width-settings["map_width_mm"])<1e-6
    result={"source_unchanged":True,"full_extent_verified":True,"rgb_16bit":True,
        "lighting_control_samples":int(xx.size),"lighting_errors_linear":errors,
        "page_mm":page_mm,"map_width_mm":physical_width,
        "scale_denominator":settings["scale_denominator"]}
    result["signed_composite_control_samples"]=int(stable.sum())
    result["signed_composite_error"]={"median":float(composite_median),"p95":float(composite_p95)}
    if require_scene:
        scene=json.loads((directory/"scene.json").read_text(encoding="utf-8"))
        xoff,yoff=scene["crop_offset"];size=scene["crop_size"]
        expected=image.ReadAsArray(xoff,yoff,size,size).astype(np.float32)/65535
        check=gdal.Open(str(directory/"scene-colour-check.png")).ReadAsArray().astype(np.float32)/65535
        error=np.abs(expected-check);median,p95=np.percentile(error,[50,95])
        assert median<0.01 and p95<0.035,(float(median),float(p95))
        result["packed_scene_reopened"]=scene["reopened"]
        result["scene_colour_error"]={"median":float(median),"p95":float(p95)}
        path=directory/"validation.json"
        if path.exists():raise FileExistsError(path)
        path.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))
    return result
