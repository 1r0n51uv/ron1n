#!/usr/bin/env python3
"""Test della pagina dei container (INFRA-009), con un Docker finto."""

import http.client
import importlib.util
import json
import socketserver
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "infra/containers/app/server.py"
spec = importlib.util.spec_from_file_location("containers_server", FILE)
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)

WEB, FERMO, CADDY = "a" * 64, "b" * 64, "c" * 64


def container(id_, stack, servizio, stato, status):
    return {
        "Id": id_,
        "Names": [f"/{stack}-{servizio}-1"],
        "State": stato,
        "Status": status,
        "Labels": {
            "com.docker.compose.project": stack,
            "com.docker.compose.service": servizio,
        },
    }


class DockerFinto(BaseHTTPRequestHandler):
    azioni = []

    def address_string(self):
        return "socket"

    def log_message(self, *args):
        pass

    def invia(self, codice, corpo=b""):
        self.send_response(codice)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        lista = [
            container(WEB, "app", "web", "running", "Up 2 hours (healthy)"),
            container(FERMO, "app", "db", "exited", "Exited (1) 3 days ago"),
            container(CADDY, "proxy", "caddy", "running", "Up About a minute"),
        ]
        self.invia(200, json.dumps(lista).encode())

    def do_POST(self):
        self.azioni.append(self.path)
        if self.path.endswith("/start"):
            self.invia(500, b'{"message": "porta occupata"}')
        else:
            self.invia(204)


class SocketFinto(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True


class Pagina(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        srv.SOCKET = f"{cls.tmp.name}/docker.sock"
        cls.docker = SocketFinto(srv.SOCKET, DockerFinto)
        cls.web = ThreadingHTTPServer(("127.0.0.1", 0), srv.Gestore)
        for s in (cls.docker, cls.web):
            threading.Thread(target=s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        for s in (cls.web, cls.docker):
            s.shutdown()
            s.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        DockerFinto.azioni.clear()

    def chiedi(self, metodo, percorso, intestazioni=None):
        c = http.client.HTTPConnection("127.0.0.1", self.web.server_port, timeout=5)
        c.request(metodo, percorso, headers=intestazioni or {})
        r = c.getresponse()
        corpo = r.read()
        c.close()
        return r.status, corpo

    def azione(self, id_, nome):
        codice, corpo = self.chiedi("POST", f"/api/containers/{id_}/{nome}", {"X-Containers": "1"})
        return codice, json.loads(corpo)

    def test_elenco(self):
        codice, corpo = self.chiedi("GET", "/api/containers")
        self.assertEqual(codice, 200)
        dati = {c["nome"]: c for c in json.loads(corpo)}
        self.assertEqual(json.loads(corpo)[0]["nome"], "db", "gli spenti stanno in cima")
        self.assertEqual(dati["web"]["azioni"], ["riavvia", "spegni"])
        self.assertEqual(dati["db"]["azioni"], ["accendi"])
        self.assertEqual(dati["caddy"]["azioni"], ["riavvia"])

    def test_azioni(self):
        self.assertEqual(self.azione(WEB, "spegni")[0], 200)
        self.assertEqual(self.azione(CADDY, "riavvia")[0], 200)
        self.assertEqual(
            DockerFinto.azioni,
            [f"/v1.44/containers/{WEB}/stop", f"/v1.44/containers/{CADDY}/restart"],
        )

    def test_azioni_rifiutate(self):
        self.assertEqual(self.azione(CADDY, "spegni")[0], 409)
        self.assertEqual(self.azione("d" * 64, "spegni")[0], 404)
        self.assertEqual(self.azione(WEB, "rimuovi")[0], 404)
        self.assertEqual(self.azione("../images", "spegni")[0], 404)
        self.assertEqual(self.chiedi("POST", f"/api/containers/{WEB}/spegni")[0], 403)
        self.assertEqual(DockerFinto.azioni, [])

    def test_errore_di_docker(self):
        self.assertEqual(self.azione(FERMO, "accendi"), (502, {"errore": "porta occupata"}))

    def test_pagina(self):
        codice, corpo = self.chiedi("GET", "/")
        self.assertEqual(codice, 200)
        self.assertIn(b"<h1>Container</h1>", corpo)

    def test_stati(self):
        for stato, status, atteso in [
            ("running", "Up 2 hours (healthy)", "attivo da 2 ore"),
            ("running", "Up About an hour", "attivo da 1 ora"),
            ("running", "Up Less than a second", "attivo da 1 secondo"),
            ("running", "Up 3 minutes (unhealthy)", "attivo da 3 minuti · non risponde bene"),
            ("running", "Up 4 seconds (health: starting)", "attivo da 4 secondi · in avvio"),
            ("exited", "Exited (143) 5 weeks ago", "spento da 5 settimane"),
            ("exited", "Exited (1) 3 days ago", "spento da 3 giorni · errore 1"),
            ("created", "Created", "mai avviato"),
        ]:
            self.assertEqual(srv.descrivi(stato, status), atteso)


if __name__ == "__main__":
    unittest.main()
