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

CLASES = ['tee', 'codo', 'union', 'tubo', 'danado']
PIEZAS = {'union': ('R1', 2), 'tee': ('R2', 3), 'codo': ('R3', 2)}   # pieza -> (receta, tubos requeridos)
COLOR_ESTADO = {'aprobado': (0, 200, 0), 'reproceso': (0, 220, 255), 'rechazado': (0, 0, 255)}  # BGR


def se_tocan(a, b, margen):
    """True si la caja b toca la caja a agrandada 'margen' pixeles."""
    return not (b[2] < a[0] - margen or b[0] > a[2] + margen or
                b[3] < a[1] - margen or b[1] > a[3] + margen)


def evaluar(detecciones, margen=12):
    """Agrupa tubos y danos con su pieza y decide el estado de cada pieza."""
    piezas = [d for d in detecciones if d['clase'] in PIEZAS]
    tubos = [d for d in detecciones if d['clase'] == 'tubo']
    danos = [d for d in detecciones if d['clase'] == 'danado']
    resultado = []
    for p in piezas:
        receta, requeridos = PIEZAS[p['clase']]
        suyos = [t for t in tubos if se_tocan(p['caja'], t['caja'], margen)]
        n_tubos = len(suyos)
        danada = any(se_tocan(p['caja'], d['caja'], 2) for d in danos)
        if danada or n_tubos == 0:
            estado = 'rechazado'
        elif n_tubos >= requeridos:
            estado = 'aprobado'
        else:
            estado = 'reproceso'
        x0, y0, x1, y1 = p['caja']
        resultado.append({'receta': receta, 'pieza': p['clase'], 'tubos': n_tubos,
                          'requeridos': requeridos, 'danado': danada, 'estado': estado,
                          'confianza': p['confianza'], 'caja': p['caja'],
                          'centro': [(x0 + x1) // 2, (y0 + y1) // 2],
                          # centros de los tubos de esta pieza: sirven para calcular su angulo
                          'tubos_centros': [[(t['caja'][0] + t['caja'][2]) / 2,
                                             (t['caja'][1] + t['caja'][3]) / 2] for t in suyos]})
    return resultado


class EvaluadorRecetas(Node):
    def __init__(self):
        super().__init__('evaluador_recetas')
        self.declare_parameter('modelo', '/home/pincher/modelos/recetas/best.onnx')
        self.declare_parameter('confianza', 0.5)
        self.declare_parameter('imgsz', 640)
        self.declare_parameter('margen', 12)   # pixeles para decidir si un tubo esta pegado a la pieza
        ruta = self.get_parameter('modelo').value
        self.conf = float(self.get_parameter('confianza').value)
        self.size = int(self.get_parameter('imgsz').value)
        self.margen = int(self.get_parameter('margen').value)

        cv2.setNumThreads(4)
        self.net = cv2.dnn.readNetFromONNX(ruta)
        self.bridge = CvBridge()
        self.lock = threading.Lock()
        self.ultimo_frame = None
        self.detecciones, self.estados, self.ms = [], [], 0.0
        self.hay_frame_nuevo = threading.Event()

        self.sub = self.create_subscription(Image, '/image_raw', self.callback, 1)
        self.pub_img = self.create_publisher(Image, '/image_recetas', 1)
        self.pub_est = self.create_publisher(String, '/estado_piezas', 10)
        threading.Thread(target=self.bucle_deteccion, daemon=True).start()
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
        cand = self.net.forward()[0].T                   # (N, 4 + numero de clases)
        clase = cand[:, 4:].argmax(1)
        conf = cand[:, 4:].max(1)
        ok = conf > self.conf
        cand, clase, conf = cand[ok], clase[ok], conf[ok]
        cajas = [[(cx - bw / 2 - dx) / r, (cy - bh / 2 - dy) / r, bw / r, bh / r]
                 for cx, cy, bw, bh in cand[:, :4]]
        dets = []
        if cajas:
            # NMS por clase: un tubo pegado a una pieza no debe borrar a la pieza
            idx = cv2.dnn.NMSBoxesBatched(cajas, conf.tolist(), clase.tolist(), self.conf, 0.5)
            for i in np.array(idx).flatten():
                x, y, bw, bh = cajas[i]
                dets.append({'clase': CLASES[int(clase[i])], 'confianza': round(float(conf[i]), 2),
                             'caja': [int(x), int(y), int(x + bw), int(y + bh)]})
        return dets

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
            dets = self.detectar(img)
            estados = evaluar(dets, self.margen)
            ms = (time.time() - t0) * 1000
            with self.lock:
                self.detecciones, self.estados, self.ms = dets, estados, ms
            self.pub_est.publish(String(data=json.dumps(estados)))

    def callback(self, msg):
        img = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
        with self.lock:
            self.ultimo_frame = img.copy()
            dets, estados, ms = self.detecciones, self.estados, self.ms
        self.hay_frame_nuevo.set()

        for d in dets:                                   # tubos y danos en fino
            x0, y0, x1, y1 = d['caja']
            if d['clase'] == 'tubo':
                cv2.rectangle(img, (x0, y0), (x1, y1), (255, 0, 255), 1)
            elif d['clase'] == 'danado':
                cv2.rectangle(img, (x0, y0), (x1, y1), (0, 140, 255), 1)
        for e in estados:                                # pieza con su veredicto
            x0, y0, x1, y1 = e['caja']
            c = COLOR_ESTADO[e['estado']]
            cv2.rectangle(img, (x0, y0), (x1, y1), c, 2)
            for tx, ty in e.get('tubos_centros', []):     # linea centro -> cada tubo
                cv2.line(img, tuple(e['centro']), (int(tx), int(ty)), (255, 0, 255), 1)
            txt = f"{e['receta']} {e['estado'].upper()} ({e['tubos']}/{e['requeridos']})"
            if e['danado']:
                txt += ' DANADO'
            cv2.putText(img, txt, (x0, max(14, y0 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 4)
            cv2.putText(img, txt, (x0, max(14, y0 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, c, 2)
        cv2.putText(img, f'{len(estados)} piezas | {ms:.0f} ms', (10, 470),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        out = self.bridge.cv2_to_imgmsg(img, 'bgr8')
        out.header = msg.header
        self.pub_img.publish(out)


def main():
    rclpy.init()
    nodo = EvaluadorRecetas()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    nodo.destroy_node()
    rclpy.try_shutdown()
