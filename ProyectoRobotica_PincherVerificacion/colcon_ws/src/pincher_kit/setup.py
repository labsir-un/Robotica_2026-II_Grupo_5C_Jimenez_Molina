from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'pincher_kit'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'urdf'), glob('urdf/*')),
        (os.path.join('share', package_name, 'rviz'), glob('rviz/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Grupo 5C',
    maintainer_email='pendiente@ejemplo.invalid',
    description='PhantomX Pincher en el entorno del KIT para RViz (proyecto final).',
    license='BSD-3-Clause',
    entry_points={
        'console_scripts': [
            'kit_joint_mapper = pincher_kit.kit_joint_mapper:main',
            'kit_info = pincher_kit.kit_layout:main',
            'mover_pieza = pincher_kit.mover_pieza:main',
        ],
    },
)
