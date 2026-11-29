#!/usr/bin/env python3
"""Reproduce the in-process controller configuration from the installed bringup."""
import argparse
from pathlib import Path

from ament_index_python.packages import get_package_share_directory
import yaml


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--check', action='store_true')
    opt = parser.parse_args()
    source = opt.source or Path(get_package_share_directory('infrabot_bringup'))/'config/infrabot_controllers.yaml'
    target = opt.output
    if target is None:
        source_config = Path(__file__).resolve().parents[1]/'config'
        directory = source_config if source_config.is_dir() else Path(get_package_share_directory('infrabot_isaac'))/'config'
        target = directory/'isaac_controllers.yaml'
    data = yaml.safe_load(source.read_text())
    if 'controller_manager' not in data or 'ros__parameters' not in data['controller_manager']:
        parser.error('Expected a controller_manager ROS parameter file')
    content = '# Generated from infrabot_bringup/config/infrabot_controllers.yaml\n' + yaml.safe_dump(data, sort_keys=False)
    if opt.check:
        if target.read_text() != content:
            parser.exit(1, f'Stale controller configuration: {target}\n')
        print(f'Controller configuration matches {source.name}')
    else:
        target.write_text(content)


if __name__ == '__main__':
    main()
