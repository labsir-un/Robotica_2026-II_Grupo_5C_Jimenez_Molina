#!/usr/bin/env bash

# Uso:  bash capturar_arquitectura.sh

set -u
OUT="assets/lab04"
mkdir -p "$OUT"

run() {
    # $1 = nombre del archivo, resto = comando
    local file="$OUT/$1.txt"; shift
    echo "\$ $*" > "$file"
    "$@" >> "$file" 2>&1 || echo "[error ejecutando: $*]" >> "$file"
    echo "Guardado: $file"
}

run 01_node_list        ros2 node list
run 02_topic_list       ros2 topic list -t
run 03_topic_echo_pose  ros2 topic echo /turtle1/pose --once
run 04_topic_info_cmd   ros2 topic info /turtle1/cmd_vel -v
run 05_service_list     ros2 service list -t
run 06_node_info_controller ros2 node info /turtle_controller
run 07_node_info_follower   ros2 node info /turtle_follower
