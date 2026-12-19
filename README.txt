# Media Pipeline QA & Exporter (Blender Add-on)

A reproducible Blender 4.x Python add-on for automated mesh quality checks, JSON audit reporting, and dry-run-safe batch exports. Built to support media engineering and AI benchmark/evaluation workflows.

## What It Checks & Does
- **Scale & Transform Audit:** Flags unapplied object scale outside `(1.0, 1.0, 1.0)`.
- **Topology & UV Checks:** Detects non-manifold edges, missing UV maps, and n-gon faces (`>4` vertices).
- **Material Hygiene:** Warns on meshes with empty material slots.
- **Structured Reporting:** Exports deterministic JSON reports (`media_qa_report.json`) including Blender version and UTC timestamp.
- **Batch Export + Dry-Run Mode:** Exports selected meshes to `.glb` (glTF 2.0) or `.fbx`, with a dry-run toggle to preview output paths without writing files.

## Installation (Blender GUI)
1. Download or clone this repository.
2. Zip the `blender-media-qa-pipeline` folder (or package `__init__.py` inside it).
3. Open Blender → **Edit > Preferences > Add-ons > Install...** → select the `.zip` file.
4. Enable **Import-Export: Media Pipeline QA & Exporter**.
5. Open **3D Viewport > Sidebar (`N`) > Media QA**.

## Headless / Reproducible CLI Run
```bash
blender --background scene.blend --python-expr "import bpy, addon_utils; addon_utils.enable('blender_media_qa_pipeline', default_set=False); bpy.ops.mediaqa.run_audit()"
