# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
from xml.etree import ElementTree as ET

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
    forward = generated['forward_position_controller']['ros__parameters']
    assert forward['joints'] == trajectory['joints']
    assert forward['interface_name'] == 'position'


def test_installed_import_inputs():
    params = config('infrabot_isaac', 'import_params.yaml')
    assert params['fix_base'] is True
    for field in ('merge_fixed_joints', 'collision_from_visuals', 'allow_self_collision', 'merge_mesh'):
        assert params[field] is False
    assert params['joint_drive_type'] == 'force'
    assert params['joint_target_type'] == 'position'

    share = Path(get_package_share_directory('infrabot_description'))
    robot = ET.parse(share / 'urdf/infrabot_h7c.urdf').getroot()
    joints = [joint.get('name') for joint in robot.findall('joint') if joint.get('type') != 'fixed']
    controllers = config('infrabot_isaac', 'isaac_controllers.yaml')
    assert joints == controllers['joint_trajectory_controller']['ros__parameters']['joints']
    assert robot.find("joint[@type='fixed']/child[@link='Link_flange']") is not None
    assert robot.find("link[@name='tool_tcp']") is None
    for kind in ('visual', 'collision'):
        meshes = robot.findall(f'link/{kind}/geometry/mesh')
        assert meshes
        for mesh in meshes:
            uri = mesh.attrib['filename']
            prefix = 'package://infrabot_description/'
            assert uri.startswith(prefix)
            assert (share / uri.removeprefix(prefix)).is_file(), uri
