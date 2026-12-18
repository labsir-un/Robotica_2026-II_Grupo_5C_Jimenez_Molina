"""Lanza el sistema del Laboratorio 5.

Nodos:
  * pincher_controller (paquete pincher_control, SIN modificar) con su tópico
    /joint_states remapeado a /pincher/joint_states_raw.
  * joint_bridge: convierte a la convención DH y publica /joint_states.
  * robot_state_publisher con el URDF DH de este paquete.
  * RViz2 con TF, modelo y marcadores de trazado.

Ejemplos:
  ros2 launch pincher_lab5 lab5.launch.py                       # simulación
  ros2 launch pincher_lab5 lab5.launch.py use_hardware:=true    # robot real
  # Robot en la Raspberry y RViz en el PC (mismo ROS_DOMAIN_ID):
  #   Raspberry: ros2 launch pincher_lab5 lab5.launch.py use_hardware:=true start_rviz:=false
  #   PC:        ros2 launch pincher_lab5 lab5.launch.py start_controller:=false start_bridge:=false start_rsp:=false
"""

import os

import yaml
import xacro
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _setup(context):
    share = get_package_share_directory('pincher_lab5')
    config_path = (LaunchConfiguration('config').perform(context)
                   or os.environ.get('PINCHER_LAB5_CONFIG', '')
                   or os.path.join(share, 'config', 'lab5.yaml'))
    config_path = os.path.expanduser(config_path)
    with open(config_path, 'r', encoding='utf-8') as fh:
        cfg = yaml.safe_load(fh)
    geo = cfg['robot']['geometry']
    names = cfg['robot']['joint_names']

    robot_description = xacro.process_file(
        os.path.join(share, 'urdf', 'pincher_lab5.urdf.xacro'),
        mappings={k: str(geo[k]) for k in ('L0', 'L1', 'L2', 'L3')},
    ).toxml()

    use_hw = LaunchConfiguration('use_hardware').perform(context).lower() == 'true'

    controller = Node(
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
            # Mismos signos que la guía base: la convención DH se ajusta en lab5.yaml
            'joint_signs': [1.0, -1.0, -1.0, -1.0, 1.0],
            'home_positions': [512, 512, 512, 512, 512],
            'moving_speed': int(cfg['motion']['servo_speed']),
            'torque_limit': 800,
            'read_rate_hz': 20.0,
            'home_on_startup': False,
            'disable_torque_on_shutdown': True,
        }],
        condition=IfCondition(LaunchConfiguration('start_controller')),
    )

    bridge = Node(
        package='pincher_lab5',
        executable='joint_bridge',
        name='pincher_lab5_bridge',
        output='screen',
        parameters=[{'config': config_path}],
        condition=IfCondition(LaunchConfiguration('start_bridge')),
    )

    rsp = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{'robot_description': robot_description}],
        condition=IfCondition(LaunchConfiguration('start_rsp')),
    )

    rviz = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        output='screen',
        arguments=['-d', os.path.join(share, 'rviz', 'pincher_lab5.rviz')],
        condition=IfCondition(LaunchConfiguration('start_rviz')),
    )
    return [controller, bridge, rsp, rviz]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('use_hardware', default_value='false'),
        DeclareLaunchArgument('port', default_value='/dev/ttyUSB0'),
        DeclareLaunchArgument('baudrate', default_value='1000000'),
        DeclareLaunchArgument('config', default_value='',
                              description='Ruta a lab5.yaml (vacío = el instalado).'),
        DeclareLaunchArgument('start_controller', default_value='true'),
        DeclareLaunchArgument('start_bridge', default_value='true'),
        DeclareLaunchArgument('start_rsp', default_value='true'),
        DeclareLaunchArgument('start_rviz', default_value='true'),
        OpaqueFunction(function=_setup),
    ])
