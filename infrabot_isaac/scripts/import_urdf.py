#!/usr/bin/env python3
"""Run with Isaac Sim 6.2 python.sh; create a metre-scale scene and referenced robot asset."""
import argparse
import traceback
import os
from pathlib import Path

from isaac_version import require_isaac62


def main():
    require_isaac62()
    import yaml

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--description', type=Path, required=True, help='infrabot_description share directory')
    parser.add_argument('--params', type=Path, required=True, help='config/import_params.yaml')
    parser.add_argument('--output', type=Path, required=True, help='assets/infrabot_h7c.usd')
    args = parser.parse_args()
    share = args.description.resolve()
    urdf = share/'urdf/infrabot_h7c.urdf'
    options = yaml.safe_load(args.params.read_text())
    if not urdf.is_file() or not (share/'meshes').is_dir():
        parser.error('Expected the installed URDF and meshes in --description')
    output = args.output.resolve()
    if output.exists():
        parser.error('Choose a new scene path or move the previous export first')
    output.parent.mkdir(parents=True, exist_ok=True)
    from isaacsim import SimulationApp
    app = SimulationApp({'headless': True, 'width': 640, 'height': 360, 'multi_gpu': False, 'disable_viewport_updates': True,
                         'renderer': 'MinimalRendering', 'minimal_shading_mode': 4})
    try:
        from isaacsim.core.experimental.utils import app as app_utils, stage as stage_utils
        for extension in ('omni.scene.optimizer.core', 'isaacsim.robot.schema', 'isaacsim.asset.importer.urdf'):
            app_utils.enable_extension(extension)
        app.update()
        from isaacsim.asset.importer.urdf.impl import URDFImporter, URDFImporterConfig
        from pxr import Usd, UsdGeom, UsdPhysics
        stage_utils.create_new_stage()
        stage_utils.set_stage_units(meters_per_unit=1.0)
        cfg = URDFImporterConfig(urdf_path=str(urdf), usd_path=str(output.parent/'imported'),
                                 ros_package_paths=[{'name': 'infrabot_description', 'path': str(share)}],
                                 **options)
        imported = URDFImporter(cfg).import_urdf()
        if not imported:
            raise RuntimeError('URDF import failed')
        imported_stage = Usd.Stage.Open(str(imported))
        if not imported_stage or UsdGeom.GetStageMetersPerUnit(imported_stage) != 1.0:
            raise RuntimeError('Expected a metre-scale imported robot')
        scene = Usd.Stage.CreateNew(str(output))
        scene.SetTimeCodesPerSecond(imported_stage.GetTimeCodesPerSecond())
        scene.SetStartTimeCode(imported_stage.GetStartTimeCode())
        scene.SetEndTimeCode(imported_stage.GetEndTimeCode())
        UsdGeom.SetStageMetersPerUnit(scene, 1.0)
        UsdGeom.SetStageUpAxis(scene, UsdGeom.Tokens.z)
        world = UsdGeom.Xform.Define(scene, '/World').GetPrim()
        scene.SetDefaultPrim(world)
        arm = UsdGeom.Xform.Define(scene, '/World/H7C').GetPrim()
        arm.GetReferences().AddReference(os.path.relpath(imported, output.parent))
        variants = arm.GetVariantSets().GetVariantSet('Physics')
        if 'physx' not in variants.GetVariantNames() or not variants.SetVariantSelection('physx'):
            raise RuntimeError('Missing PhysX variant in imported robot')
        roots = [p for p in scene.Traverse() if p.HasAPI(UsdPhysics.ArticulationRootAPI)]
        joints = {p.GetName() for p in scene.Traverse() if p.IsA(UsdPhysics.RevoluteJoint)}
        if len(roots) != 1 or joints != {f'Joint_{i}' for i in range(1, 8)}:
            raise RuntimeError(f'Unexpected articulation roots {roots} or joints {joints}')
        scene.GetRootLayer().Save()
        print(f"USD: {output}; revolute joints: {sorted(joints)}; articulation root: {roots[0].GetPath()}; "
              f"metersPerUnit: {UsdGeom.GetStageMetersPerUnit(scene)}", flush=True)
    except Exception:
        traceback.print_exc()
        app.close(exit_code=1)
        raise
    else:
        app.close()


if __name__ == '__main__':
    main()
