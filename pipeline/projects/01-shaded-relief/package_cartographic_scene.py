"""Blender --background --factory-startup --python package_cartographic_scene.py -- OUTPUTDIR.

Pack the finished cartographic colour master onto the registered terrain scene.
Reopen it and render a native-pixel centre crop to verify its colour/coordinate mapping.
"""
import hashlib
import json
from pathlib import Path
import sys

import bpy


def package_cartographic_scene(output_directory):
    directory=Path(output_directory)
    target=directory/"cartographic.blend"
    if target.exists():raise FileExistsError(target)
    metadata=json.loads((directory/"map.json").read_text(encoding="utf-8"))
    finish=json.loads((directory/"finish.json").read_text(encoding="utf-8"))
    assert hashlib.sha256((directory/"map.png").read_bytes()).hexdigest()==finish["map_png_sha256"]
    bpy.ops.wm.open_mainfile(filepath=str(directory/"lighting.blend"))
    scene=bpy.context.scene
    terrain=next(o for o in scene.objects if o.type=="MESH")
    material=terrain.data.materials[0];nodes=material.node_tree.nodes;nodes.clear()
    for image in list(bpy.data.images):
        if image.source=="FILE" and image.users==0:bpy.data.images.remove(image)
    image=bpy.data.images.load(str(directory/"map.png"),check_existing=False)
    image.colorspace_settings.name="sRGB";image.pack()
    frame=metadata["render_frame_bbox"];ox,oy,oz=metadata["origin"]
    geometry=nodes.new("ShaderNodeNewGeometry")
    subtract=nodes.new("ShaderNodeVectorMath");subtract.operation="SUBTRACT"
    subtract.inputs[1].default_value=(frame[0]-ox,frame[1]-oy,0)
    divide=nodes.new("ShaderNodeVectorMath");divide.operation="DIVIDE"
    divide.inputs[1].default_value=(frame[2]-frame[0],frame[3]-frame[1],1)
    material.node_tree.links.new(geometry.outputs["Position"],subtract.inputs[0])
    material.node_tree.links.new(subtract.outputs["Vector"],divide.inputs[0])
    texture=nodes.new("ShaderNodeTexImage");texture.image=image
    texture.interpolation="Linear";texture.extension="EXTEND"
    material.node_tree.links.new(divide.outputs["Vector"],texture.inputs["Vector"])
    emission=nodes.new("ShaderNodeEmission")
    material.node_tree.links.new(texture.outputs["Color"],emission.inputs["Color"])
    output=nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(emission.outputs[0],output.inputs["Surface"])
    scene["cartographic_colour_master_sha256"]=finish["map_png_sha256"]
    scene["cartographic"]=json.dumps(metadata)
    # A packed scene should reopen on machines without the original OptiX setup.
    scene.cycles.device="CPU"
    scene.render.threads_mode="FIXED";scene.render.threads=8
    scene.render.filepath=str(directory/"cartographic-rerender.png")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                area.spaces.active.region_3d.view_perspective="CAMERA"
                area.spaces.active.clip_end=30000
    bpy.ops.wm.save_as_mainfile(filepath=str(target))
    bpy.ops.wm.open_mainfile(filepath=str(target))
    scene=bpy.context.scene
    terrain=next(o for o in scene.objects if o.type=="MESH")
    assert len(scene.objects)==2 and scene.unit_settings.scale_length==1
    assert scene.camera.data.ortho_scale==frame[2]-frame[0]
    assert abs(terrain.scale.z-metadata["config"]["vertical"]["exaggeration"])<1e-6
    assert [scene.render.resolution_x,scene.render.resolution_y]==finish["resolution"]
    assert all(i.packed_file for i in bpy.data.images if i.source=="FILE")
    nx,ny=finish["resolution"];crop=128
    xoff=nx//2-crop//2;yoff=ny//2-crop//2
    pixel=(frame[2]-frame[0])/nx
    scene.camera.location.x=frame[0]+(xoff+crop/2)*pixel-ox
    scene.camera.location.y=frame[3]-(yoff+crop/2)*pixel-oy
    scene.camera.data.ortho_scale=crop*pixel
    scene.render.resolution_x=crop;scene.render.resolution_y=crop
    scene.render.filepath=str(directory/"scene-colour-check.png")
    bpy.ops.render.render(write_still=True)
    record={"reopened":True,"self_contained":True,"vertices":len(terrain.data.vertices),
        "quads":len(terrain.data.polygons),"full_resolution":finish["resolution"],
        "full_camera_width_m":frame[2]-frame[0],"vertical_exaggeration":terrain.scale.z,
        "crop_offset":[xoff,yoff],"crop_size":crop,"map_png_sha256":finish["map_png_sha256"]}
    (directory/"scene.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    sidecar={"crs":metadata["config"]["aoi"]["crs"],"origin":metadata["origin"],
        "vertical_datum":metadata["config"]["vertical"]["datum"],
        "vertical_exaggeration":metadata["config"]["vertical"]["exaggeration"],
        "map_bbox":frame,"terrain_bbox":metadata["terrain_bbox"],
        "geometry_spacing_m":metadata["config"]["cartographic"]["mesh_spacing_m"],
        "normal_resolution_m":metadata["native_resolution_m"]}
    target.with_suffix(".georef.json").write_text(json.dumps(sidecar,indent=2)+"\n",encoding="utf-8")
    print("CARTOGRAPHIC_SCENE:"+json.dumps(record),flush=True)


if __name__=="__main__":
    package_cartographic_scene(sys.argv[sys.argv.index("--")+1])
