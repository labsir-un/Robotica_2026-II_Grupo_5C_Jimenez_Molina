"""Ejecutar en la Raspberry. Publica exclusivamente el estado local de inspección."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from proceso import Registro


def main():
    import rclpy
    from rclpy.node import Node
    from std_msgs.msg import String

    rclpy.init()
    nodo = Node("hmi_observador_pvc")
    ruta = Path.home() / "inspecciones_pincher.sqlite3"
    registro = Registro(ruta)
    lock = threading.Lock()

    def leer(msg):
        with lock:
            registro.observar(msg.data)

    def leer_entrega(msg):
        with lock:
            registro.observar_entrega(msg.data)

    class Consulta(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/estado":
                self.send_error(404)
                return
            with lock:
                datos = json.dumps(registro.estado()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)

        def log_message(self, *args):
            pass

    nodo.create_subscription(String, "/estado_piezas", leer, 1)
    nodo.create_subscription(String, "/rutina/pieza_entregada", leer_entrega, 10)
    with ThreadingHTTPServer(("127.0.0.1", 8765), Consulta) as servidor:
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        nodo.get_logger().info(f"HMI en localhost:8765 · Historial en {ruta}")
        try:
            rclpy.spin(nodo)
        except KeyboardInterrupt:
            pass
        finally:
            servidor.shutdown()
            nodo.destroy_node()
            registro.db.close()
            rclpy.try_shutdown()


if __name__ == "__main__":
    main()
