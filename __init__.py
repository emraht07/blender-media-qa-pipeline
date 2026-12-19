bl_info = {
    "name": "Media Pipeline QA & Exporter",
    "author": "Emrah Korkunc",
    "version": (0, 1, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > Media QA",
    "description": "Automated mesh/material QA checks and reproducible export logs for 3D pipelines.",
    "category": "Import-Export",
}

import json
import os
import time
import bmesh
import bpy


def audit_mesh_object(obj):
    issues = []
    if obj.type != "MESH" or obj.data is None:
        return issues

    # Scale check
    sx, sy, sz = obj.scale
    if any(abs(v - 1.0) > 1e-4 for v in (sx, sy, sz)):
        issues.append({
            "code": "UNAPPLIED_SCALE",
            "severity": "warning",
            "detail": f"Scale is ({sx:.3f}, {sy:.3f}, {sz:.3f}); expected (1, 1, 1).",
        })

    # Material slot check
    if len(obj.material_slots) == 0:
        issues.append({
            "code": "NO_MATERIAL",
            "severity": "warning",
            "detail": "Object has no material slots assigned.",
        })

    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # UV check
    if len(bm.loops.layers.uv) == 0:
        issues.append({
            "code": "MISSING_UV",
            "severity": "error",
            "detail": "Mesh has no UV map.",
        })

    # Non-manifold edges
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    if non_manifold > 0:
        issues.append({
            "code": "NON_MANIFOLD_EDGES",
            "severity": "error",
            "detail": f"{non_manifold} non-manifold edge(s) detected.",
        })

    # N-gons
    ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    if ngons > 0:
        issues.append({
            "code": "NGON_FACES",
            "severity": "info",
            "detail": f"{ngons} n-gon face(s) (>4 verts) detected.",
        })

    bm.free()
    return issues


class MEDIAQA_PG_Settings(bpy.types.PropertyGroup):
    report_path: bpy.props.StringProperty(
        name="Report Path",
        subtype="FILE_PATH",
        default="//media_qa_report.json",
    )
    export_dir: bpy.props.StringProperty(
        name="Export Dir",
        subtype="DIR_PATH",
        default="//exported_assets/",
    )
    export_format: bpy.props.EnumProperty(
        name="Format",
        items=[
            ("GLTF", "glTF 2.0 (.glb)", "Export binary glTF"),
            ("FBX", "FBX (.fbx)", "Export FBX"),
        ],
        default="GLTF",
    )
    dry_run: bpy.props.BoolProperty(
        name="Dry Run",
        description="Log actions without writing export files",
        default=True,
    )
    last_summary: bpy.props.StringProperty(
        name="Summary",
        default="No audit run yet.",
    )


class MEDIAQA_OT_RunAudit(bpy.types.Operator):
    bl_idname = "mediaqa.run_audit"
    bl_label = "Run QA Audit & Save JSON"

    def execute(self, context):
        settings = context.scene.mediaqa_settings
        targets = [o for o in context.selected_objects if o.type == "MESH"]
        if not targets:
            targets = [o for o in context.scene.objects if o.type == "MESH"]

        results = []
        total_errors = 0
        total_warnings = 0

        for obj in targets:
            issues = audit_mesh_object(obj)
            total_errors += sum(1 for i in issues if i["severity"] == "error")
            total_warnings += sum(1 for i in issues if i["severity"] == "warning")
            results.append({
                "object": obj.name,
                "poly_count": len(obj.data.polygons),
                "issue_count": len(issues),
                "issues": issues,
            })

        payload = {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "blender_version": bpy.app.version_string,
            "audited_objects": len(targets),
            "errors": total_errors,
            "warnings": total_warnings,
            "results": results,
        }

        out_path = bpy.path.abspath(settings.report_path)
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

        settings.last_summary = f"Objects: {len(targets)} | Err: {total_errors} | Warn: {total_warnings}"
        self.report({"INFO"}, f"QA saved: {out_path}")
        return {"FINISHED"}


class MEDIAQA_OT_BatchExport(bpy.types.Operator):
    bl_idname = "mediaqa.batch_export"
    bl_label = "Batch Export Selected"

    def execute(self, context):
        settings = context.scene.mediaqa_settings
        selected = [o for o in context.selected_objects if o.type == "MESH"]
        if not selected:
            self.report({"WARNING"}, "Select at least one mesh object.")
            return {"CANCELLED"}

        export_dir = bpy.path.abspath(settings.export_dir)
        os.makedirs(export_dir, exist_ok=True)

        exported = []
        for obj in selected:
            ext = ".glb" if settings.export_format == "GLTF" else ".fbx"
            filepath = os.path.join(export_dir, f"{obj.name}{ext}")
            if settings.dry_run:
                exported.append(filepath)
                continue

            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            context.view_layer.objects.active = obj

            if settings.export_format == "GLTF":
                bpy.ops.export_scene.gltf(
                    filepath=filepath,
                    use_selection=True,
                    export_format="GLB",
                )
            else:
                bpy.ops.export_scene.fbx(
                    filepath=filepath,
                    use_selection=True,
                )
            exported.append(filepath)

        mode = "DRY-RUN" if settings.dry_run else "EXPORTED"
        self.report({"INFO"}, f"{mode}: {len(exported)} asset(s)")
        return {"FINISHED"}


class MEDIAQA_PT_Panel(bpy.types.Panel):
    bl_label = "Media Pipeline QA"
    bl_idname = "MEDIAQA_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Media QA"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.mediaqa_settings

        layout.prop(settings, "report_path")
        layout.operator("mediaqa.run_audit", icon="CHECKMARK")
        layout.label(text=settings.last_summary)

        layout.separator()
        layout.prop(settings, "export_format")
        layout.prop(settings, "export_dir")
        layout.prop(settings, "dry_run")
        layout.operator("mediaqa.batch_export", icon="EXPORT")


CLASSES = (
    MEDIAQA_PG_Settings,
    MEDIAQA_OT_RunAudit,
    MEDIAQA_OT_BatchExport,
    MEDIAQA_PT_Panel,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.mediaqa_settings = bpy.props.PointerProperty(type=MEDIAQA_PG_Settings)


def unregister():
    del bpy.types.Scene.mediaqa_settings
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
