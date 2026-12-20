English · [简体中文](README.zh-CN.md)

# InfraBot H7C in Isaac Sim

InfraBot H7C uses the native Isaac Sim 6.2 ros2_control manager on Ubuntu 24.04 and ROS 2 Jazzy. Build infrabot_description 0.1.1, infrabot_bringup and infrabot_isaac in the ROS workspace.

## Tool frames

The importer uses the bare H7C URDF with `Link_flange` as the tip. It never queries a physical controller. An MCU calibration or [SDK tool profile](https://github.com/YaolinDong/infrabot-sdk/blob/v0.2.3/docs/tools.md) does not add geometry, inertia or contacts to the USD stage. Leave `tool_profile` unset in MoveIt and RViz for this scene. To simulate an attachment, model its geometry and dynamics and validate the stage and planning model together.

## Check the workspace without a GPU

The [offline workflow](.github/workflows/ci.yml) uses [infrabot-description v0.1.1](https://github.com/YaolinDong/infrabot-description/tree/v0.1.1) and [infrabot_bringup from infrabot-ros2 v0.2.2](https://github.com/YaolinDong/infrabot-ros2/tree/v0.2.2/infrabot_bringup). Isaac Sim uses the shared `infrabot_controllers.yaml`. The hardware trajectory tolerances and experimental lift from a rest apply only to the physical arm.

After building the workspace, run these checks from its root in the ROS terminal. They verify the installed meshes, fixed-base import settings and seven-joint controller configuration. Run the separate headless check below to measure drift in Isaac Sim.

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
python3 -B src/infrabot-sim/infrabot_isaac/scripts/gen_controller_config.py --check
colcon test --packages-select infrabot_isaac --return-code-on-test-failure
colcon test-result --verbose
```

## Environment

Use two shells with the same local DDS domain. Set `WS` to the colcon workspace in both. This example assumes an isolated install layout. In a fresh Isaac terminal, activate the 6.2 pip environment and use the Jazzy libraries shipped inside the Isaac wheel.

```bash
conda activate isaac62
export SIM="$WS/src/infrabot-sim/infrabot_isaac"
source "$SIM/scripts/env_isaac.sh"
DESC="$WS/install/infrabot_description/share/infrabot_description"
CFG="$WS/install/infrabot_isaac/share/infrabot_isaac/config/isaac_controllers.yaml"
```

In a separate ROS terminal load the system Jazzy packages for the CLI, spawners and MoveIt.

```bash
export PATH=/usr/bin:$PATH ROS_DOMAIN_ID=173 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST RMW_IMPLEMENTATION=rmw_fastrtps_cpp
source /opt/ros/jazzy/setup.bash
source "$WS/install/setup.bash"
```

The helper sets `ROS_DISTRO=jazzy`, `RMW_IMPLEMENTATION=rmw_fastrtps_cpp`, domain 173 and localhost discovery. It points `AMENT_PREFIX_PATH` and the library search path at the bundled `isaacsim.ros2.core/jazzy` prefix. Isaac loads its internal rclpy. If both NVIDIA Vulkan manifests are installed, the helper selects one. Add `--stats` to the graph command to log Kit updates/s and real-time factor while the controllers run.

## Import and check the base

The importer creates a metre-scale stage, anchors the base, keeps the supplied collision meshes, and disables self-collision and mesh merging. It resolves package mesh URLs against the installed description. Keep the generated scene and its referenced layers together under `assets/`. The position drives start at 100 Nm/rad stiffness and 10 Nm·s/rad damping. These are engineering defaults for adjustment with Gain Tuner. J8 has no geometry or controller here.

```bash
"$ISAAC_PYTHON" "$SIM/scripts/import_urdf.py" --description "$DESC" \
  --params "$SIM/config/import_params.yaml" --output "$SIM/assets/infrabot_h7c.usd"
"$ISAAC_PYTHON" "$SIM/scripts/setup_action_graph.py" --scene "$SIM/assets/infrabot_h7c.usd" \
  --controllers "$CFG" --headless --measure
```

Check for seven revolute joints and one articulation root. `--measure` samples base_link over five simulated seconds, requires peak drift below 0.1 mm and prints Kit updates per second and real-time factor. For an 8 GB GPU, use the 640×360 minimal renderer and headless mode; monitor VRAM in another terminal with `nvidia-smi --query-gpu=memory.used --format=csv -l 1`. Use the interactive viewport for rendered FPS and frame drops. The GPU is below NVIDIA's minimum specification for this release.

## Controllers and motion

Start the graph command again without `--measure` to keep Play running. Omit `--headless` to inspect the arm and mesh alignment in the viewport. The graph passes the articulation target and the resolved controller YAML to `ROS2ControlManager`, publishes `/robot_description` and drives `/clock` from simulation time. The manager lives inside Isaac Sim; leave the hardware bringup and its separate state publisher stopped. Physics uses a nominal 1 ms step.

```bash
ros2 run controller_manager spawner joint_state_broadcaster
ros2 run controller_manager spawner joint_trajectory_controller
ros2 control list_controllers
ros2 topic echo /clock --once
ros2 launch infrabot_moveit_config move_group.launch.py use_sim_time:=true
# Separate terminal
ros2 launch infrabot_moveit_config moveit_rviz.launch.py use_sim_time:=true
```

Both controllers should be active. In RViz use the arm group and a collision-free start such as the measured `ready` pose. The all-zero pose has Link_2/Link_7 mesh contact. Plan and execute in simulation. From the **ready** configuration only, this JTC check moves J7 by +0.1 rad in 3 s and returns in 3 s; verify a SUCCEEDED result and measured joint positions.

```bash
ros2 action send_goal /joint_trajectory_controller/follow_joint_trajectory control_msgs/action/FollowJointTrajectory \
  '{trajectory: {joint_names: [Joint_1, Joint_2, Joint_3, Joint_4, Joint_5, Joint_6, Joint_7], points: [{positions: [0, 0.7, 0, 0.8, 0, 0, 0.1], time_from_start: {sec: 3}}, {positions: [0, 0.7, 0, 0.8, 0, 0, 0], time_from_start: {sec: 6}}]}}'
```

The publisher can exceed 1 kHz in wall-clock time when the simulation runs faster than real time. Measure Kit updates/s separately from joint-state frequency. The test scene exports an explicit PhysX variant with a bounded timeline.

Stopping the timeline destroys the manager. Press Play and spawn both controllers again. The generated YAML mirrors bringup; run `python3 -B "$SIM/scripts/gen_controller_config.py" --check` after a controller change. For an installation without the official extension the Joint States OmniGraph with topic_based_ros2_control is a separate fallback integration. This package implements the official graph. [NVIDIA ROS 2 Control tutorial](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/ros2_tutorials/robot_control/tutorial_ros2_control.html)
