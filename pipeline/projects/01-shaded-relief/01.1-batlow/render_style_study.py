"""Blender --background --factory-startup --python render_style_study.py -- WORKDIR.

Render the generalised crop and shadow-free normal-based directional passes.
Only bpy, mathutils and the Python standard library are needed in Blender.
"""
from array import array
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def create_mesh(directory, metadata, detailed=False):
    filename = "detailed-heights.f32" if detailed else "heights.f32"
    checksum = metadata["detailed_heights_sha256"] if detailed else metadata["heights_sha256"]
    content = (directory / filename).read_bytes()
    assert hashlib.sha256(content).hexdigest() == checksum
    heights = array("f");heights.frombytes(content)
    if sys.byteorder != "little":
        heights.byteswap()
    rows = metadata["detailed_rows"] if detailed else metadata["rows"]
    columns = metadata["detailed_columns"] if detailed else metadata["columns"]
    assert len(heights) == rows * columns
    west, south, east, north = metadata["detailed_bbox"] if detailed else metadata["terrain_bbox"]
    ox, oy, oz = metadata["origin"]
    vertices, indices = array("f"), array("i")
    for row in range(rows):
        for col in range(columns):
            vertices.extend((west + col * (east - west) / (columns - 1) - ox,
                north - row * (north - south) / (rows - 1) - oy,
                heights[row * columns + col] - oz))
    for row in range(rows - 1):
        for col in range(columns - 1):
            i = row * columns + col
            indices.extend((i, i + columns, i + columns + 1, i + 1))
    count = (rows - 1) * (columns - 1)
    mesh = bpy.data.meshes.new("Native-grid terrain" if detailed else "Generalised terrain")
    mesh.vertices.add(rows * columns);mesh.vertices.foreach_set("co", vertices)
    mesh.loops.add(count * 4);mesh.loops.foreach_set("vertex_index", indices)
    mesh.polygons.add(count)
    mesh.polygons.foreach_set("loop_start", array("i", range(0, count * 4, 4)))
    mesh.polygons.foreach_set("loop_total", array("i", [4]) * count)
    mesh.polygons.foreach_set("use_smooth", [True] * count)
    mesh.update();assert not mesh.validate()
    return mesh


