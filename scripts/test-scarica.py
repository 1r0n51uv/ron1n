#!/usr/bin/env python3
"""Test della pagina Scarica (INFRA-013), con un pyLoad finto."""

import http.client
import importlib.util
import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "infra/pyload/app/server.py"
spec = importlib.util.spec_from_file_location("scarica_server", FILE)
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)


def file(fid, nome, stato, errore="", size=1000):
    return {
        "fid": fid,
        "url": f"https://sito.example/{nome}",
        "name": nome,
        "status": stato,
        "size": size,
        "error": errore,
    }


VIVO = {
    "fid": 1,
    "name": "film.mkv",
    "status": 12,
    "size": 1000,
    "bleft": 400,
    "speed": 50,
    "eta": 8,
    "percent": 60,
    "format_wait": "00:00:00",
}


class PyloadFinto(BaseHTTPRequestHandler):
    chiamate = []
    captcha = None
    codice = 200

    def log_message(self, *args):
        pass

    def invia(self, codice, corpo):
        corpo = json.dumps(corpo).encode()
        self.send_response(codice)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        # Quello vero risponde con un errore a una lettura che dichiara JSON.
        if self.headers.get("Content-Type"):
            return self.invia(500, {})
        if self.headers.get("X-API-Key") != srv.chiave("segreta"):
            return self.invia(401, {})
        risposte = {
            "status_server": {"pause": False, "speed": 50, "captcha": self.captcha is not None},
            "status_downloads": [VIVO],
            "get_queue_data": [
                {
                    "links": [
                        file(1, "film.mkv", 12),
                        file(2, "https://sito.example/a/perso%20ora.zip", 1, "offline"),
                        file(3, "strano.zip", 8, "Parse error: boh"),
                        file(4, "fatto.zip", 0),
                        file(5, "dopo.zip", 3),
                    ]
                },
                {"links": None},
            ],
            "free_space": 12345,
            "get_captcha_task": self.captcha,
        }
        self.invia(self.codice, risposte[self.path.removeprefix("/api/")])

    def do_POST(self):
        corpo = self.rfile.read(int(self.headers["Content-Length"]))
        self.chiamate.append((self.path.removeprefix("/api/"), json.loads(corpo)))
        self.invia(200, None)


def avvia(gestore):
    s = ThreadingHTTPServer(("127.0.0.1", 0), gestore)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


