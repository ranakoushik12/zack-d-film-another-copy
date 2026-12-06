import ast
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from animation.animation_presets import ALL_PRESETS, CAMERA_PRESETS, CHARACTER_PRESETS, evaluate_camera_transform, evaluate_character_pose
from animation.blender_scene_generator import build_scene_in_bpy, generate_blender_script_file
from blender_scene_builder import build_acceptance_test_scene, write_blender_runner_script
from scripts.scene_breakdown import build_scene_breakdown
from scripts.script_writer import generate_script
from scripts.storyboard_generator import generate_storyboard
from studio_core.config_loader import get_studio_root, load_render_config, load_yaml_file, parse_yaml_text


class _MockObj:
    def __init__(self, name: str, data=None, obj_type: str = "MESH"):
        self.name = name
        self.type = obj_type
        self.data = data or SimpleNamespace(
            materials=[],
            polygons=[],
            vertices=[],
            shape_keys=None,
            lens=42.0,
            sensor_fit="VERTICAL",
            clip_start=0.1,
            clip_end=200.0,
            dof=SimpleNamespace(use_dof=False, focus_object=None, aperture_fstop=2.8),
            keyframe_insert=lambda data_path, frame: None,
        )
        self.location = (0.0, 0.0, 0.0)
        self.scale = (1.0, 1.0, 1.0)
        self.rotation_euler = (0.0, 0.0, 0.0)
        self.parent = None
        self.parent_type = "OBJECT"
        self.parent_bone = ""
        self.users_collection = []
        self.keyframes = []
        self.constraints = _MockConstraints()
        self.modifiers = SimpleNamespace(new=lambda name, type: SimpleNamespace(name=name, type=type, levels=1, render_levels=1, object=None))
        self.vertex_groups = SimpleNamespace(new=lambda name: SimpleNamespace(name=name, add=lambda idx, w, mode: None))
        self.pose = SimpleNamespace(bones={})

    def keyframe_insert(self, data_path: str, frame: int):
        self.keyframes.append((data_path, frame))


class _MockConstraints:
    def new(self, type: str):
        return SimpleNamespace(type=type, target=None, track_axis="", up_axis="")


class _MockCollection:
    def __init__(self, name: str):
        self.name = name
        self.objects = _MockCollectionObjects(self)
        self.children = _MockCollectionChildren()


class _MockCollectionObjects(list):
    def __init__(self, parent_col):
        super().__init__()
        self.parent_col = parent_col

    def link(self, obj):
        self.append(obj)
        obj.users_collection.append(self.parent_col)

    def unlink(self, obj):
        if obj in self:
            self.remove(obj)


class _MockCollectionChildren(list):
    def link(self, col):
        self.append(col)


class _MockData:
    def __init__(self, scene):
        self._scene = scene
        self.collections = SimpleNamespace(new=lambda name: _MockCollection(name))
        self.materials = SimpleNamespace(new=self._new_mat, get=lambda name: None)
        self.objects = SimpleNamespace(new=self._new_obj, remove=self._remove_obj)
        self.cameras = SimpleNamespace(
            new=lambda name: SimpleNamespace(
                name=name,
                lens=42.0,
                sensor_fit="VERTICAL",
                clip_start=0.1,
                clip_end=200.0,
                dof=SimpleNamespace(use_dof=False, focus_object=None, aperture_fstop=2.8),
                keyframe_insert=lambda data_path, frame: None,
            )
        )
        self.lights = SimpleNamespace(new=lambda name, type: SimpleNamespace(name=name, type=type, energy=100.0, color=(1, 1, 1), size=1.0))
        self.armatures = SimpleNamespace(new=lambda name: SimpleNamespace(name=name, edit_bones=None))
        self.worlds = SimpleNamespace(new=lambda name: SimpleNamespace(name=name, use_nodes=True, node_tree=SimpleNamespace(nodes={"Background": SimpleNamespace(inputs={"Color": SimpleNamespace(default_value=None), "Strength": SimpleNamespace(default_value=0.5)})})))

    def _new_mat(self, name: str):
        inputs = {
            k: SimpleNamespace(default_value=None)
            for k in ("Base Color", "Roughness", "Metallic", "Subsurface Weight", "Subsurface Radius", "Specular IOR Level", "Coat Weight", "IOR", "Transmission Weight", "Emission Color", "Emission Strength")
        }
        bsdf = SimpleNamespace(inputs=inputs)
        return SimpleNamespace(name=name, use_nodes=True, node_tree=SimpleNamespace(nodes={"Principled BSDF": bsdf}))

    def _new_obj(self, name: str, object_data=None):
        return _MockObj(name, object_data)

    def _remove_obj(self, obj, do_unlink=True):
        if obj in self._scene.objects:
            self._scene.objects.remove(obj)