def render_style_study(working_directory, study_name="batlow-style-study"):
    assert Path(study_name).name == study_name
    directory = Path(working_directory) / "results" / study_name
    metadata = json.loads((directory / "study.json").read_text(encoding="utf-8"))
    cfg = metadata["config"]
    settings = cfg["style_study"]
    names = ["B-generalised.png", "generalised.blend", "directional.blend", "render.json"]
    names += [f"directional-{az}.png" for az in settings["lighting_azimuths_degrees"]]
    detailed = settings.get("baseline_mode", "existing") == "render"
    if detailed:
        names += ["A-current.png", "detailed.blend"]
    for name in names:
        if (directory / name).exists():
            raise FileExistsError(directory / name)
    scene = bpy.data.scenes.new(cfg["project"].get("title", "Batlow") + " — style study")
    bpy.context.window.scene = scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.cycles.device = "CPU"
    try:
        preferences = bpy.context.preferences.addons["cycles"].preferences
        preferences.compute_device_type = "OPTIX"
        preferences.refresh_devices()
        if any(d.type == "OPTIX" for d in preferences.devices):
            for device in preferences.devices:
                device.use = device.type == "OPTIX"
            scene.cycles.device = "GPU"
    except (TypeError, RuntimeError):
        pass
    scene.render.resolution_x, scene.render.resolution_y = settings["resolution"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    world = bpy.data.worlds.new("Reference world fill")
    world.use_nodes = True
    background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    background.inputs["Color"].default_value = (1, 1, 1, 1)
    background.inputs["Strength"].default_value = 0.25
    scene.world = world

    ox, oy, oz = metadata["origin"]
    mesh = create_mesh(directory, metadata, detailed=detailed)
    terrain = bpy.data.objects.new("Detailed terrain" if detailed else "Generalised terrain", mesh)
    scene.collection.objects.link(terrain)
    terrain.scale.z = cfg["vertical"]["exaggeration"]
    material = bpy.data.materials.new("Reference neutral relief")
    material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (0.65, 0.65, 0.65, 1)
    shader.inputs["Roughness"].default_value = 1
    terrain.data.materials.append(material)
    sun_data = bpy.data.lights.new("Reference north-west sun", "SUN")
    sun_data.energy = 3
    sun_data.angle = math.radians(0.5)
    sun = bpy.data.objects.new("Sun", sun_data)
    scene.collection.objects.link(sun)
    az, el = math.radians(315), math.radians(30)
    direction = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    sun.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    frame = metadata["render_frame_bbox"]
    camera_data = bpy.data.cameras.new("3 km north-up orthographic camera")
    camera = bpy.data.objects.new("Camera", camera_data)
    scene.collection.objects.link(camera)
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = frame[2] - frame[0]
    camera_data.clip_end = 30000
    camera.location = ((frame[0] + frame[2]) / 2 - ox, (frame[1] + frame[3]) / 2 - oy, 10000)
    camera.rotation_euler = (0, 0, 0)
    scene.camera = camera
    scene["style_study"] = json.dumps(metadata)
    for other in list(bpy.data.scenes):
        if other != scene:
            bpy.data.scenes.remove(other)
    detailed_counts = None
    if detailed:
        detailed_counts = [len(mesh.vertices), len(mesh.polygons)]
        scene.render.filepath = str(directory / "A-current.png")
        bpy.ops.wm.save_as_mainfile(filepath=str(directory / "detailed.blend"))
        bpy.ops.render.render(write_still=True)
        replacement = create_mesh(directory, metadata)
        replacement.materials.append(material)
        terrain.data = replacement
        terrain.name = "Generalised terrain"
        bpy.data.meshes.remove(mesh)
        mesh = replacement
        print("Native-resolution baseline rendered", flush=True)
    scene.render.filepath = str(directory / "B-generalised.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(directory / "generalised.blend"))
    bpy.ops.render.render(write_still=True)
    print("Generalised render complete", flush=True)

    # Encode Lambertian slope illumination in emission so cast shadows, reflections,
    # world light and ambient occlusion cannot obscure the cartographic slope tones.
    nodes = material.node_tree.nodes
    nodes.clear()
    geometry = nodes.new("ShaderNodeNewGeometry")
    dot = nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    material.node_tree.links.new(geometry.outputs["Normal"], dot.inputs[0])
    clamp = nodes.new("ShaderNodeMath")
    clamp.operation = "MAXIMUM"
    clamp.inputs[1].default_value = 0
    material.node_tree.links.new(dot.outputs["Value"], clamp.inputs[0])
    emission = nodes.new("ShaderNodeEmission")
    material.node_tree.links.new(clamp.outputs[0], emission.inputs["Color"])
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(emission.outputs[0], output.inputs["Surface"])
    for azimuth in settings["lighting_azimuths_degrees"]:
        az = math.radians(azimuth)
        el = math.radians(settings["lighting_elevation_degrees"])
        dot.inputs[1].default_value = (math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))
        scene.render.filepath = str(directory / f"directional-{azimuth}.png")
        bpy.ops.render.render(write_still=True)
        print("Directional pass complete:", azimuth, flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(directory / "directional.blend"))
    audit = {"blender_version": bpy.app.version_string, "device": scene.cycles.device,
        "samples": scene.cycles.samples, "resolution": settings["resolution"],
        "vertices": len(mesh.vertices), "quads": len(mesh.polygons),
        "detailed_geometry_counts": detailed_counts,
        "crop_bbox": frame, "vertical_exaggeration": terrain.scale.z,
        "source_terrain_sha256": metadata["source_terrain_sha256"],
        "output_sha256": {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
                          for name in names if name.endswith(".png")}}
    (directory / "render.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2), flush=True)


if __name__ == "__main__":
    arguments = sys.argv[sys.argv.index("--") + 1:]
    render_style_study(arguments[0], arguments[1] if len(arguments) > 1 else "batlow-style-study")
