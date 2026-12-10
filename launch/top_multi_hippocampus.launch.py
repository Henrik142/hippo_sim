"""Launch one simulation and the requested number of HippoCampus vehicles.

Additional vehicles start after five seconds and use the same spawn position as
the existing spawn_hippocampus launch.
"""

from ament_index_python.packages import get_package_share_path
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    GroupAction,
    IncludeLaunchDescription,
    OpaqueFunction,
    TimerAction,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def create_vehicle_actions(context):
    value = LaunchConfiguration('num_vehicles').perform(context)
    try:
        num_vehicles = int(value)
    except ValueError as exc:
        raise ValueError('num_vehicles must be a positive integer.') from exc
    if num_vehicles < 1:
        raise ValueError('num_vehicles must be a positive integer.')

    launch_dir = get_package_share_path('hippo_sim') / 'launch'
    first_vehicle = GroupAction([
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                str(launch_dir / 'top_hippocampus_complete.launch.py')
            ),
            launch_arguments={
                'vehicle_name': 'uuv00',
                'start_gui': LaunchConfiguration('start_gui'),
                'use_rgbd_camera': LaunchConfiguration('use_rgbd_camera'),
                'use_frontier_test_scene': LaunchConfiguration(
                    'use_frontier_test_scene'
                ),
                'test_scene_file': LaunchConfiguration('test_scene_file'),
            }.items(),
        )
    ])

    additional_vehicles = [
        GroupAction([
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    str(launch_dir / 'spawn_hippocampus.launch.py')
                ),
                launch_arguments={
                    'vehicle_name': f'uuv{index:02d}',
                    'use_rgbd_camera': LaunchConfiguration('use_rgbd_camera'),
                }.items(),
            )
        ])
        for index in range(1, num_vehicles)
    ]
    actions = [first_vehicle]
    if additional_vehicles:
        actions.append(TimerAction(period=5.0, actions=additional_vehicles))
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'num_vehicles',
            default_value='1',
            description='Number of vehicles to spawn, starting with uuv00.',
        ),
        DeclareLaunchArgument(
            'start_gui', default_value='false', description='Start the Gazebo GUI.'
        ),
        DeclareLaunchArgument(
            'use_rgbd_camera',
            default_value='false',
            description='Enable the RGBD camera for every vehicle.',
        ),
        DeclareLaunchArgument(
            'use_frontier_test_scene',
            default_value='false',
            description='Use the frontier test world instead of spawning a pool.',
        ),
        DeclareLaunchArgument(
            'test_scene_file',
            default_value='frontier_test_scene.sdf',
            description='World filename in models/world for the frontier scene.',
        ),
        OpaqueFunction(function=create_vehicle_actions),
    ])