from pathlib import Path

from ament_index_python.packages import get_package_share_directory
import yaml


def config(package, name):
    return yaml.safe_load((Path(get_package_share_directory(package))/'config'/name).read_text())


def test_controller_manifest():
    source = config('infrabot_bringup', 'infrabot_controllers.yaml')
    generated = config('infrabot_isaac', 'isaac_controllers.yaml')
    assert generated == source
    assert generated['controller_manager']['ros__parameters']['update_rate'] == 1000
    trajectory = generated['joint_trajectory_controller']['ros__parameters']
    assert trajectory['joints'] == [f'Joint_{n}' for n in range(1, 8)]
    assert trajectory['command_interfaces'] == ['position']
    assert trajectory['state_interfaces'] == ['position', 'velocity']
