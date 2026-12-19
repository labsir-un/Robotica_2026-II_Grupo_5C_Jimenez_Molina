from collections import deque
import math
import os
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
from std_srvs.srv import Empty
# En ROS 2 Lyrical los mensajes y servicios de turtlesim están en turtlesim_msgs
from turtlesim_msgs.msg import Pose
from turtlesim_msgs.srv import SetPen, TeleportAbsolute


class TurtleController(Node):
    """Nodo que controla turtle1 desde el teclado."""

    LINEAR_SPEED = 2.0      # [unidades/s] velocidad lineal del control manual
    ANGULAR_SPEED = 1.5     # [rad/s] velocidad angular del control manual
    LOOP_PERIOD = 0.02      # [s] periodo del lazo de control (50 Hz)

    # Parámetros de las trayectorias automáticas (lazo abierto: v, w y t)
    FIG_LINEAR = 1.5        # [unidades/s] velocidad lineal al dibujar
    FIG_ANGULAR = 1.0       # [rad/s] velocidad angular en los giros
    SQUARE_SIDE = 3.0       # [unidades] lado del cuadrado
    TRIANGLE_SIDE = 3.5     # [unidades] lado del triángulo

    # Pose inicial de turtle1 en turtlesim (centro de la ventana)
    HOME = (5.544445, 5.544445, 0.0)

    # Lápiz: color y grosor usados cuando está activo
    PEN_COLOR = (255, 255, 255)
    PEN_WIDTH = 3

    # Trayectoria automática (tecla A)
    WORLD_MAX = 11.088889   # [unidades] tamaño de la ventana de turtlesim
    CENTER = WORLD_MAX / 2.0
    WALL_MARGIN = 1.5       # [unidades] distancia al borde que activa la evasión
    SAFE_MARGIN = 2.5       # [unidades] distancia al borde para salir de la evasión
    AUTO_LINEAR = 2.0       # [unidades/s] velocidad de crucero
    AUTO_WAVE_AMP = 0.8     # [rad/s] amplitud de la ondulación en crucero
    AUTO_WAVE_FREQ = 0.6    # [rad/s] frecuencia de la ondulación
    AUTO_KP_ANG = 3.0       # ganancia proporcional del giro de evasión
    AUTO_MAX_ANG = 2.5      # [rad/s] saturación de la velocidad angular
    AUTO_ALIGN_TOL = 0.15   # [rad] error de rumbo para volver a avanzar
    AUTO_DURATION = 40.0    # [s] duración de la trayectoria automática

    # Letras (teclas J y Z): tamaño de la caja de cada letra
    LETTER_W = 2.0          # [unidades] ancho
    LETTER_H = 3.0          # [unidades] alto
    LETTER_MARGIN = 0.8     # [unidades] margen mínimo a los bordes
    PEN_PAUSE = 0.2         # [s] espera para que turtlesim aplique set_pen/teleport

    def __init__(self):
        super().__init__('turtle_controller')

        # --- Comunicación ROS 2 ---
        self.cmd_pub = self.create_publisher(Twist, '/turtle1/cmd_vel', 10)
        self.pose = None
        self.create_subscription(Pose, '/turtle1/pose', self.pose_callback, 10)

        # Clientes de servicios de turtlesim
        self.teleport_cli = self.create_client(
            TeleportAbsolute, '/turtle1/teleport_absolute')
        self.pen_cli = self.create_client(SetPen, '/turtle1/set_pen')
        self.clear_cli = self.create_client(Empty, '/clear')
        self.pen_on = True

        # Estado de la trayectoria automática (tecla A)
        self.auto_active = False
        self.auto_avoiding = False
        self.auto_start = 0.0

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
            's': self.draw_square,
            't': self.draw_triangle,
            'r': self.reset_position,
            'p': self.toggle_pen,
            'a': self.start_auto,
            'j': self.draw_letter_j,
            'z': self.draw_letter_z,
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
                self.get_logger().info(f'Tecla recibida: {key}')
                action()

        # 2) Si la trayectoria automática está activa, tiene prioridad
        if self.auto_active:
            self.auto_step()
            return

        # 3) Ejecutar el paso 'move' en curso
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
        self.auto_active = False

    def print_help(self):
        self.get_logger().info(
            'Controles: flechas = mover | S = cuadrado | T = triángulo | '
            'R = reiniciar | P = lápiz | A = automático | J, Z = letras | Q = detener | Ctrl+C = salir')

    def call_service(self, client, request, on_done=None):
        """
        Llama un servicio de forma asíncrona (no bloquea el nodo).

        Si el servicio no está disponible o falla, lo informa en el log.
        on_done se ejecuta solo si la llamada terminó bien; sirve para
        encadenar llamadas que deben ocurrir en orden.
        """
        if not client.service_is_ready():
            self.get_logger().warn(
                f'Servicio {client.srv_name} no disponible. '
                '¿Está corriendo turtlesim_node?')
            return

        def _done(future):
            if future.exception() is not None:
                self.get_logger().error(
                    f'Error en {client.srv_name}: {future.exception()}')
            elif on_done is not None:
                on_done()

        client.call_async(request).add_done_callback(_done)

    def set_pen(self, on, on_done=None):
        """Activa (on=True) o levanta (on=False) el lápiz de turtle1."""
        req = SetPen.Request()
        req.r, req.g, req.b = self.PEN_COLOR
        req.width = self.PEN_WIDTH
        req.off = 0 if on else 1
        self.call_service(self.pen_cli, req, on_done)

    def add_line(self, length):
        """Agrega a la cola un avance recto de 'length' unidades."""
        self.steps.append(
            ('move', self.FIG_LINEAR, 0.0, length / self.FIG_LINEAR))

    def add_turn(self, angle):
        """Agrega a la cola un giro en sitio de 'angle' rad (+ = izquierda)."""
        w = math.copysign(self.FIG_ANGULAR, angle)
        self.steps.append(('move', 0.0, w, abs(angle) / self.FIG_ANGULAR))

    # ------------------------------------------------------------------
    # PARTE 3: acciones complementarias
    # ------------------------------------------------------------------
    def draw_square(self):
        """Tecla S: cuadrado de lado SQUARE_SIDE, girando a la izquierda."""
        self.cancel_routine()
        for _ in range(4):
            self.add_line(self.SQUARE_SIDE)
            self.add_turn(math.pi / 2)          # 90°
        self.get_logger().info('Dibujando cuadrado...')

    def draw_triangle(self):
        """
        Tecla T: triángulo equilátero de lado TRIANGLE_SIDE.

        Los ángulos internos son de 60°, por lo que en cada vértice la
        tortuga gira el ángulo externo: 180° - 60° = 120° (2π/3 rad).
        """
        self.cancel_routine()
        for _ in range(3):
            self.add_line(self.TRIANGLE_SIDE)
            self.add_turn(2 * math.pi / 3)      # 120°
        self.get_logger().info('Dibujando triángulo equilátero...')

    def reset_position(self):
        """
        Tecla R: devuelve turtle1 al centro y limpia el dibujo.

        No se usa el servicio /reset porque elimina todas las tortugas
        (incluida turtle2 de la parte 6). Secuencia encadenada:
        levantar lápiz -> teleport_absolute -> /clear -> restaurar lápiz.
        """
        self.cancel_routine()
        self.publish_cmd(0.0, 0.0)

        req = TeleportAbsolute.Request()
        req.x, req.y, req.theta = self.HOME

        def after_teleport():
            self.call_service(self.clear_cli, Empty.Request())
            self.set_pen(self.pen_on)
            self.get_logger().info('Posición reiniciada.')

        self.set_pen(False, on_done=lambda: self.call_service(
            self.teleport_cli, req, after_teleport))

    # ------------------------------------------------------------------
    # PARTE 4: trayectoria automática dentro de los límites
    # ------------------------------------------------------------------
    def start_auto(self):
        """Tecla A: inicia la trayectoria automática durante AUTO_DURATION s."""
        if self.pose is None:
            self.get_logger().warn('Aún no hay pose de turtle1; intenta de nuevo.')
            return
        self.cancel_routine()
        self.auto_active = True
        self.auto_avoiding = False
        self.auto_start = time.monotonic()
        self.get_logger().info(
            f'Trayectoria automática iniciada ({self.AUTO_DURATION:.0f} s). '
            'Q para detener.')

    def distance_to_wall(self):
        """Distancia mínima de turtle1 a cualquiera de los cuatro bordes."""
        x, y = self.pose.x, self.pose.y
        return min(x, y, self.WORLD_MAX - x, self.WORLD_MAX - y)

    @staticmethod
    def normalize_angle(angle):
        """Lleva un ángulo al intervalo [-pi, pi]."""
        return math.atan2(math.sin(angle), math.cos(angle))

    def auto_step(self):
        """
        Un ciclo (50 Hz) de la trayectoria automática.

        Modo crucero: avanza con velocidad angular senoidal (trayectoria
        ondulada).
        Modo evasión: si la tortuga queda a menos de WALL_MARGIN de un borde,
        se detiene, gira hacia el centro con un control proporcional y avanza
        hasta estar a más de SAFE_MARGIN del borde. Usar dos márgenes
        distintos (histéresis) evita que oscile en el límite.
        """
        elapsed = time.monotonic() - self.auto_start
        if elapsed > self.AUTO_DURATION or self.pose is None:
            self.auto_active = False
            self.publish_cmd(0.0, 0.0)
            self.get_logger().info('Trayectoria automática finalizada.')
            return

        wall = self.distance_to_wall()
        if wall < self.WALL_MARGIN:
            self.auto_avoiding = True
        elif wall > self.SAFE_MARGIN:
            self.auto_avoiding = False

        if self.auto_avoiding:
            # Rumbo deseado: apuntar al centro de la ventana
            target = math.atan2(self.CENTER - self.pose.y,
                                self.CENTER - self.pose.x)
            error = self.normalize_angle(target - self.pose.theta)
            w = max(-self.AUTO_MAX_ANG,
                    min(self.AUTO_MAX_ANG, self.AUTO_KP_ANG * error))
            # Solo avanza cuando ya está alineado con el centro
            v = self.AUTO_LINEAR if abs(error) < self.AUTO_ALIGN_TOL else 0.0
        else:
            v = self.AUTO_LINEAR
            w = self.AUTO_WAVE_AMP * math.sin(self.AUTO_WAVE_FREQ * elapsed)

        self.publish_cmd(v, w)

    # ------------------------------------------------------------------
    # PARTE 5: letras personalizadas
    # ------------------------------------------------------------------
    def add_wait(self, duration):
        """Agrega una pausa (velocidad cero) a la cola."""
        self.steps.append(('move', 0.0, 0.0, duration))

    def add_call(self, func):
        """Agrega a la cola una función que se ejecuta una sola vez."""
        self.steps.append(('call', func))

    def add_arc(self, radius, angle):
        """
        Agrega un arco de radio 'radius' que barre 'angle' rad.

        angle > 0: arco a la izquierda (antihorario).
        angle < 0: arco a la derecha (horario).
        Se cumple v = w * r, con v = FIG_LINEAR.
        """
        w = math.copysign(self.FIG_LINEAR / radius, angle)
        duration = abs(angle) * radius / self.FIG_LINEAR
        self.steps.append(('move', self.FIG_LINEAR, w, duration))

    def teleport(self, x, y, theta):
        """Llama a /turtle1/teleport_absolute (sin esperar respuesta)."""
        req = TeleportAbsolute.Request()
        req.x, req.y, req.theta = float(x), float(y), float(theta)
        self.call_service(self.teleport_cli, req)

    def prepare_letter(self, start_dx, start_dy):
        """
        Prepara el dibujo de una letra y devuelve su esquina inferior izquierda.

        La caja de la letra (LETTER_W x LETTER_H) se ubica con su esquina
        inferior izquierda (x0, y0) en la posición actual de turtle1, ajustada
        para que la letra quede completa dentro de la ventana. Luego encola:
        levantar lápiz -> teletransportar al punto inicial del trazo
        (x0 + start_dx, y0 + start_dy) mirando a la derecha (theta = 0) ->
        bajar lápiz. Así todas las letras arrancan con una orientación
        conocida, necesaria para el dibujo en lazo abierto.
        """
        self.cancel_routine()
        if self.pose is not None:
            x0, y0 = self.pose.x, self.pose.y
        else:
            x0, y0 = self.HOME[0], self.HOME[1]
        m = self.LETTER_MARGIN
        x0 = min(max(x0, m), self.WORLD_MAX - m - self.LETTER_W)
        y0 = min(max(y0, m), self.WORLD_MAX - m - self.LETTER_H)

        self.add_call(lambda: self.set_pen(False))
        self.add_wait(self.PEN_PAUSE)
        self.add_call(lambda: self.teleport(x0 + start_dx, y0 + start_dy, 0.0))
        self.add_wait(self.PEN_PAUSE)
        self.add_call(lambda: self.set_pen(True))
        self.add_wait(self.PEN_PAUSE)
        return x0, y0

    def finish_letter(self, name):
        """Restaura el estado del lápiz elegido con la tecla P."""
        self.add_call(lambda: self.set_pen(self.pen_on))
        self.add_call(lambda: self.get_logger().info(f'Letra {name} terminada.'))

    def draw_letter_j(self):
        """
        Tecla J: dibuja la letra J.

        Caja de W = 2 x H = 3. Trazo (coordenadas relativas a la esquina
        inferior izquierda de la caja):
          1. Barra superior: de (0, H) a (W, H).
          2. Regreso por la barra hasta (W/2, H) (giro de 180°).
          3. Tallo vertical: baja H - r, con r = W/4 = 0,5.
          4. Gancho: semicírculo horario de radio r que termina en (0, r)
             mirando hacia arriba.
        """
        w, h = self.LETTER_W, self.LETTER_H
        r = w / 4.0
        self.prepare_letter(0.0, h)
        self.add_line(w)                        # 1. barra superior
        self.add_turn(math.pi)                  # mira a la izquierda
        self.add_line(w / 2.0)                  # 2. regreso al centro
        self.add_turn(math.pi / 2)              # mira hacia abajo
        self.add_line(h - r)                    # 3. tallo
        self.add_arc(r, -math.pi)               # 4. gancho a la izquierda
        self.finish_letter('J')
        self.get_logger().info('Dibujando letra J...')

    def draw_letter_z(self):
        """
        Tecla Z: dibuja la letra Z.

        Caja de W = 2 x H = 3. Trazo (coordenadas relativas a la esquina
        inferior izquierda de la caja):
          1. Barra superior: de (0, H) a (W, H).
          2. Diagonal: de (W, H) a (0, 0). Longitud sqrt(W² + H²) = 3,61;
             rumbo atan2(-H, -W) = -123,7°, que se alcanza girando a la
             derecha desde el rumbo 0.
          3. Barra inferior: de (0, 0) a (W, 0), girando de vuelta +123,7°.
        """
        w, h = self.LETTER_W, self.LETTER_H
        diag_heading = math.atan2(-h, -w)       # -2,159 rad
        self.prepare_letter(0.0, h)
        self.add_line(w)                        # 1. barra superior
        self.add_turn(diag_heading)             # gira a la derecha 123,7°
        self.add_line(math.hypot(w, h))         # 2. diagonal
        self.add_turn(-diag_heading)            # vuelve a mirar a la derecha
        self.add_line(w)                        # 3. barra inferior
        self.finish_letter('Z')
        self.get_logger().info('Dibujando letra Z...')

    def toggle_pen(self):
        """Tecla P: alterna el estado del lápiz (dibuja / no dibuja)."""
        self.pen_on = not self.pen_on
        self.set_pen(self.pen_on)
        estado = 'activado' if self.pen_on else 'desactivado'
        self.get_logger().info(f'Lápiz {estado}.')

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
        """Lee una tecla directamente del descriptor de la terminal.

        Se usa os.read() y no sys.stdin.read(): sys.stdin tiene un búfer
        interno de Python que se "traga" los bytes de las flechas
        (ESC [ A/B/C/D) y hace que select() ya no los vea.
        """
        data = os.read(self.fd, 1)
        if data == b'\x1b':
            # Las flechas llegan como 3 bytes: ESC [ A/B/C/D
            r, _, _ = select.select([self.fd], [], [], 0.05)
            if r:
                data += os.read(self.fd, 2)
            return {b'\x1b[A': 'UP', b'\x1b[B': 'DOWN',
                    b'\x1b[C': 'RIGHT', b'\x1b[D': 'LEFT'}.get(data)
        return data.decode(errors='ignore').lower()

    def listen_keyboard(self):
        """Hilo secundario: lee el teclado sin bloquear rclpy.spin()."""
        try:
            tty.setcbreak(self.fd)
            while rclpy.ok() and self.running:
                r, _, _ = select.select([self.fd], [], [], 0.1)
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