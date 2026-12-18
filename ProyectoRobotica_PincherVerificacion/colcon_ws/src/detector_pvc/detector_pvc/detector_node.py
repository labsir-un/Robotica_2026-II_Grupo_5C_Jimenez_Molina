import json
import threading
import time

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge

CLASES = ['tee', 'codo', 'union']
COLORES = {'tee': (255, 150, 0), 'codo': (0, 0, 255), 'union': (0, 230, 0)}  # BGR


class DetectorPVC(Node):
    def __init__(self):
        super().__init__('detector_pvc')
        self.declare_parameter('modelo', '/home/pincher/modelos/pvc/best.onnx')
        self.declare_parameter('confianza', 0.5)
        self.declare_parameter('imgsz', 640)          # debe coincidir con el imgsz con que se exporto el ONNX
        ruta = self.get_parameter('modelo').value
        self.conf = float(self.get_parameter('confianza').value)
        self.size = int(self.get_parameter('imgsz').value)

        cv2.setNumThreads(4)                           # usar los 4 nucleos de la Raspberry
        self.net = cv2.dnn.readNetFromONNX(ruta)
        self.bridge = CvBridge()

        # Estado compartido entre el hilo de la camara y el hilo de deteccion
        self.lock = threading.Lock()
        self.ultimo_frame = None
        self.piezas = []
        self.ms = 0.0
        self.hay_frame_nuevo = threading.Event()

        self.sub = self.create_subscription(Image, '/image_raw', self.callback, 1)
        self.pub_img = self.create_publisher(Image, '/image_detecciones', 1)
        self.pub_det = self.create_publisher(String, '/detecciones', 10)

        # La deteccion corre en su propio hilo: el video no espera al modelo
        self.hilo = threading.Thread(target=self.bucle_deteccion, daemon=True)
        self.hilo.start()
        self.get_logger().info(f'Modelo cargado: {ruta} (imgsz={self.size})')

    def detectar(self, img):
        s = self.size
        h, w = img.shape[:2]
        r = min(s / h, s / w)
        nw, nh = round(w * r), round(h * r)
        dx, dy = (s - nw) // 2, (s - nh) // 2
        lienzo = np.full((s, s, 3), 114, np.uint8)
        lienzo[dy:dy + nh, dx:dx + nw] = cv2.resize(img, (nw, nh))

        self.net.setInput(cv2.dnn.blobFromImage(lienzo, 1 / 255.0, (s, s), swapRB=True))
        cand = self.net.forward()[0].T
        clase = cand[:, 4:].argmax(1)
        conf = cand[:, 4:].max(1)
        ok = conf > self.conf
        cand, clase, conf = cand[ok], clase[ok], conf[ok]
        cajas = [[(cx - bw / 2 - dx) / r, (cy - bh / 2 - dy) / r, bw / r, bh / r]
                 for cx, cy, bw, bh in cand[:, :4]]

        piezas = []
        if cajas:
            for i in np.array(cv2.dnn.NMSBoxes(cajas, conf.tolist(), self.conf, 0.5)).flatten():
                x, y, bw, bh = cajas[i]
                piezas.append({
                    'clase': CLASES[int(clase[i])],
                    'confianza': round(float(conf[i]), 2),
                    'caja': [int(x), int(y), int(x + bw), int(y + bh)],
                    'centro': [int(x + bw / 2), int(y + bh / 2)],
                })
        return piezas

    def bucle_deteccion(self):
        while rclpy.ok():
            if not self.hay_frame_nuevo.wait(timeout=0.5):
                continue
            self.hay_frame_nuevo.clear()
            with self.lock:
                img = self.ultimo_frame
            if img is None:
                continue
            t0 = time.time()
            piezas = self.detectar(img)
            ms = (time.time() - t0) * 1000
            with self.lock:
                self.piezas, self.ms = piezas, ms
            self.pub_det.publish(String(data=json.dumps(piezas)))

    def callback(self, msg):
        img = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
        with self.lock:
            self.ultimo_frame = img.copy()     # copia limpia para el detector
            piezas, ms = self.piezas, self.ms
        self.hay_frame_nuevo.set()

        # Dibujar las ultimas detecciones sobre CADA imagen de la camara
        for p in piezas:
            x0, y0, x1, y1 = p['caja']
            c = COLORES[p['clase']]
            cv2.rectangle(img, (x0, y0), (x1, y1), c, 2)
            cv2.circle(img, tuple(p['centro']), 3, c, -1)
            cv2.putText(img, f"{p['clase']} {p['confianza']:.2f}", (x0, max(12, y0 - 4)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, c, 2)
        hz = 1000 / ms if ms > 0 else 0
        cv2.putText(img, f'{len(piezas)} piezas | deteccion {ms:.0f} ms ({hz:.1f}/s)', (10, 470),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

        salida = self.bridge.cv2_to_imgmsg(img, 'bgr8')
        salida.header = msg.header
        self.pub_img.publish(salida)


def main():
    rclpy.init()
    nodo = DetectorPVC()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    nodo.destroy_node()
    rclpy.try_shutdown()
