"""Blender --background --factory-startup --python render_cartographic.py -- OUTPUTDIR.

Keep render_style_study.py beside this script for its grid construction helper.
Render registered full-map slope-lighting passes with packed native-resolution normals.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_style_study import create_mesh


def render_cartographic(output_directory):
    directory = Path(output_directory)
    metadata = json.loads((directory / "map.json").read_text(encoding="utf-8"))
    cfg = metadata["config"];settings = cfg["cartographic"]
    for filename in ["lighting.blend", "render.json"] + [f"directional-{a}.png" for a in settings["lighting_azimuths_degrees"]]:
        if (directory / filename).exists():raise FileExistsError(directory / filename)
    scene = bpy.data.scenes.new(settings["title"] + " — full cartographic relief")
    bpy.context.window.scene = scene
    scene.unit_settings.system = "METRIC";scene.unit_settings.scale_length = 1
    scene.render.engine = "CYCLES";scene.cycles.samples = settings["samples"]
    scene.cycles.use_denoising = False
    scene.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX";prefs.refresh_devices()
        if any(d.type == "OPTIX" for d in prefs.devices):
            for device in prefs.devices:device.use = device.type == "OPTIX"
            scene.cycles.device = "GPU"
    except (TypeError, RuntimeError):pass
    scene.render.resolution_x, scene.render.resolution_y = settings["resolution"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB";scene.render.image_settings.color_depth = "16"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0;scene.view_settings.gamma = 1
    mesh = create_mesh(directory, metadata)
    terrain = bpy.data.objects.new("Generalised full-map terrain", mesh)
    scene.collection.objects.link(terrain)
    terrain.scale.z = cfg["vertical"]["exaggeration"]
    normal_path = directory / "world-normals.png"
    assert hashlib.sha256(normal_path.read_bytes()).hexdigest() == metadata["normals_sha256"]
    image = bpy.data.images.load(str(normal_path), check_existing=False)
    image.colorspace_settings.name = "Non-Color";image.pack()
    material = bpy.data.materials.new("Cartographic slope illumination")
    material.use_nodes = True;nodes = material.node_tree.nodes;nodes.clear()
    geometry = nodes.new("ShaderNodeNewGeometry")
    subtract = nodes.new("ShaderNodeVectorMath");subtract.operation = "SUBTRACT"
    divide = nodes.new("ShaderNodeVectorMath");divide.operation = "DIVIDE"
    bounds = metadata["terrain_bbox"];ox,oy,oz = metadata["origin"]
    subtract.inputs[1].default_value = (bounds[0]-ox,bounds[1]-oy,0)
    divide.inputs[1].default_value = (bounds[2]-bounds[0],bounds[3]-bounds[1],1)
    material.node_tree.links.new(geometry.outputs["Position"],subtract.inputs[0])
    material.node_tree.links.new(subtract.outputs["Vector"],divide.inputs[0])
    texture = nodes.new("ShaderNodeTexImage");texture.image = image
    texture.interpolation = "Linear";texture.extension = "EXTEND"
    material.node_tree.links.new(divide.outputs["Vector"],texture.inputs["Vector"])
    decode = nodes.new("ShaderNodeVectorMath");decode.operation = "MULTIPLY_ADD"
    decode.inputs[1].default_value = (2,2,2);decode.inputs[2].default_value = (-1,-1,-1)
    material.node_tree.links.new(texture.outputs["Color"],decode.inputs[0])
    normalise = nodes.new("ShaderNodeVectorMath");normalise.operation = "NORMALIZE"
    material.node_tree.links.new(decode.outputs["Vector"],normalise.inputs[0])
    dot = nodes.new("ShaderNodeVectorMath");dot.operation = "DOT_PRODUCT"
    material.node_tree.links.new(normalise.outputs["Vector"],dot.inputs[0])
    clamp = nodes.new("ShaderNodeMath");clamp.operation = "MAXIMUM";clamp.inputs[1].default_value = 0
    material.node_tree.links.new(dot.outputs["Value"],clamp.inputs[0])
    emission = nodes.new("ShaderNodeEmission")
    material.node_tree.links.new(clamp.outputs[0],emission.inputs["Color"])
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(emission.outputs[0],output.inputs["Surface"])
    terrain.data.materials.append(material)
    frame = metadata["render_frame_bbox"]
    camera_data = bpy.data.cameras.new("Full extent orthographic camera")
    camera = bpy.data.objects.new("Camera — north up",camera_data);scene.collection.objects.link(camera)
    camera_data.type = "ORTHO";camera_data.ortho_scale = frame[2]-frame[0]
    camera_data.clip_end = 30000
    camera.location = ((frame[0]+frame[2])/2-ox,(frame[1]+frame[3])/2-oy,10000)
    camera.rotation_euler = (0,0,0);scene.camera = camera
    scene["cartographic"] = json.dumps(metadata)
    for other in list(bpy.data.scenes):
        if other != scene:bpy.data.scenes.remove(other)
    print("Full-map geometry ready:",len(mesh.vertices),"vertices;",settings["resolution"],scene.cycles.device,flush=True)
    for angle in settings["lighting_azimuths_degrees"]:
        az=math.radians(angle);el=math.radians(settings["lighting_elevation_degrees"])
        dot.inputs[1].default_value = (math.sin(az)*math.cos(el),math.cos(az)*math.cos(el),math.sin(el))
        scene.render.filepath = str(directory/f"directional-{angle}.png")
        bpy.ops.render.render(write_still=True)
        print("Full-map pass complete:",angle,flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(directory/"lighting.blend"))
    audit = {"blender_version":bpy.app.version_string,"device":scene.cycles.device,
        "samples":scene.cycles.samples,"resolution":settings["resolution"],
        "vertices":len(mesh.vertices),"quads":len(mesh.polygons),
        "source_sha256":metadata["source_sha256"],
        "passes_sha256":{str(a):hashlib.sha256((directory/f"directional-{a}.png").read_bytes()).hexdigest()
                          for a in settings["lighting_azimuths_degrees"]}}
    (directory/"render.json").write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(audit,indent=2),flush=True)


if __name__ == "__main__":
    render_cartographic(sys.argv[sys.argv.index("--")+1])
