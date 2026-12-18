#!/bin/bash
# Entrada fija para una sesión SSH sin terminal.
source /opt/ros/lyrical/setup.bash || exit 1
source ~/colcon_ws/install/setup.bash || exit 1
export ROS_DOMAIN_ID=57
export PINCHER_LAB5_CONFIG=~/colcon_ws/src/pincher_lab5/config/lab5.yaml
exec python3 -u ~/hmi_pincher/ciclo_pi.py
