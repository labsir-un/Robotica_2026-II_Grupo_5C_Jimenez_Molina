#!/usr/bin/env python3
"""Puente entre la convención del controlador y la convención DH del laboratorio.

Suscribe ``/pincher/joint_states_raw`` (publicado por ``pincher_controller``
remapeado en ``lab5.launch.py``) y publica ``/joint_states`` en la convención
DH, que es la que usan el URDF del paquete, RViz y los scripts de actividades.

    q_DH = signo * q_controlador
"""

from __future__ import annotations

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

from pincher_lab5.lab_config import LabConfig


class JointBridge(Node):
    def __init__(self) -> None:
        super().__init__('pincher_lab5_bridge')
        self.declare_parameter('config', '')
        path = str(self.get_parameter('config').value) or None
        self.cfg = LabConfig.load(path)
        self.sign = dict(zip(self.cfg.joint_names, self.cfg.signs))
        self.pub = self.create_publisher(JointState, '/joint_states', 10)
        self.create_subscription(JointState, '/pincher/joint_states_raw', self._cb, 10)
        self.get_logger().info(
            f'Puente activo con signos {dict(self.sign)} (config: {self.cfg.path})'
        )

    def _cb(self, msg: JointState) -> None:
        out = JointState()
        out.header = msg.header
        out.name = list(msg.name)
        out.position = [self.sign.get(n, 1.0) * p for n, p in zip(msg.name, msg.position)]
        self.pub.publish(out)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = JointBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
