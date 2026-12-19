import math

from geometry_msgs.msg import Twist
import rclpy
from rclpy.node import Node
from turtlesim_msgs.msg import Pose
from turtlesim_msgs.srv import SetPen, Spawn


class TurtleFollower(Node):
    """Nodo que crea turtle2 y la hace seguir a turtle1."""

    LEADER = 'turtle1'
    FOLLOWER = 'turtle2'
    SPAWN_POSE = (1.5, 1.5, 0.0)    # posición inicial de turtle2

    LOOP_PERIOD = 0.02      # [s] lazo de control a 50 Hz
    STOP_DISTANCE = 1.0     # [unidades] distancia a la que turtle2 se detiene
    KP_LINEAR = 1.2         # ganancia proporcional de la velocidad lineal
    KP_ANGULAR = 4.0        # ganancia proporcional de la velocidad angular
    MAX_LINEAR = 2.5        # [unidades/s] saturación de la velocidad lineal
    MAX_ANGULAR = 3.0       # [rad/s] saturación de la velocidad angular

    PEN_COLOR = (255, 140, 0)   # trazo naranja para distinguir a turtle2
    PEN_WIDTH = 2

    def __init__(self):
        super().__init__('turtle_follower')

        self.leader_pose = None
        self.follower_pose = None
        self.follower_ready = False

        # --- Comunicación ROS 2 ---
        self.create_subscription(
            Pose, f'/{self.LEADER}/pose', self.leader_callback, 10)
        self.create_subscription(
            Pose, f'/{self.FOLLOWER}/pose', self.follower_callback, 10)
        self.cmd_pub = self.create_publisher(
            Twist, f'/{self.FOLLOWER}/cmd_vel', 10)

        self.spawn_cli = self.create_client(Spawn, '/spawn')
        self.pen_cli = self.create_client(SetPen, f'/{self.FOLLOWER}/set_pen')

        # Se intenta crear turtle2 cuando /spawn esté disponible, sin
        # bloquear el nodo con wait_for_service().
        self.spawn_requested = False
        self.spawn_timer = self.create_timer(0.5, self.try_spawn)

        self.control_timer = self.create_timer(self.LOOP_PERIOD, self.control_loop)
        self.get_logger().info('Seguidor iniciado. Esperando a turtlesim...')

    # ------------------------------------------------------------------
    # Creación de turtle2 (servicio /spawn)
    # ------------------------------------------------------------------
    def try_spawn(self):
        """Llama /spawn una sola vez, cuando el servicio esté listo."""
        if self.spawn_requested:
            return
        if not self.spawn_cli.service_is_ready():
            self.get_logger().info(
                'Esperando el servicio /spawn...', throttle_duration_sec=3.0)
            return

        self.spawn_requested = True
        req = Spawn.Request()
        req.x, req.y, req.theta = self.SPAWN_POSE
        req.name = self.FOLLOWER
        self.spawn_cli.call_async(req).add_done_callback(self.spawn_done)

    def spawn_done(self, future):
        """
        Respuesta de /spawn.

        Si turtle2 ya existía (por ejemplo, al relanzar este nodo),
        turtlesim no la crea y responde con un nombre vacío; en ese caso
        se reutiliza la tortuga existente en lugar de detener el programa.
        """
        self.spawn_timer.cancel()
        if future.exception() is not None:
            self.get_logger().error(f'Error llamando /spawn: {future.exception()}')
        elif not future.result().name:
            self.get_logger().warn(
                f'{self.FOLLOWER} ya existe; se reutiliza la tortuga actual.')
        else:
            self.get_logger().info(f'{future.result().name} creada.')
        self.follower_ready = True
        # El servicio /turtle2/set_pen aparece justo después del spawn;
        # se reintenta con un timer para no bloquear el nodo.
        self.pen_timer = self.create_timer(0.2, self.set_follower_pen)

    def set_follower_pen(self):
        """Cambia el color del lápiz de turtle2 (servicio set_pen)."""
        if not self.pen_cli.service_is_ready():
            return
        self.pen_timer.cancel()
        req = SetPen.Request()
        req.r, req.g, req.b = self.PEN_COLOR
        req.width = self.PEN_WIDTH
        req.off = 0
        self.pen_cli.call_async(req)

    # ------------------------------------------------------------------
    # Suscripciones
    # ------------------------------------------------------------------
    def leader_callback(self, msg):
        self.leader_pose = msg

    def follower_callback(self, msg):
        self.follower_pose = msg

    # ------------------------------------------------------------------
    # Lazo de seguimiento
    # ------------------------------------------------------------------
    @staticmethod
    def normalize_angle(angle):
        """Lleva un ángulo al intervalo [-pi, pi]."""
        return math.atan2(math.sin(angle), math.cos(angle))

    @staticmethod
    def clamp(value, limit):
        return max(-limit, min(limit, value))

    def control_loop(self):
        """
        Control proporcional de turtle2 hacia turtle1 (50 Hz).

            dx = x1 - x2,  dy = y1 - y2
            d = sqrt(dx² + dy²)                 distancia relativa
            alpha = atan2(dy, dx)               dirección hacia turtle1
            e_theta = alpha - theta2            orientación relativa
            w = Kw * e_theta
            v = Kv * (d - d_stop) * max(cos(e_theta), 0)

        El factor cos(e_theta) hace que turtle2 primero se oriente y luego
        avance; si está de espaldas al líder (|e_theta| > 90°) solo gira.
        Al llegar a d_stop se detiene para no chocar con turtle1.
        """
        if not self.follower_ready or self.leader_pose is None \
                or self.follower_pose is None:
            return

        dx = self.leader_pose.x - self.follower_pose.x
        dy = self.leader_pose.y - self.follower_pose.y
        distance = math.hypot(dx, dy)
        heading_error = self.normalize_angle(
            math.atan2(dy, dx) - self.follower_pose.theta)

        msg = Twist()
        if distance > self.STOP_DISTANCE:
            v = self.KP_LINEAR * (distance - self.STOP_DISTANCE)
            v *= max(math.cos(heading_error), 0.0)
            msg.linear.x = self.clamp(v, self.MAX_LINEAR)
            msg.angular.z = self.clamp(
                self.KP_ANGULAR * heading_error, self.MAX_ANGULAR)
        self.cmd_pub.publish(msg)

        self.get_logger().debug(
            f'd = {distance:.2f}, e_theta = {math.degrees(heading_error):.1f}°')

    def destroy_node(self):
        """Finalización segura: detiene a turtle2."""
        self.cmd_pub.publish(Twist())
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = TurtleFollower()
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