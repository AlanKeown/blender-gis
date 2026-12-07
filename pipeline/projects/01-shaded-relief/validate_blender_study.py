"""Blender --background --factory-startup --python validate_blender_study.py -- WORKDIR STUDY.

Reopen each saved scene and check the baked geometry, camera, units and source metadata.
"""
import json
from pathlib import Path
import sys

import bpy


def validate_blender_study(working_directory, study_name):
    root = Path(working_directory) / "results" / study_name
    path = root / "scene-validation.json"
    if path.exists():
        raise FileExistsError(path)
    metadata = json.loads((root / "study.json").read_text(encoding="utf-8"))
    cfg = metadata["config"]
    rows = []
    for name in ["detailed", "generalised", "directional"]:
        bpy.ops.wm.open_mainfile(filepath=str(root / (name + ".blend")))
        scene = bpy.context.scene
        assert len(scene.objects) == 3
        mesh = next(o for o in scene.objects if o.type == "MESH")
        shape = ([metadata["detailed_rows"], metadata["detailed_columns"]] if name == "detailed"
                 else [metadata["rows"], metadata["columns"]])
        assert len(mesh.data.vertices) == shape[0] * shape[1]
        assert len(mesh.data.polygons) == (shape[0] - 1) * (shape[1] - 1)
        assert abs(mesh.scale.z - cfg["vertical"]["exaggeration"]) < 1e-6
        bbox = cfg["style_study"]["crop_bbox"]
        assert scene.camera.data.type == "ORTHO"
        assert scene.camera.data.ortho_scale == bbox[2] - bbox[0]
        assert all(abs(v) < 1e-8 for v in scene.camera.rotation_euler)
        assert [scene.render.resolution_x, scene.render.resolution_y] == cfg["style_study"]["resolution"]
        assert scene.unit_settings.scale_length == 1
        embedded = json.loads(scene["style_study"])
        assert embedded["origin"] == cfg["blender"]["origin"]
        assert embedded["source_terrain_sha256"] == metadata["source_terrain_sha256"]
        assert not any(i.source == "FILE" and not i.packed_file for i in bpy.data.images)
        if name == "directional":
            material = mesh.data.materials[0]
            assert any(n.type == "EMISSION" for n in material.node_tree.nodes)
        rows.append({"scene": name + ".blend", "vertices": len(mesh.data.vertices),
                     "quads": len(mesh.data.polygons), "ortho_scale_m": scene.camera.data.ortho_scale,
                     "vertical_exaggeration": mesh.scale.z, "self_contained": True})
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print("SCENES_VALIDATED:" + json.dumps(rows), flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    validate_blender_study(args[0], args[1])
