"""Check the pip runtime before starting Kit or processing scene arguments."""
from importlib.metadata import version


def require_isaac62():
    installed = version("isaacsim")
    major, minor = map(int, installed.split(".")[:2])
    if major < 6:
        raise SystemExit("Isaac Sim 6.2 is required: isaacsim.ros2.control does not exist in <6.0")
    if (major, minor) != (6, 2):
        raise SystemExit(f"Isaac Sim 6.2 is required; found {installed}")
