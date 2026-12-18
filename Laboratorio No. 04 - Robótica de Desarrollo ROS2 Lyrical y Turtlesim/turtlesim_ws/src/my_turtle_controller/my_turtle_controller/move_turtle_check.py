import select
import sys
import termios
import threading
import time
import tty

from geometry_msgs.msg import Twist
import rclpy
from rclpy.node import Node


class TurtleController(Node):

    def __init__(self):
        super().__init__('turtle_controller')
        self.publisher_ = self.create_publisher(Twist, '/turtle1/cmd_vel', 10)
        self.drawing_circle = False
        self.lock = threading.Lock()

        # Hilo secundario para escuchar el teclado sin bloquear rclpy.spin()
        self.running = True
        self.key_thread = threading.Thread(target=self.listen_keyboard, daemon=True)
        self.key_thread.start()
        self.get_logger().info('Listo. Presiona "c" para hacer un círculo completo.')

    def stop_turtle(self):
        msg = Twist()
        self.publisher_.publish(msg)

    def draw_full_circle(self, linear_x=2.0, angular_z=1.0):
        with self.lock:
            if self.drawing_circle:
                return
            self.drawing_circle = True

        duration = (2.0 * 3.141592653589793) / abs(angular_z)
        self.get_logger().info(f'Dibujando círculo completo ({duration:.2f} s)...')

        msg = Twist()
        msg.linear.x = float(linear_x)
        msg.angular.z = float(angular_z)

        start_time = time.monotonic()
        rate_period = 0.05  # 20 Hz para movimiento suave en turtlesim

        while rclpy.ok() and (time.monotonic() - start_time) < duration:
            self.publisher_.publish(msg)
            time.sleep(rate_period)

        self.stop_turtle()
        self.get_logger().info('Círculo completado.')

        with self.lock:
            self.drawing_circle = False

    def listen_keyboard(self):
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)
            while rclpy.ok() and self.running:
                rlist, _, _ = select.select([sys.stdin], [], [], 0.1)
                if rlist:
                    key = sys.stdin.read(1)
                    if key.lower() == 'c':
                        threading.Thread(
                            target=self.draw_full_circle, daemon=True
                        ).start()
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)

    def destroy_node(self):
        self.running = False
        self.stop_turtle()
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
        rclpy.shutdown()


if __name__ == '__main__':
    main()