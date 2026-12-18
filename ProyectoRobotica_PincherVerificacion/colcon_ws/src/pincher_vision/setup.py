from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'pincher_vision'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Grupo 5C',
    maintainer_email='pendiente@ejemplo.invalid',
    description='Rutina vision + Pincher: detectar, agarrar y llevar a la caneca azul',
    license='BSD-3-Clause',
    entry_points={
        'console_scripts': [
            'calibrar_camara = pincher_vision.calibrar_camara:main',
            'rutina_vision = pincher_vision.rutina_vision:main',
        ],
    },
)
