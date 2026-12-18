"""Interfaz ROS 2 de alto nivel para los programas del Laboratorio 5.

Trabaja en GRADOS y en la convención DH del paquete. Traduce a la convención
de ``pincher_controller`` (radianes, signos y corrección de cero) y publica en
``/pincher/command``. Lee la posición medida desde ``/joint_states`` (publicado
por ``joint_bridge`` ya convertido a la convención DH).

Toda consigna pasa por ``LabConfig.check``: si un punto de una trayectoria viola
los límites seguros o la altura mínima, la trayectoria completa se rechaza
antes de enviar cualquier comando.
"""

from __future__ import annotations

import threading
import time
from typing import Optional, Sequence

import numpy as np
import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import UInt32
from std_srvs.srv import SetBool, Trigger

from pincher_lab5 import trajectories as tr
from pincher_lab5.lab_config import LabConfig, SafetyError, fmt_q


class LabRobot(Node):
    """Nodo cliente usado por todos los scripts de actividades."""

    def __init__(self, config: LabConfig, node_name: str = 'pincher_lab5_client') -> None:
        super().__init__(node_name)
        self.cfg = config
        self.names = config.joint_names
        self.n = len(self.names)
        self._lock = threading.Lock()
        self._q_meas: Optional[np.ndarray] = None
        self._meas_stamp = 0.0
        self._recording = False
        self._rec_t0 = 0.0
        self._rec_buffer = []
        self.last_cmd: Optional[np.ndarray] = None

        self.cmd_pub = self.create_publisher(JointState, '/pincher/command', 10)
        self.speed_pub = self.create_publisher(UInt32, '/pincher/profile_velocity', 10)
        self.create_subscription(JointState, '/joint_states', self._state_cb, 20)
        self.torque_client = self.create_client(SetBool, '/pincher/torque_enable')
        self.stop_client = self.create_client(Trigger, '/pincher/software_stop')

        self._executor = SingleThreadedExecutor()
        self._executor.add_node(self)
        self._spin_thread = threading.Thread(target=self._executor.spin, daemon=True)
        self._spin_thread.start()

    # ------------------------------------------------------------------
    # Estado medido
    # ------------------------------------------------------------------
    def _state_cb(self, msg: JointState) -> None:
        if not msg.name:
            return
        lookup = dict(zip(msg.name, msg.position))
        if not all(name in lookup for name in self.names):
            return
        q = np.degrees([lookup[name] for name in self.names])
        now = time.monotonic()
        with self._lock:
            self._q_meas = q
            self._meas_stamp = now
            if self._recording:
                self._rec_buffer.append((now - self._rec_t0, q.copy()))

    def wait_for_state(self, timeout: float = 5.0) -> bool:
        t_end = time.monotonic() + timeout
        while time.monotonic() < t_end:
            with self._lock:
                if self._q_meas is not None:
                    return True
            time.sleep(0.05)
        return False

    def measured(self) -> np.ndarray:
        with self._lock:
            if self._q_meas is None:
                raise RuntimeError('No se ha recibido /joint_states. ¿Está corriendo lab5.launch.py?')
            return self._q_meas.copy()

    def measured_average(self, duration: float = 0.5) -> np.ndarray:
        """Promedia la medición durante ``duration`` segundos."""
        samples = []
        t_end = time.monotonic() + duration
        while time.monotonic() < t_end:
            samples.append(self.measured())
            time.sleep(0.04)
        return np.mean(samples, axis=0)

    # ------------------------------------------------------------------
    # Comandos
    # ------------------------------------------------------------------
    def _to_controller_rad(self, q_deg: np.ndarray) -> np.ndarray:
        return np.radians(self.cfg.signs * (q_deg + self.cfg.zero_offsets_deg))

    def complete(self, q_deg: Sequence[float]) -> np.ndarray:
        """Completa un vector de 4 valores con la pinza actual."""
        q = np.asarray(q_deg, float)
        if len(q) == self.n:
            return q
        base = self.last_cmd if self.last_cmd is not None else self.measured()
        out = base.copy()
        out[:len(q)] = q
        return out

    def send(self, q_deg: Sequence[float], hard: bool = False, check: bool = True) -> None:
        q = self.complete(q_deg)
        if check:
            self.cfg.check(q, hard=hard)
        msg = JointState()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.name = list(self.names)
        msg.position = [float(v) for v in self._to_controller_rad(q)]
        self.cmd_pub.publish(msg)
        self.last_cmd = q.copy()

    def set_servo_speed(self, speed: Optional[int] = None) -> None:
        value = int(speed if speed is not None else self.cfg.servo_speed)
        if value <= 0:
            raise ValueError('La velocidad 0 en AX-12A equivale a velocidad máxima: no se permite.')
        msg = UInt32()
        msg.data = min(value, 1023)
        self.speed_pub.publish(msg)

    def set_speed_for(self, v_deg_s: float, factor: float = 1.3, max_units: int = 300) -> int:
        """Ajusta Moving Speed para seguir trayectorias de hasta v_deg_s [°/s].

        AX-12A: 1 unidad ~ 0.111 rpm ~ 0.666 °/s. Si la velocidad del servo es
        menor que la de la consigna, el motor se atrasa (error de seguimiento).
        """
        units = int(np.ceil(factor * abs(v_deg_s) / 0.666))
        units = int(np.clip(units, self.cfg.servo_speed, max_units))
        self.set_servo_speed(units)
        return units

    def torque(self, enabled: bool, timeout: float = 3.0) -> bool:
        if not self.torque_client.wait_for_service(timeout_sec=timeout):
            self.get_logger().warning('Servicio /pincher/torque_enable no disponible.')
            return False
        req = SetBool.Request()
        req.data = enabled
        future = self.torque_client.call_async(req)
        t_end = time.monotonic() + timeout
        while not future.done() and time.monotonic() < t_end:
            time.sleep(0.02)
        return bool(future.done() and future.result().success)

    # ------------------------------------------------------------------
    # Ejecución de trayectorias
    # ------------------------------------------------------------------
    def check_trajectory(self, q_deg: np.ndarray, hard: bool = False) -> None:
        """Verifica TODOS los puntos antes de mover (sin enviar nada)."""
        for k, q in enumerate(q_deg):
            msgs = self.cfg.limit_violations(self.complete(q), hard=hard)
            if msgs:
                raise SafetyError(f'Punto {k} de la trayectoria inválido: ' + '; '.join(msgs))

    def execute(self, traj: dict, hard: bool = False, settle: float = 0.0,
                label: str = '') -> dict:
        """Envía una trayectoria muestreada {'t','q'} (grados) en tiempo real.

        Devuelve un registro con consignas y mediciones. Ctrl+C detiene el
        movimiento y deja el robot en la última posición medida.
        """
        t = np.asarray(traj['t'], float)
        q = np.atleast_2d(np.asarray(traj['q'], float))
        self.check_trajectory(q, hard=hard)
        if label:
            self.get_logger().info(f'Ejecutando: {label} ({t[-1]:.2f} s)')

        with self._lock:
            self._rec_buffer = []
            self._rec_t0 = time.monotonic()
            self._recording = True
        t0 = self._rec_t0
        sent_t, sent_q = [], []
        interrupted = False
        try:
            for tk, qk in zip(t, q):
                delay = t0 + tk - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                self.send(qk, hard=hard, check=False)
                sent_t.append(time.monotonic() - t0)
                sent_q.append(self.last_cmd.copy())
            if settle > 0:
                time.sleep(settle)
        except KeyboardInterrupt:
            interrupted = True
            self.hold()
            self.get_logger().warning('Movimiento detenido por el usuario (Ctrl+C).')
        finally:
            with self._lock:
                self._recording = False
                buf = list(self._rec_buffer)
        meas_t = np.array([b[0] for b in buf]) if buf else np.zeros(0)
        meas_q = np.array([b[1] for b in buf]) if buf else np.zeros((0, self.n))
        return {
            't_plan': t, 'q_plan': np.array([self.complete(v) for v in q]),
            't_sent': np.array(sent_t), 'q_sent': np.array(sent_q),
            't_meas': meas_t, 'q_meas': meas_q,
            'duration': float(sent_t[-1]) if sent_t else 0.0,
            'interrupted': interrupted,
        }

    def plan_move(self, q_target_deg: Sequence[float], method: str = 'quintic',
                  duration: Optional[float] = None, start: Optional[Sequence[float]] = None) -> dict:
        q0 = self.complete(start) if start is not None else (
            self.last_cmd if self.last_cmd is not None else self.measured())
        qf = self.complete(q_target_deg)
        T = duration or tr.min_duration(q0, qf, self.cfg.v_max_deg_s, method)
        return tr.point_to_point(q0, qf, T, 1.0 / self.cfg.rate_hz, method)

    def move_to(self, q_target_deg: Sequence[float], method: str = 'quintic',
                duration: Optional[float] = None, hard: bool = False,
                settle: Optional[float] = None, label: str = '') -> dict:
        traj = self.plan_move(q_target_deg, method, duration)
        return self.execute(traj, hard=hard,
                            settle=self.cfg.settle_s if settle is None else settle,
                            label=label or f'mover a {fmt_q(self.complete(q_target_deg))}')

    def go_home(self, label: str = 'HOME') -> dict:
        return self.move_to(self.cfg.home_deg, label=label)

    def hold(self) -> None:
        """Deja el robot quieto en la posición medida actual."""
        try:
            self.send(self.measured(), check=False)
        except RuntimeError:
            pass

    def start(self, set_speed: bool = True) -> None:
        """Espera el estado inicial y fija la velocidad de los servos."""
        if not self.wait_for_state(10.0):
            raise RuntimeError('No llegó /joint_states en 10 s. Lance primero: '
                               'ros2 launch pincher_lab5 lab5.launch.py')
        if set_speed:
            self.set_servo_speed()
            time.sleep(0.2)
        self.last_cmd = self.measured()
        self.get_logger().info(f'Posición inicial medida: {fmt_q(self.last_cmd)}')

    def close(self) -> None:
        self._executor.shutdown()
        self.destroy_node()


def init_robot(config_path: Optional[str] = None, node_name: str = 'pincher_lab5_client',
               args=None) -> LabRobot:
    rclpy.init(args=args)
    cfg = LabConfig.load(config_path)
    robot = LabRobot(cfg, node_name)
    robot.start()
    return robot


def shutdown_robot(robot: Optional[LabRobot]) -> None:
    if robot is not None:
        robot.close()
    if rclpy.ok():
        rclpy.shutdown()
