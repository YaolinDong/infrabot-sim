# Source in a clean Bash shell after activating the Isaac Sim 6.2 Python environment.
if [[ -n ${ROS_VERSION:-} || :${PYTHONPATH:-}: == *:/opt/ros/* || :${LD_LIBRARY_PATH:-}: == *:/opt/ros/* ]]; then
    echo 'Start a fresh shell without the system ROS setup before sourcing env_isaac.sh' >&2
    return 1
fi
ISAAC_PYTHON=$(python -c 'import sys; print(sys.executable)') || return 1
_isaac_ros_prefix=$("$ISAAC_PYTHON" - <<'PY'
from importlib.metadata import distribution
dist = distribution("isaacsim-ros2")
if not dist.version.startswith("6.2."):
    raise SystemExit("Activate the Isaac Sim 6.2 environment first")
print(dist.locate_file("isaacsim/exts/isaacsim.ros2.core/jazzy"))
PY
) || return 1
if [[ ! -f $_isaac_ros_prefix/lib/librmw_fastrtps_cpp.so ]]; then
    echo 'Bundled Jazzy Fast DDS runtime is missing' >&2
    return 1
fi
export ISAAC_PYTHON ROS_DISTRO=jazzy RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export ROS_DOMAIN_ID=173 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
export AMENT_PREFIX_PATH="$_isaac_ros_prefix"
case ":${LD_LIBRARY_PATH:-}:" in
    *:"$_isaac_ros_prefix/lib":*) ;;
    *) export LD_LIBRARY_PATH="$_isaac_ros_prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" ;;
esac
unset _isaac_ros_prefix

# Some driver installs register NVIDIA twice. Select a single Vulkan manifest.
if [[ -z ${VK_DRIVER_FILES:-} && -z ${VK_ICD_FILENAMES:-} && -f /usr/share/vulkan/icd.d/nvidia_icd.json ]]; then
    export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/nvidia_icd.json
fi
