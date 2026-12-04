"""Pruebas del publicador con un servidor falso de Instagram (no toca la API real).

Ejecutar:  python3 -m unittest discover tests
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
ZONA = ZoneInfo("America/Mexico_City")


class Falso(BaseHTTPRequestHandler):
    llamadas = []
    estados = []          # status_code que va devolviendo el contenedor
    falla_publicar = False

    def log_message(self, *a):
        pass

    def _json(self, codigo, datos):
        cuerpo = json.dumps(datos).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_HEAD(self):
        self.llamadas.append(("HEAD", self.path, None))
        existe = self.path.startswith("/videos/ok")
        self.send_response(200 if existe else 404)
        self.send_header("Content-Type", "video/mp4")
        self.end_headers()

    def do_GET(self):
        self.llamadas.append(("GET", self.path, self.headers.get("Authorization")))
        if self.path.startswith("/v25.0/me"):
            return self._json(200, {"user_id": "1784", "username": "lanaclara.mx"})
        if self.path.startswith("/v25.0/C1"):
            codigo = self.estados.pop(0) if self.estados else "FINISHED"
            return self._json(200, {"status_code": codigo, "status": codigo})
        if self.path.startswith("/v25.0/M1"):
            return self._json(200, {"permalink": "https://www.instagram.com/reel/abc/"})
        if "content_publishing_limit" in self.path:
            return self._json(200, {"data": [{"quota_usage": 1, "config": {"quota_total": 50}}]})
        self._json(404, {"error": {"message": "no existe"}})

    def do_POST(self):
        datos = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.llamadas.append(("POST", self.path, datos))
        if self.path == "/v25.0/1784/media":
            return self._json(200, {"id": "C1"})
        if self.path == "/v25.0/1784/media_publish":
            if Falso.falla_publicar:
                return self._json(400, {"error": {"message": "Media ID is not available", "code": 9007}})
            return self._json(200, {"id": "M1"})
        self._json(404, {"error": {"message": "no existe"}})


class PruebasPublicador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor = HTTPServer(("127.0.0.1", 0), Falso)
        cls.url = f"http://127.0.0.1:{cls.servidor.server_port}"
        threading.Thread(target=cls.servidor.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()

    def setUp(self):
        Falso.llamadas, Falso.estados, Falso.falla_publicar = [], [], False
        self.dir = Path(tempfile.mkdtemp())
        shutil.copy(RAIZ / "publicar.py", self.dir)
        (self.dir / "videos").mkdir()
        for nombre in ("ok-1.mp4", "ok-2.mp4", "nolisto.mp4"):
            (self.dir / "videos" / nombre).write_bytes(b"x")

    def tearDown(self):
        shutil.rmtree(self.dir)

    def calendario(self, entradas):
        (self.dir / "calendario.json").write_text(json.dumps(entradas), encoding="utf-8")

    def correr(self, *args, token="TOKEN-SECRETO"):
        env = dict(os.environ, GRAPH_HOST=self.url, VIDEO_BASE_URL=self.url,
                   IG_TOKEN=token, ESPERA_ESTADO_SEG="0")
        env.pop("GITHUB_ACTIONS", None)
        r = subprocess.run([sys.executable, str(self.dir / "publicar.py"), *args],
                           env=env, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def publicados(self):
        p = self.dir / "publicados.json"
        return json.loads(p.read_text()) if p.exists() else {}

    @staticmethod
    def hace(minutos):
        return (datetime.now(ZONA) - timedelta(minutes=minutos)).strftime("%Y-%m-%d %H:%M")

    def posts(self, ruta):
        return [c for c in Falso.llamadas if c[0] == "POST" and c[1] == ruta]

    def test_publica_lo_que_toca_y_no_lo_futuro(self):
        self.calendario([
            {"fecha": self.hace(5), "video": "videos/ok-1.mp4", "descripcion": "Hola #lanaclara"},
            {"fecha": self.hace(-60), "video": "videos/ok-2.mp4", "descripcion": "Mañana"},
        ])
        Falso.estados = ["IN_PROGRESS", "FINISHED"]
        codigo, salida = self.correr()
        self.assertEqual(codigo, 0, salida)
        media = self.posts("/v25.0/1784/media")
        self.assertEqual(len(media), 1)
        self.assertEqual(media[0][2]["media_type"], "REELS")
        self.assertEqual(media[0][2]["video_url"], f"{self.url}/videos/ok-1.mp4")
        self.assertEqual(media[0][2]["caption"], "Hola #lanaclara")
        self.assertEqual(self.posts("/v25.0/1784/media_publish")[0][2], {"creation_id": "C1"})
        pub = self.publicados()
        self.assertEqual(pub["ok-1"]["media_id"], "M1")
        self.assertIn("instagram.com/reel", pub["ok-1"]["enlace"])
        self.assertNotIn("ok-2", pub)
        # El token va en la cabecera, nunca en la URL ni en la salida
        self.assertTrue(all("TOKEN-SECRETO" not in c[1] for c in Falso.llamadas))
        self.assertNotIn("TOKEN-SECRETO", salida)

    def test_no_repite_lo_ya_publicado(self):
        self.calendario([{"fecha": self.hace(5), "video": "videos/ok-1.mp4", "descripcion": "x"}])
        self.correr()
        Falso.llamadas = []
        codigo, salida = self.correr()
        self.assertEqual(codigo, 0, salida)
        self.assertEqual(self.posts("/v25.0/1784/media"), [])
        self.assertIn("Nada que publicar", salida)

    def test_no_publica_si_paso_mucho_tiempo(self):
        self.calendario([{"fecha": self.hace(60 * 30), "video": "videos/ok-1.mp4", "descripcion": "x"}])
        codigo, salida = self.correr()
        self.assertEqual(codigo, 0, salida)
        self.assertEqual(self.posts("/v25.0/1784/media"), [])
        self.assertIn("cámbiale la fecha", salida)

    def test_espera_si_el_video_no_esta_en_linea(self):
        self.calendario([{"fecha": self.hace(5), "video": "videos/nolisto.mp4", "descripcion": "x"}])
        codigo, salida = self.correr()
        self.assertEqual(codigo, 0, salida)
        self.assertEqual(self.posts("/v25.0/1784/media"), [])
        self.assertEqual(self.publicados(), {})

    def test_error_de_instagram_se_reintenta_maximo_3_veces(self):
        self.calendario([{"fecha": self.hace(5), "video": "videos/ok-1.mp4", "descripcion": "x"}])
        Falso.falla_publicar = True
        for intento in (1, 2, 3):
            codigo, salida = self.correr()
            self.assertEqual(codigo, 1)
            self.assertEqual(self.publicados()["ok-1"]["intentos"], intento)
        self.assertIn("Media ID is not available", salida)
        Falso.llamadas = []
        codigo, salida = self.correr()
        self.assertEqual(codigo, 0, salida)
        self.assertEqual(self.posts("/v25.0/1784/media"), [])

    def test_video_rechazado(self):
        self.calendario([{"fecha": self.hace(5), "video": "videos/ok-1.mp4", "descripcion": "x"}])
        Falso.estados = ["ERROR"]
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("rechazó", salida)
        self.assertEqual(self.posts("/v25.0/1784/media_publish"), [])

    def test_sin_token(self):
        self.calendario([{"fecha": self.hace(5), "video": "videos/ok-1.mp4", "descripcion": "x"}])
        codigo, salida = self.correr(token="")
        self.assertEqual(codigo, 1)
        self.assertIn("IG_TOKEN", salida)

    def test_revisar_detecta_errores(self):
        self.calendario([
            {"fecha": "14/12/2026", "video": "videos/ok-1.mp4", "descripcion": "x"},
            {"fecha": "2026-12-15 19:30", "video": "videos/no-existe.mp4", "descripcion": "x"},
            {"fecha": "2026-12-16 19:30", "video": "videos/ok-2.mp4", "descripcion": "#a " * 31},
        ])
        codigo, salida = self.correr("--revisar")
        self.assertEqual(codigo, 1)
        self.assertIn("AAAA-MM-DD HH:MM", salida)
        self.assertIn("no existe el archivo", salida)
        self.assertIn("30 hashtags", salida)

    def test_prueba_no_publica(self):
        self.calendario([{"fecha": self.hace(5), "video": "videos/ok-1.mp4", "descripcion": "x"}])
        codigo, salida = self.correr("--prueba")
        self.assertEqual(codigo, 0, salida)
        self.assertIn("@lanaclara.mx", salida)
        self.assertIn("1 de 50", salida)
        self.assertEqual(self.posts("/v25.0/1784/media"), [])
        self.assertEqual(self.publicados(), {})


if __name__ == "__main__":
    unittest.main()
