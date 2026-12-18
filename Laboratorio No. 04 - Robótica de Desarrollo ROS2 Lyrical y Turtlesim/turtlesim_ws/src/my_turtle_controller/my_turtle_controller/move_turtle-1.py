"""
move_turtle.py - Laboratorio 04 Robótica 2026-II (ROS 2 Lyrical Luth / turtlesim).

PARTE 2: estructura base del nodo controlador de turtle1.
    - Lectura del teclado en un hilo secundario (sin turtle_teleop_key).
    - Control manual con flechas.
    - Tecla Q: detención total.
    - Motor de pasos no bloqueante (cola de pasos ejecutada por un timer),
      que se reutiliza en las partes siguientes para figuras y letras.
"""

from collections import deque
import queue
import select
import sys
import termios
import threading
import time
import tty

from geometry_msgs.msg import Twist
import rclpy
from rclpy.node import Node
from turtlesim.msg import Pose


class TurtleController(Node):
    """Nodo que controla turtle1 desde el teclado."""

    LINEAR_SPEED = 2.0      # [unidades/s] velocidad lineal del control manual
    ANGULAR_SPEED = 1.5     # [rad/s] velocidad angular del control manual
    LOOP_PERIOD = 0.05      # [s] periodo del lazo de control (20 Hz)

    def __init__(self):
        super().__init__('turtle_controller')

        # --- Comunicación ROS 2 ---
        self.cmd_pub = self.create_publisher(Twist, '/turtle1/cmd_vel', 10)
        self.pose = None
        self.create_subscription(Pose, '/turtle1/pose', self.pose_callback, 10)

        # --- Motor de pasos no bloqueante ---
        # Cada paso es una tupla:
        #   ('move', v_lineal, v_angular, duracion)  -> publica cmd_vel un tiempo
        #   ('call', funcion)                          -> ejecuta una función una vez
        self.steps = deque()
        self.current_move = None    # (v, w) del paso 'move' en curso
        self.move_end_time = 0.0

        # --- Teclado ---
        # El hilo solo lee teclas y las deja en una cola; el procesamiento
        # se hace en el timer, dentro del executor de rclpy.
        self.key_queue = queue.Queue()
        self.key_bindings = {
            'UP': self.move_forward,
            'DOWN': self.move_backward,
            'LEFT': self.turn_left,
            'RIGHT': self.turn_right,
            'q': self.stop_all,
        }
        self.running = True
        self.fd = sys.stdin.fileno()
        self.old_term = termios.tcgetattr(self.fd)
        self.key_thread = threading.Thread(target=self.listen_keyboard, daemon=True)
        self.key_thread.start()

        self.timer = self.create_timer(self.LOOP_PERIOD, self.control_loop)
        self.print_help()

    # ------------------------------------------------------------------
    # Callbacks
    # ------------------------------------------------------------------
    def pose_callback(self, msg):
        """Guarda la última pose recibida de turtle1."""
        self.pose = msg

    def control_loop(self):
        """Lazo periódico: atiende teclas y ejecuta la cola de pasos."""
        # 1) Procesar teclas pendientes
        while not self.key_queue.empty():
            key = self.key_queue.get()
            action = self.key_bindings.get(key)
            if action is not None:
                action()

        # 2) Ejecutar el paso 'move' en curso
        now = time.monotonic()
        if self.current_move is not None:
            if now < self.move_end_time:
                self.publish_cmd(*self.current_move)
                return
            self.current_move = None
            self.publish_cmd(0.0, 0.0)

        # 3) Tomar el siguiente paso de la cola
        while self.steps:
            step = self.steps.popleft()
            if step[0] == 'move':
                _, v, w, duration = step
                self.current_move = (v, w)
                self.move_end_time = now + duration
                self.publish_cmd(v, w)
                return
            if step[0] == 'call':
                step[1]()

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------
    def publish_cmd(self, linear, angular):
        """Publica un Twist en /turtle1/cmd_vel."""
        msg = Twist()
        msg.linear.x = float(linear)
        msg.angular.z = float(angular)
        self.cmd_pub.publish(msg)

    def cancel_routine(self):
        """Cancela cualquier trayectoria automática en curso."""
        self.steps.clear()
        self.current_move = None

    def print_help(self):
        self.get_logger().info(
            'Controles: flechas = mover | Q = detener | Ctrl+C = salir')

    # ------------------------------------------------------------------
    # Control manual (flechas). Cada pulsación cancela rutinas automáticas
    # y publica un comando; turtlesim lo aplica durante ~1 s.
    # ------------------------------------------------------------------
    def move_forward(self):
        self.cancel_routine()
        self.publish_cmd(self.LINEAR_SPEED, 0.0)

    def move_backward(self):
        self.cancel_routine()
        self.publish_cmd(-self.LINEAR_SPEED, 0.0)

    def turn_left(self):
        self.cancel_routine()
        self.publish_cmd(0.0, self.ANGULAR_SPEED)

    def turn_right(self):
        self.cancel_routine()
        self.publish_cmd(0.0, -self.ANGULAR_SPEED)

    def stop_all(self):
        """Tecla Q: vacía la cola y publica velocidad cero."""
        self.cancel_routine()
        self.publish_cmd(0.0, 0.0)
        self.get_logger().info('Tortuga detenida.')

    # ------------------------------------------------------------------
    # Teclado
    # ------------------------------------------------------------------
    def read_key(self):
        """Lee una tecla; traduce las flechas (secuencias ESC [ A/B/C/D)."""
        ch = sys.stdin.read(1)
        if ch == '\x1b':
            seq = ''
            for _ in range(2):
                r, _, _ = select.select([sys.stdin], [], [], 0.01)
                if r:
                    seq += sys.stdin.read(1)
            return {'[A': 'UP', '[B': 'DOWN',
                    '[C': 'RIGHT', '[D': 'LEFT'}.get(seq)
        return ch.lower()

    def listen_keyboard(self):
        """Hilo secundario: lee el teclado sin bloquear rclpy.spin()."""
        try:
            tty.setcbreak(self.fd)
            while rclpy.ok() and self.running:
                r, _, _ = select.select([sys.stdin], [], [], 0.1)
                if r:
                    key = self.read_key()
                    if key:
                        self.key_queue.put(key)
        except Exception as error:  # noqa: BLE001
            self.get_logger().error(f'Error leyendo el teclado: {error}')
        finally:
            self.restore_terminal()

    def restore_terminal(self):
        termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_term)

    def destroy_node(self):
        """Finalización segura: detiene la tortuga y restaura la terminal."""
        self.running = False
        self.cancel_routine()
        self.publish_cmd(0.0, 0.0)
        self.restore_terminal()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = TurtleController()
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
