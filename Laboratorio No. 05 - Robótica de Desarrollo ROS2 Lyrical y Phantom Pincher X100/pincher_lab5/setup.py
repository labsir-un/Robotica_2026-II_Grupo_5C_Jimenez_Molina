from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'pincher_lab5'

ACTIVITIES = [
    'act01_verificar_sentidos',
    'act04_individual',
    'act05_calibracion',
    'act06_limites',
    'act07_simultaneo',
    'act08_secuencial',
    'act09_interpolacion',
    'act10_sinusoidal',
    'act11_cinematica_directa',
    'act12_cinematica_inversa',
    'act13_ensenanza',
    'act14_trazado',
    'act15_coreografia',
]

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
        (os.path.join('share', package_name, 'urdf'), glob('urdf/*')),
        (os.path.join('share', package_name, 'rviz'), glob('rviz/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Grupo 5C',
    maintainer_email='pendiente@ejemplo.invalid',
    description='Laboratorio 5 PhantomX Pincher X100 - ROS 2 Lyrical',
    license='BSD-3-Clause',
    entry_points={
        'console_scripts': [
            'joint_bridge = pincher_lab5.joint_bridge:main',
        ] + [f'{name} = pincher_lab5.{name}:main' for name in ACTIVITIES],
    },
)
