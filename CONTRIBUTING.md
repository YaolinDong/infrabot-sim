# Contributing

Build the ROS packages in a separate workspace. After changing the bringup controller YAML, regenerate with `gen_controller_config.py` and run `colcon test --packages-select infrabot_isaac`. Report the Isaac Sim version, renderer, GPU memory, physics rate, controller states and peak base drift with runtime changes. Keep generated USD layers out of version control.

The [offline workflow](.github/workflows/ci.yml) installs the published description and bringup packages. It checks the installed bare-arm meshes, import settings, joint order and controller YAML. Run the headless base-drift check in the [runtime guide](README.md) when changing the importer or the controller graph.
