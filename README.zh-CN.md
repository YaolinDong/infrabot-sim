[English](README.md) · 简体中文

# 在 Isaac Sim 中运行 InfraBot H7C

本包使用 Isaac Sim 6.2 的原生 ros2_control 管理器。系统采用 Ubuntu 24.04 和 ROS 2 Jazzy；先在工作区构建 infrabot_description 0.1.1、infrabot_bringup 和 infrabot_isaac。

## 工具坐标系

导入器使用以 `Link_flange` 为末端的 H7C 裸臂 URDF，不查询实机。MCU 标定和 [SDK 工具档案](https://github.com/YaolinDong/infrabot-sdk/blob/v0.2.3/docs/tools.zh-CN.md)不会把工具外形、惯量或接触关系加入 USD 场景。当前场景请在 MoveIt 和 RViz 中省略 `tool_profile`，使用默认裸臂模型。若需仿真工具，请补充外形和动力学参数，再核对仿真与规划模型是否一致。

## 无需 GPU 的工作区检查

[离线工作流](.github/workflows/ci.yml)使用 [infrabot-description v0.1.1](https://github.com/YaolinDong/infrabot-description/tree/v0.1.1) 和 [infrabot-ros2 v0.2.2 中的 infrabot_bringup](https://github.com/YaolinDong/infrabot-ros2/tree/v0.2.2/infrabot_bringup)。Isaac Sim 使用公共配置 `infrabot_controllers.yaml`。新版实机轨迹容差和从支架抬臂的试验仅适用于实体机械臂。

编译完成后，在 ROS 终端进入工作区根目录运行以下命令，检查已安装的网格、固定基座导入参数和七轴控制器配置。要测量 Isaac Sim 中的基座漂移，还需运行下文的无界面仿真。

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
python3 -B src/infrabot-sim/infrabot_isaac/scripts/gen_controller_config.py --check
colcon test --packages-select infrabot_isaac --return-code-on-test-failure
colcon test-result --verbose
```

## 环境

使用两个终端，在两边将 `WS` 设为 colcon 工作区。下面采用独立安装前缀。Isaac 终端从干净的 shell 激活 6.2 pip 环境，用随包的 Jazzy 动态库。

```bash
conda activate isaac62
export SIM="$WS/src/infrabot-sim/infrabot_isaac"
source "$SIM/scripts/env_isaac.sh"
DESC="$WS/install/infrabot_description/share/infrabot_description"
CFG="$WS/install/infrabot_isaac/share/infrabot_isaac/config/isaac_controllers.yaml"
```

另开 ROS 终端，加载系统 Jazzy 和工作区，运行 CLI、spawner 和 MoveIt。

```bash
export PATH=/usr/bin:$PATH ROS_DOMAIN_ID=173 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST RMW_IMPLEMENTATION=rmw_fastrtps_cpp
source /opt/ros/jazzy/setup.bash
source "$WS/install/setup.bash"
```

环境脚本设置 `ROS_DISTRO=jazzy`、`RMW_IMPLEMENTATION=rmw_fastrtps_cpp`、域 173 和本机发现，将 `AMENT_PREFIX_PATH` 与动态库路径指向随包的 `isaacsim.ros2.core/jazzy`。Isaac 加载自己的 rclpy。机器注册了重复 NVIDIA Vulkan 驱动清单时，脚本选择其中一份。运行控制图时可加 `--stats` 输出 Kit 更新频率与实时因子。

## 导入与固定基座验收

导入器先建立米制舞台，设置固定基座，保留 URDF 自带碰撞网格，关闭自碰撞、从视觉模型生成碰撞和网格合并。ROS 包映射使用已安装的描述包目录。生成的场景与配套图层一起保存在 `assets/`。位置驱动刚度 100 Nm/rad、阻尼 10 Nm·s/rad 为工程初值，需用 Gain Tuner 调整，未做实测标定。范围仅为 J1–J7。

```bash
"$ISAAC_PYTHON" "$SIM/scripts/import_urdf.py" --description "$DESC" \
  --params "$SIM/config/import_params.yaml" --output "$SIM/assets/infrabot_h7c.usd"
"$ISAAC_PYTHON" "$SIM/scripts/setup_action_graph.py" --scene "$SIM/assets/infrabot_h7c.usd" \
  --controllers "$CFG" --headless --measure
```

验收时检查 7 个旋转关节和唯一的 articulation 根。`--measure` 采样 5 秒仿真时间内 base_link 的最大漂移，要求小于 0.1 mm，并打印 Kit 更新频率和实时率。8 GB 显存机器优先使用 640×360、MinimalRendering 和无头模式。用 `nvidia-smi --query-gpu=memory.used --format=csv -l 1` 同步记录显存；有界面时记录视窗 FPS 和掉帧情况。该 GPU 低于此版本官方最低配置。

## 控制器和轨迹

再次启动上面的 graph 命令，去掉 `--measure` 后持续 Play；去掉 `--headless` 可目视检查网格和装配。图把 articulation 和控制器 YAML 的实际路径传入 `ROS2ControlManager`，由该节点发布 `/robot_description`，同时广播仿真 `/clock`。物理步长设为 1 ms。此时只用 Isaac 内的管理器，不要另起硬件 bringup 和 state publisher。

```bash
ros2 run controller_manager spawner joint_state_broadcaster
ros2 run controller_manager spawner joint_trajectory_controller
ros2 control list_controllers
ros2 topic echo /clock --once
ros2 launch infrabot_moveit_config move_group.launch.py use_sim_time:=true
# 另一个终端
ros2 launch infrabot_moveit_config moveit_rviz.launch.py use_sim_time:=true
```

确认两个控制器均为 active。RViz 中选择 arm，使用实际无碰撞起点规划并执行，全零位姿的 Link_2 和 Link_7 存在网格接触。仅当仿真已处于 **ready** 位姿时，下面的 JTC 命令会使 J7 在 3 秒内转动 +0.1 rad、再用 3 秒返回。核对 SUCCEEDED 和实际关节位置。

```bash
ros2 action send_goal /joint_trajectory_controller/follow_joint_trajectory control_msgs/action/FollowJointTrajectory \
  '{trajectory: {joint_names: [Joint_1, Joint_2, Joint_3, Joint_4, Joint_5, Joint_6, Joint_7], points: [{positions: [0, 0.7, 0, 0.8, 0, 0, 0.1], time_from_start: {sec: 3}}, {positions: [0, 0.7, 0, 0.8, 0, 0, 0], time_from_start: {sec: 6}}]}}'
```

仿真快于实时时，按墙钟测得的关节消息频率可以超过 1 kHz。Kit 更新频率和关节消息频率分别测量。导出的场景显式选择 PhysX 变体并保留时间轴范围。

停止时间轴会销毁控制器管理器，再次 Play 后须重新启动两个控制器。bringup 参数有变化时，用 `python3 -B "$SIM/scripts/gen_controller_config.py" --check` 核对生成文件。只有官方扩展不可用时才考虑另外配置 Joint States OmniGraph 与 topic_based_ros2_control；本包使用官方控制图。[NVIDIA 教程](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/ros2_tutorials/robot_control/tutorial_ros2_control.html)
