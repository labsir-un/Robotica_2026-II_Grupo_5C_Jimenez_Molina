#!/usr/bin/env python3
"""Traduce /joint_states (convención DH de pincher_lab5) a los nombres del modelo del KIT.

Se verificó numéricamente que el brazo del KIT (phantomx_pincher_arm.xacro)
tiene el mismo cero (brazo recto) y los mismos sentidos positivos que la
convención DH, así que las cuatro articulaciones se copian sin cambio de signo.
La pinza del KIT son dos dedos prismáticos (0.001 a 0.0158 m de apertura por
dedo); se aproxima con una relación lineal: pinza positiva = cerrar.
"""

from __future__ import annotations

import math

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

ARM_MAP = {
    'waist': 'arm_shoulder_pan_joint',
    'shoulder': 'arm_shoulder_lift_joint',
    'elbow': 'arm_elbow_flex_joint',
    'wrist': 'arm_wrist_flex_joint',
}
FINGER_MIN, FINGER_MAX = 0.001, 0.0158


class KitJointMapper(Node):
    def __init__(self) -> None:
        super().__init__('pincher_kit_joint_mapper')
        self.declare_parameter('prefix', 'phantomx_pincher_')
        self.declare_parameter('gripper_open_rad', -0.87)   # pinza totalmente abierta
        self.declare_parameter('gripper_closed_rad', 0.87)  # pinza totalmente cerrada
        self.prefix = str(self.get_parameter('prefix').value)
        self.g_open = float(self.get_parameter('gripper_open_rad').value)
        self.g_closed = float(self.get_parameter('gripper_closed_rad').value)
        self.pub = self.create_publisher(JointState, '/pincher_kit/joint_states', 10)
        self.create_subscription(JointState, '/joint_states', self._cb, 10)

    def _finger(self, q_gripper: float) -> float:
        s = (q_gripper - self.g_open) / (self.g_closed - self.g_open)
        s = min(1.0, max(0.0, s))
        return FINGER_MAX - s * (FINGER_MAX - FINGER_MIN)

    def _cb(self, msg: JointState) -> None:
        values = dict(zip(msg.name, msg.position))
        out = JointState()
        out.header = msg.header
        for dh_name, kit_name in ARM_MAP.items():
            if dh_name in values:
                out.name.append(self.prefix + kit_name)
                out.position.append(float(values[dh_name]))
        finger = self._finger(float(values.get('gripper', 0.0)))
        out.name += [self.prefix + 'gripper_finger1_joint', self.prefix + 'gripper_finger2_joint',
                     self.prefix + 'gripper_joint']
        out.position += [finger, finger, 0.0]
        if math.isfinite(finger):
            self.pub.publish(out)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = KitJointMapper()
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