class Scarica(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.finto, cls.pagina = avvia(PyloadFinto), avvia(srv.Gestore)
        srv.PYLOAD = f"http://127.0.0.1:{cls.finto.server_port}"

    @classmethod
    def tearDownClass(cls):
        for s in (cls.finto, cls.pagina):
            s.shutdown()
            s.server_close()

    def setUp(self):
        os.environ["PYLOAD_PASSWORD"] = "segreta"
        PyloadFinto.chiamate.clear()
        PyloadFinto.captcha, PyloadFinto.codice = None, 200
        srv.STATO = srv.Stato()

    def chiedi(self, metodo, percorso, corpo=None, intestazioni=None):
        c = http.client.HTTPConnection("127.0.0.1", self.pagina.server_port, timeout=10)
        if intestazioni is None:
            intestazioni = {"X-Scarica": "1"}
        c.request(metodo, percorso, None if corpo is None else json.dumps(corpo), intestazioni)
        r = c.getresponse()
        dati = r.read()
        c.close()
        return r.status, dati

    def fai(self, percorso, corpo):
        codice, dati = self.chiedi("POST", percorso, corpo)
        return codice, json.loads(dati)

    def stato(self):
        codice, dati = self.chiedi("GET", "/api/stato")
        return codice, json.loads(dati)

    def test_pagina(self):
        for percorso in ("/", "/?link=https://sito.example/a"):
            codice, dati = self.chiedi("GET", percorso)
            self.assertEqual(codice, 200)
            self.assertIn(b"<title>Scarica", dati)

    def test_avanzamento_ed_errori(self):
        codice, s = self.stato()
        self.assertEqual(codice, 200)
        self.assertEqual([d["id"] for d in s["download"]], [1, 3, 2, 5, 4])
        voci = {d["id"]: d for d in s["download"]}
        self.assertEqual((voci[1]["percento"], voci[1]["fatti"], voci[1]["restano"]), (60, 600, 8))
        self.assertEqual((voci[2]["nome"], voci[2]["stato"]), ("perso ora.zip", "Il file non esiste più"))
        self.assertEqual((voci[3]["stato"], voci[3]["dettaglio"]), ("Non riuscito", "Parse error: boh"))
        self.assertEqual(voci[4]["gruppo"], "finito")

    def test_errori_spiegati(self):
        self.assertIn("premium", srv.spiega("Only PREMIUM users can download"))
        self.assertIn("Riprova", srv.spiega("No Client connected for captcha decrypting"))
        self.assertEqual(srv.spiega("altro"), "")

    def test_aggiunge_i_link(self):
        testo = "guarda https://a.example/uno.zip, e\nhttps://b.example/due.zip https://a.example/uno.zip"
        self.assertEqual(self.fai("/api/aggiungi", {"testo": testo})[0], 200)
        self.assertEqual(
            PyloadFinto.chiamate,
            [
                ("add_package", {"name": "uno.zip", "links": ["https://a.example/uno.zip"], "dest": 1}),
                ("add_package", {"name": "due.zip", "links": ["https://b.example/due.zip"], "dest": 1}),
            ],
        )

    def test_testi_senza_link(self):
        for testo in ("", "ciao", None, 3, "file:///etc/passwd", "magnet:?xt=urn:btih:1"):
            self.assertEqual(self.fai("/api/aggiungi", {"testo": testo})[0], 400, testo)
        self.assertIn("qBittorrent", self.fai("/api/aggiungi", {"testo": "magnet:?xt=1"})[1]["errore"])
        self.assertEqual(PyloadFinto.chiamate, [])

    def test_azioni(self):
        for percorso, corpo in (
            ("riprova", {"id": 3}),
            ("rimuovi", {"id": 1}),
            ("pulisci", {}),
            ("pausa", {"attiva": True}),
            ("pausa", {"attiva": False}),
            ("captcha", {"id": 7, "testo": " abc "}),
        ):
            self.assertEqual(self.fai(f"/api/{percorso}", corpo)[0], 200)
        self.assertEqual(
            PyloadFinto.chiamate,
            [
                ("restart_file", {"file_id": 3}),
                ("delete_files", {"file_ids": [1]}),
                ("delete_finished", {}),
                ("pause_server", {}),
                ("unpause_server", {}),
                ("set_captcha_result", {"tid": 7, "result": "abc"}),
            ],
        )

    def test_richieste_sbagliate(self):
        self.assertEqual(self.chiedi("POST", "/api/pulisci", {}, {})[0], 403)
        self.assertEqual(self.fai("/api/kill", {})[0], 404)
        self.assertEqual(self.fai("/api/rimuovi", {"id": "1"})[0], 400)
        self.assertEqual(self.fai("/api/rimuovi", {"id": True})[0], 400)
        self.assertEqual(self.fai("/api/rimuovi", [])[0], 400)
        self.assertEqual(PyloadFinto.chiamate, [])

    def test_captcha(self):
        PyloadFinto.captcha = {"tid": 7, "data": {"src": "data:image/png;base64,AA"}, "result_type": "textual"}
        self.assertEqual(self.stato()[1]["captcha"], {"id": 7, "immagine": "data:image/png;base64,AA"})
        srv.STATO = srv.Stato()
        PyloadFinto.captcha = {"tid": 8, "data": {"key": "x"}, "result_type": "interactive"}
        self.assertEqual(self.stato()[1]["captcha"], {"id": 8})

    def test_pyload_in_errore(self):
        os.environ["PYLOAD_PASSWORD"] = "sbagliata"
        codice, dati = self.stato()
        self.assertEqual(codice, 502)
        self.assertIn("chiave", dati["errore"])
        os.environ["PYLOAD_PASSWORD"] = "segreta"
        PyloadFinto.codice = 500
        self.assertEqual(self.stato()[0], 502)

    def test_la_chiave_non_esce(self):
        for percorso in ("/", "/api/stato"):
            self.assertNotIn(srv.chiave("segreta").encode(), self.chiedi("GET", percorso)[1])


if __name__ == "__main__":
    unittest.main()
