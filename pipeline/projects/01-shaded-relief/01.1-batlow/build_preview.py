"""blender --background --factory-startup --python build_preview.py -- WORKDIR

Creates a separate Batlow scene and Cycles preview, using only bpy and stdlib.
Run prepare_preview_mesh.py in QGIS first. Refuses to overwrite scene or results.
"""
from array import array
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def build_preview(working_directory, print_mode=False):
    directory = Path(working_directory)
    mesh_dir = directory / "derived" / "blender-10km-2m" / ("print-mesh-4m" if print_mode else "preview-mesh-10m")
    metadata = json.loads((mesh_dir / "mesh.json").read_text(encoding="utf-8"))
    cfg = metadata["config"]
    stem = "batlow-10km-2m-print" if print_mode else "batlow-10km-2m-preview"
    scene_path = directory / (stem + ".blend")
    image_path = directory / "results" / (stem + ".png")
    audit_path = directory / "results" / (stem + ".json")
    sidecar = scene_path.with_suffix(".georef.json")
    for path in (scene_path, image_path, audit_path, sidecar):
        if path.exists():
            raise FileExistsError(path)
    scene = bpy.data.scenes.new("Batlow 10 km — print" if print_mode else "Batlow 10 km — 2 m DEM / 10 m preview mesh")
    bpy.context.window.scene = scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = cfg["blender"]["unit_scale"]
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = cfg["print"]["samples"] if print_mode else 32
    if print_mode:
        preferences = bpy.context.preferences.addons["cycles"].preferences
        try:
            preferences.compute_device_type = "OPTIX"
            preferences.refresh_devices()
            devices = [d for d in preferences.devices if d.type == "OPTIX"]
            if devices:
                for device in preferences.devices:
                    device.use = device.type == "OPTIX"
                scene.cycles.device = "GPU"
        except (TypeError, RuntimeError):
            scene.cycles.device = "CPU"
    scene.cycles.use_denoising = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 16
    resolution = cfg["print"]["resolution"] if print_mode else cfg["render"]["preview_resolution"]
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    formats = {item.identifier for item in scene.render.image_settings.bl_rna.properties["file_format"].enum_items}
    assert "PNG" in formats
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    scene.render.filepath = str(image_path)
    transforms = {item.identifier for item in scene.view_settings.bl_rna.properties["view_transform"].enum_items}
    if "Standard" in transforms:
        scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1

    heights_bytes = (mesh_dir / "heights.f32").read_bytes()
    assert hashlib.sha256(heights_bytes).hexdigest() == metadata["heights_sha256"]
    heights = array("f")
    heights.frombytes(heights_bytes)
    if sys.byteorder != "little":
        heights.byteswap()
    rows, columns = metadata["rows"], metadata["columns"]
    assert len(heights) == rows * columns
    west, south, east, north = metadata["terrain_bbox"]
    ox, oy, oz = metadata["origin"]
    vertices = array("f")
    for row in range(rows):
        y = north - row * (north - south) / (rows - 1) - oy
        for col in range(columns):
            vertices.extend((west + col * (east - west) / (columns - 1) - ox,
                             y, heights[row * columns + col] - oz))
    # Counter-clockwise faces, with normals pointing upwards.
    indices = array("i")
    for row in range(rows - 1):
        for col in range(columns - 1):
            i = row * columns + col
            indices.extend((i, i + columns, i + columns + 1, i + 1))
    faces = (rows - 1) * (columns - 1)
    print("Building terrain mesh", rows, columns, flush=True)
    mesh = bpy.data.meshes.new("Batlow 4 m print grid" if print_mode else "Batlow 10 m preview grid")
    mesh.vertices.add(rows * columns)
    mesh.vertices.foreach_set("co", vertices)
    mesh.loops.add(faces * 4)
    mesh.loops.foreach_set("vertex_index", indices)
    mesh.polygons.add(faces)
    mesh.polygons.foreach_set("loop_start", array("i", range(0, faces * 4, 4)))
    mesh.polygons.foreach_set("loop_total", array("i", [4]) * faces)
    mesh.polygons.foreach_set("use_smooth", [True] * faces)
    mesh.update()
    assert not mesh.validate()
    del vertices, indices, heights, heights_bytes
    terrain = bpy.data.objects.new("Batlow terrain — 1.5x vertical exaggeration", mesh)
    scene.collection.objects.link(terrain)
    terrain.scale.z = cfg["vertical"]["exaggeration"]
    terrain["source_dem_resolution_m"] = 2
    terrain["mesh_spacing_m"] = metadata["spacing_m"]
    material = bpy.data.materials.new("Neutral cartographic relief")
    material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (0.65, 0.65, 0.65, 1)
    shader.inputs["Roughness"].default_value = 1
    if print_mode:
        detail_path = mesh_dir / "residual-2m.png"
        assert hashlib.sha256(detail_path.read_bytes()).hexdigest() == metadata["residual_sha256"]
        image = bpy.data.images.load(str(detail_path), check_existing=False)
        image.colorspace_settings.name = "Non-Color"
        image.pack()
        coordinates = material.node_tree.nodes.new("ShaderNodeTexCoord")
        texture = material.node_tree.nodes.new("ShaderNodeTexImage")
        texture.image = image
        texture.interpolation = "Linear"
        texture.extension = "EXTEND"
        bump = material.node_tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 1
        lo, hi = metadata["residual_range_m"]
        bump.inputs["Distance"].default_value = (hi - lo) * cfg["vertical"]["exaggeration"]
        material.node_tree.links.new(coordinates.outputs["Generated"], texture.inputs["Vector"])
        material.node_tree.links.new(texture.outputs["Color"], bump.inputs["Height"])
        material.node_tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    terrain.data.materials.append(material)

    world = bpy.data.worlds.new("Soft fill")
    world.use_nodes = True
    background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    background.inputs["Color"].default_value = (1, 1, 1, 1)
    background.inputs["Strength"].default_value = 0.25
    scene.world = world
    sun_data = bpy.data.lights.new("North-west sun", "SUN")
    sun_data.energy = 3
    sun_data.angle = math.radians(0.5)
    sun = bpy.data.objects.new("Sun — azimuth 315 / elevation 30", sun_data)
    scene.collection.objects.link(sun)
    az = math.radians(cfg["render"]["sun_azimuth_degrees"])
    el = math.radians(cfg["render"]["sun_elevation_degrees"])
    to_sun = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    sun.rotation_euler = (-to_sun).to_track_quat("-Z", "Y").to_euler()

    frame = metadata["render_frame_bbox"]
    camera_data = bpy.data.cameras.new("Orthographic 10 km map")
    camera = bpy.data.objects.new("Camera — north up", camera_data)
    scene.collection.objects.link(camera)
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = frame[2] - frame[0]
    camera_data.clip_end = 30000
    camera.location = ((frame[0] + frame[2]) / 2 - ox, (frame[1] + frame[3]) / 2 - oy, 10000)
    camera.rotation_euler = (0, 0, 0)
    scene.camera = camera
    georef = {
        "crs": cfg["aoi"]["crs"], "origin": metadata["origin"],
        "vertical_datum": cfg["vertical"]["datum"],
        "vertical_exaggeration": cfg["vertical"]["exaggeration"],
        "render_frame_bbox": frame, "terrain_bbox": metadata["terrain_bbox"],
        "source_dem_resolution_m": 2, "mesh_spacing_m": metadata["spacing_m"],
        "coordinate_rule": "unexaggerated local XYZ = projected XYZ - origin; object scale Z applies exaggeration",
    }
    scene["georeferencing"] = json.dumps(georef)
    scene["limitations"] = metadata.get("limitations", "10 m preview mesh from 2 m DEM; no northern padding; not final print output")
    # Save a clean file containing only this generated scene.
    for other in list(bpy.data.scenes):
        if other != scene:
            bpy.data.scenes.remove(other)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.clip_end = 30000
    bpy.ops.wm.save_as_mainfile(filepath=str(scene_path))
    print("Scene saved; rendering", resolution, "with", scene.cycles.device, flush=True)
    sidecar.write_text(json.dumps(georef, indent=2) + "\n", encoding="utf-8")
    bpy.ops.render.render(write_still=True)
    report = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "blender_version": bpy.app.version_string, "scene": scene_path.name,
        "render": image_path.name, "engine": scene.render.engine,
        "samples": scene.cycles.samples, "resolution": list(resolution),
        "device": scene.cycles.device,
        "vertices": len(mesh.vertices), "quads": faces,
        "source_terrain_sha256": metadata["source_terrain_sha256"],
        "georeferencing": georef,
        "render_sha256": hashlib.sha256(image_path.read_bytes()).hexdigest(),
        "print_settings": cfg.get("print") if print_mode else None,
    }
    audit_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    build_preview(sys.argv[sys.argv.index("--") + 1])