class _MockBpy:
    def __init__(self):
        root_col = _MockCollection("SceneCollection")
        scene = SimpleNamespace(
            collection=root_col,
            objects=[],
            camera=None,
            world=None,
            use_nodes=False,
            node_tree=None,
            frame_start=1,
            frame_end=90,
            view_settings=SimpleNamespace(view_transform="AgX", look="Medium High Contrast", exposure=0.15),
            render=SimpleNamespace(
                resolution_x=1080,
                resolution_y=1920,
                resolution_percentage=100,
                fps=30,
                engine="CYCLES",
                filepath="",
                threads_mode="AUTO",
                threads=4,
                image_settings=SimpleNamespace(file_format="FFMPEG"),
                ffmpeg=SimpleNamespace(format="MPEG4", codec="H264", constant_rate_factor="HIGH"),
            ),
            eevee=SimpleNamespace(taa_render_samples=32),
            cycles=SimpleNamespace(samples=32, use_denoising=True, device="CPU"),
        )
        self.context = SimpleNamespace(scene=scene, active_object=None, view_layer=SimpleNamespace(objects=SimpleNamespace(active=None)))
        self.data = _MockData(scene)

        def spawn(prim_name: str, **kwargs):
            obj = _MockObj(prim_name)
            obj.location = kwargs.get("location", (0.0, 0.0, 0.0))
            scene.collection.objects.link(obj)
            scene.objects.append(obj)
            self.context.active_object = obj

        self.ops = SimpleNamespace(
            mesh=SimpleNamespace(
                primitive_plane_add=lambda **kw: spawn("Plane", **kw),
                primitive_cube_add=lambda **kw: spawn("Cube", **kw),
                primitive_cylinder_add=lambda **kw: spawn("Cylinder", **kw),
                primitive_uv_sphere_add=lambda **kw: spawn("Sphere", **kw),
                primitive_ico_sphere_add=lambda **kw: spawn("IcoSphere", **kw),
                primitive_torus_add=lambda **kw: spawn("Torus", **kw),
            )
        )


class TestAnimationAndYaml(unittest.TestCase):
    def test_yaml_configs_and_github_workflow_parse_cleanly(self) -> None:
        root = get_studio_root()
        for rel in ("config.yaml", "render.yml", ".github/workflows/render.yml"):
            text = (root / rel).read_text(encoding="utf-8")
            parsed_fallback = parse_yaml_text(text, force_fallback=True)
            self.assertIsInstance(parsed_fallback, dict)
            self.assertGreater(len(parsed_fallback), 0)
            parsed = load_yaml_file(root / rel)
            self.assertIsInstance(parsed, dict)

        render_cfg = load_render_config(root)
        self.assertEqual(render_cfg["render_device"]["production_backend"], "blender")
        self.assertEqual(render_cfg["render_device"]["preview_backend"], "software_3d")

        wf = load_yaml_file(root / ".github/workflows/render.yml")
        self.assertIn("jobs", wf)
        self.assertIn("validate-and-test", wf["jobs"])
        self.assertIn("blender-acceptance-render", wf["jobs"])

    def test_kaggle_notebook_is_valid_nbformat(self) -> None:
        root = get_studio_root()
        nb = json.loads((root / "kaggle_renderer.ipynb").read_text(encoding="utf-8"))
        self.assertEqual(nb["nbformat"], 4)
        joined_src = "\n".join("".join(c["source"]) for c in nb["cells"])
        self.assertIn("render_blender.py", joined_src)
        self.assertIn("/kaggle/working", joined_src)
        self.assertIn("nvidia-smi", joined_src)

    def test_all_12_animation_presets_evaluate(self) -> None:
        self.assertEqual(len(ALL_PRESETS), 12)
        for p in CHARACTER_PRESETS:
            pose = evaluate_character_pose(p, 0.5)
            self.assertIn("root_offset", pose)
            self.assertIn("arm_r_pitch", pose)
        for p in CAMERA_PRESETS:
            cam = evaluate_camera_transform(p, [0.0, -4.0, 1.5], [0.0, 0.0, 1.3], 0.5)
            self.assertEqual(len(cam["position"]), 3)
            self.assertEqual(len(cam["target"]), 3)

    def test_blender_scene_builder_and_acceptance_test_script(self) -> None:
        script = generate_script("The Solid Metal Spoon That Melts in Warm Tea", 35).to_dict()
        sb = generate_storyboard(script)
        breakdown = build_scene_breakdown(sb)
        scene_spec = breakdown["scenes"][0]

        mock_bpy = _MockBpy()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            out_vid = tmp_dir / "scene_01.mp4"
            summary = build_scene_in_bpy(mock_bpy, scene_spec, out_vid)
            self.assertEqual(summary["scene_number"], 1)
            self.assertEqual(mock_bpy.context.scene.render.resolution_x, 1080)
            self.assertEqual(mock_bpy.context.scene.render.resolution_y, 1920)
            self.assertGreaterEqual(summary["environment_objects"], 15)

            py_out = tmp_dir / "scene_01_blender.py"
            generate_blender_script_file(scene_spec, py_out, out_vid)
            ast.parse(py_out.read_text(encoding="utf-8"))

            acc_bpy = _MockBpy()
            acc_mp4 = tmp_dir / "acceptance_10s.mp4"
            acc_summary = build_acceptance_test_scene(acc_bpy, acc_mp4)
            self.assertEqual(acc_bpy.context.scene.frame_end, 300)
            self.assertEqual(acc_summary["camera_shots"], 3)
            self.assertEqual(len(acc_summary["animation_beats"]), 3)

            acc_py = tmp_dir / "acceptance_test_scene.py"
            write_blender_runner_script("acceptance_test", acc_py, acc_mp4)
            ast.parse(acc_py.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
