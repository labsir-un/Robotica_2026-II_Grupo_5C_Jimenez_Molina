"""PhantomX Pincher en el entorno del KIT, visualizado en RViz.

Reutiliza el sistema del Laboratorio 5 (pincher_controller sin modificar +
joint_bridge de pincher_lab5), de modo que todos los scripts actXX y los
programas nuevos del proyecto funcionan igual; solo cambia el modelo de RViz.

Ejemplos:
  ros2 launch pincher_kit kit.launch.py                          # simulación, entorno simple
  ros2 launch pincher_kit kit.launch.py env:=mallas arm:=kit     # mallas reales del KIT
  ros2 launch pincher_kit kit.launch.py use_hardware:=true       # robot real
"""

import os

import xacro
import yaml
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _setup(context):
    lab5_share = get_package_share_directory('pincher_lab5')
    kit_share = get_package_share_directory('pincher_kit')
    config_path = (LaunchConfiguration('config').perform(context)
                   or os.environ.get('PINCHER_LAB5_CONFIG', '')
                   or os.path.join(lab5_share, 'config', 'lab5.yaml'))
    config_path = os.path.expanduser(config_path)
    with open(config_path, 'r', encoding='utf-8') as fh:
        cfg = yaml.safe_load(fh)
    geo = cfg['robot']['geometry']
    names = cfg['robot']['joint_names']
    env = LaunchConfiguration('env').perform(context)
    arm = LaunchConfiguration('arm').perform(context)
    if env not in ('primitivo', 'mallas') or arm not in ('dh', 'kit'):
        raise RuntimeError('Use env:=primitivo|mallas y arm:=dh|kit')

    mappings = {k: str(geo[k]) for k in ('L0', 'L1', 'L2', 'L3')}
    mappings.update({'env': env, 'arm': arm})
    robot_description = xacro.process_file(
        os.path.join(kit_share, 'urdf', 'pincher_kit.urdf.xacro'), mappings=mappings,
    ).toxml()

    use_hw = LaunchConfiguration('use_hardware').perform(context).lower() == 'true'
    nodes = [
        Node(
            package='pincher_control',
            executable='control_servo',
            name='pincher_controller',
            output='screen',
            remappings=[('/joint_states', '/pincher/joint_states_raw')],
            parameters=[{
                'motor_model': 'ax12a',
                'use_hardware': use_hw,
                'port': LaunchConfiguration('port').perform(context),
                'baudrate': int(LaunchConfiguration('baudrate').perform(context)),
                'dxl_ids': [1, 2, 3, 4, 5],
                'joint_names': names,
                'joint_signs': [1.0, -1.0, -1.0, -1.0, 1.0],
                'home_positions': [512, 512, 512, 512, 512],
                'moving_speed': int(cfg['motion']['servo_speed']),
                'torque_limit': 800,
                'read_rate_hz': 20.0,
                'home_on_startup': False,
                'disable_torque_on_shutdown': True,
            }],
            condition=IfCondition(LaunchConfiguration('start_controller')),
        ),
        Node(
            package='pincher_lab5',
            executable='joint_bridge',
            name='pincher_lab5_bridge',
            output='screen',
            parameters=[{'config': config_path}],
            condition=IfCondition(LaunchConfiguration('start_bridge')),
        ),
    ]
    rsp_remaps = []
    if arm == 'kit':
        nodes.append(Node(
            package='pincher_kit',
            executable='kit_joint_mapper',
            name='pincher_kit_joint_mapper',
            output='screen',
            condition=IfCondition(LaunchConfiguration('start_rsp')),
        ))
        rsp_remaps = [('joint_states', '/pincher_kit/joint_states')]
    nodes += [
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            remappings=rsp_remaps,
            parameters=[{'robot_description': robot_description}],
            condition=IfCondition(LaunchConfiguration('start_rsp')),
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            arguments=['-d', os.path.join(kit_share, 'rviz', 'pincher_kit.rviz')],
            condition=IfCondition(LaunchConfiguration('start_rviz')),
        ),
    ]
    return nodes


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('env', default_value='primitivo',
                              description='primitivo (cajas) | mallas (mallas reales del KIT)'),
        DeclareLaunchArgument('arm', default_value='dh',
                              description='dh (modelo DH de pincher_lab5) | kit (mallas Bioloid)'),
        DeclareLaunchArgument('use_hardware', default_value='false'),
        DeclareLaunchArgument('port', default_value='/dev/ttyUSB0'),
        DeclareLaunchArgument('baudrate', default_value='1000000'),
        DeclareLaunchArgument('config', default_value='',
                              description='Ruta a lab5.yaml (vacío = PINCHER_LAB5_CONFIG o el instalado)'),
        DeclareLaunchArgument('start_controller', default_value='true'),
        DeclareLaunchArgument('start_bridge', default_value='true'),
        DeclareLaunchArgument('start_rsp', default_value='true'),
        DeclareLaunchArgument('start_rviz', default_value='true'),
        OpaqueFunction(function=_setup),
    ])
