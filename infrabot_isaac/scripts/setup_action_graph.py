#!/usr/bin/env python3
"""Play the H7C scene with the official in-process controller manager."""
import argparse
import math
import time
import traceback
from pathlib import Path

from isaac_version import require_isaac62


def main():
    require_isaac62()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scene', type=Path, required=True)
    parser.add_argument('--controllers', type=Path, required=True)
    parser.add_argument('--headless', action='store_true')
    parser.add_argument('--measure', action='store_true', help='Check peak base drift over five simulation seconds')
    parser.add_argument('--stats', action='store_true', help='Log Kit update rate and real-time factor during Play')
    args = parser.parse_args()
    if not args.scene.is_file() or not args.controllers.is_file():
        parser.error('Provide the imported H7C scene and generated controller YAML')

    from isaacsim import SimulationApp
    app = SimulationApp({'headless': args.headless, 'width': 640, 'height': 360, 'multi_gpu': False, 'disable_viewport_updates': args.headless,
                         'renderer': 'MinimalRendering', 'minimal_shading_mode': 4 if args.headless else 3})
    try:
        import omni.graph.core as og
        import omni.usd
        import usdrt.Sdf
        from isaacsim.core.experimental.utils import app as app_utils
        from isaacsim.core.simulation_manager import SimulationManager
        from pxr import Usd, UsdGeom, UsdPhysics

        if not args.measure:
            for extension in ('isaacsim.ros2.core', 'isaacsim.ros2.bridge', 'isaacsim.ros2.control'):
                app_utils.enable_extension(extension)
        app.update()
        ctx = omni.usd.get_context()
        if not ctx.open_stage(str(args.scene.resolve())):
            raise RuntimeError('Could not open H7C scene')
        stage = ctx.get_stage()
        if UsdGeom.GetStageMetersPerUnit(stage) != 1.0:
            raise ValueError('Re-import the scene with metre units')
        robot = stage.GetPrimAtPath('/World/H7C')
        roots = [p for p in Usd.PrimRange(robot) if p.HasAPI(UsdPhysics.ArticulationRootAPI)] if robot else []
        if len(roots) != 1:
            raise ValueError('Expected exactly one H7C articulation')
        app.reset_render_settings()
        if not args.measure:
            keys = og.Controller.Keys
            og.Controller.edit({'graph_path': '/ROS2ControlGraph', 'evaluator_name': 'execution'}, {
                keys.CREATE_NODES: [
                    ('Tick', 'omni.graph.action.OnPlaybackTick'),
                    ('Time', 'isaacsim.core.nodes.IsaacReadSimulationTime'),
                    ('Clock', 'isaacsim.ros2.bridge.ROS2PublishClock'),
                    ('Manager', 'isaacsim.ros2.control.ROS2ControlManager')],
                keys.CONNECT: [('Tick.outputs:tick', 'Clock.inputs:execIn'),
                               ('Time.outputs:simulationTime', 'Clock.inputs:timeStamp'),
                               ('Tick.outputs:tick', 'Manager.inputs:execIn')],
                keys.SET_VALUES: [('Manager.inputs:targetPrim', [usdrt.Sdf.Path(str(robot.GetPath()))]),
                                  ('Manager.inputs:controllerConfig', str(args.controllers.resolve())),
                                  ('Manager.inputs:namespace', ''),
                                  ('Manager.inputs:publishRobotDescription', True),
                                  ('Manager.inputs:useSimTime', True)]})
        SimulationManager.setup_simulation(dt=0.001, device='cpu')
        if args.measure:
            from isaacsim.core.experimental.prims import RigidPrim
            bases = [p for p in Usd.PrimRange(robot) if p.GetName() == 'base_link' and p.HasAPI(UsdPhysics.RigidBodyAPI)]
            if len(bases) != 1:
                raise RuntimeError('Cannot locate the base_link rigid body')
            base = RigidPrim(str(bases[0].GetPath()))
            start = base.get_world_poses()[0].numpy()[0].copy()
        app_utils.play()
        try:
            if args.measure:
                t0 = time.monotonic()
                sim0 = SimulationManager.get_simulation_time()
                frames = 0
                drift = 0.
                while SimulationManager.get_simulation_time() - sim0 < 5.0:
                    if time.monotonic() - t0 > 120 or not app.is_running():
                        raise RuntimeError('Could not observe five simulated seconds')
                    app.update()
                    frames += 1
                    displacement = math.dist(start, base.get_world_poses()[0].numpy()[0])
                    if not math.isfinite(displacement):
                        raise RuntimeError('Invalid base pose during measurement')
                    drift = max(drift, displacement)
                elapsed = time.monotonic() - t0
                print(f'Base peak drift {1000 * drift:.4f} mm; Kit updates {frames / elapsed:.1f}/s; '
                      f'real time factor {(SimulationManager.get_simulation_time() - sim0) / elapsed:.3f}', flush=True)
                if drift >= 0.0001:
                    raise RuntimeError('Base drift exceeded the fixed-base acceptance threshold')
            else:
                window_start = time.monotonic()
                sim_start = SimulationManager.get_simulation_time()
                frames = 0
                while app.is_running():
                    app.update()
                    if args.stats:
                        frames += 1
                        elapsed = time.monotonic() - window_start
                        if elapsed >= 5.0:
                            sim_now = SimulationManager.get_simulation_time()
                            print(f'Kit updates {frames / elapsed:.1f}/s; '
                                  f'real time factor {(sim_now - sim_start) / elapsed:.3f}', flush=True)
                            window_start = time.monotonic()
                            sim_start = sim_now
                            frames = 0
        except KeyboardInterrupt:
            pass
        finally:
            app_utils.stop()
    except Exception:
        traceback.print_exc()
        app.close(exit_code=1)
        raise
    else:
        app.close()


if __name__ == '__main__':
    main()
