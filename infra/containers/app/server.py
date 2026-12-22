#!/usr/bin/env python3
"""Pagina dei container: elenco, accendi, spegni, riavvia (INFRA-009).

Solo libreria standard. Parla con Docker dal socket e usa quattro chiamate:
l'elenco e le tre azioni. Tutto il resto dell'API qui non esiste.
"""

import http.client
import json
import os
import re
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

SOCKET = os.environ.get("DOCKER_SOCKET", "/var/run/docker.sock")
PORTA = int(os.environ.get("PORTA", "8080"))
API = "/v1.44"
PAGINA = Path(__file__).with_name("index.html")

AZIONI = {"accendi": "start", "spegni": "stop", "riavvia": "restart"}
# Senza questi stack la pagina non si raggiunge più: si riavviano soltanto.
PROTETTI = {"proxy", "tunnel", "containers"}

UNITA = {
    "second": ("secondo", "secondi"),
    "minute": ("minuto", "minuti"),
    "hour": ("ora", "ore"),
    "day": ("giorno", "giorni"),
    "week": ("settimana", "settimane"),
    "month": ("mese", "mesi"),
    "year": ("anno", "anni"),
}
STATI = {
    "running": "attivo",
    "exited": "spento",
    "created": "mai avviato",
    "restarting": "in riavvio",
    "paused": "in pausa",
    "removing": "in rimozione",
    "dead": "bloccato",
}


class ErroreDocker(Exception):
    pass


class ConnessioneSocket(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(SOCKET)


def docker(metodo, percorso, timeout=15):
    conn = ConnessioneSocket("docker", timeout=timeout)
    try:
        conn.request(metodo, API + percorso)
        risposta = conn.getresponse()
        corpo = risposta.read()
    except (OSError, http.client.HTTPException) as e:
        raise ErroreDocker(f"Docker non risponde: {e}") from e
    finally:
        conn.close()
    # 304: è già acceso, o già spento.
    if risposta.status >= 400:
        try:
            messaggio = json.loads(corpo)["message"]
        except (ValueError, KeyError, TypeError):
            messaggio = f"errore {risposta.status}"
        raise ErroreDocker(messaggio)
    return json.loads(corpo) if corpo else None


def durata(status):
    """«Up 2 hours (healthy)» → «2 ore»; vuoto se non c'è una durata."""
    if "Less than a second" in status:
        return "1 secondo"
    m = re.search(r"(\d+|About an?) (second|minute|hour|day|week|month|year)s?\b", status)
    if not m:
        return ""
    n = int(m[1]) if m[1].isdigit() else 1
    return f"{n} {UNITA[m[2]][n != 1]}"


def descrivi(stato, status):
    testo = STATI.get(stato, stato)
    tempo = durata(status)
    if tempo:
        testo += f" da {tempo}"
    if "(unhealthy)" in status:
        testo += " · non risponde bene"
    elif "(health: starting)" in status:
        testo += " · in avvio"
    codice = re.match(r"Exited \((\d+)\)", status)
    # 0, 137 e 143 sono spegnimenti normali.
    if codice and codice[1] not in ("0", "137", "143"):
        testo += f" · errore {codice[1]}"
    return testo


def riassumi(c):
    etichette = c.get("Labels") or {}
    completo = c["Names"][0].lstrip("/") if c.get("Names") else c["Id"][:12]
    stack = etichette.get("com.docker.compose.project", "")
    una_tantum = etichette.get("com.docker.compose.oneoff") == "True"
    nome = completo if una_tantum else etichette.get("com.docker.compose.service", completo)
    acceso = c["State"] in ("running", "restarting", "paused")
    if not acceso:
        azioni = ["accendi"]
    elif stack in PROTETTI:
        azioni = ["riavvia"]
    else:
        azioni = ["riavvia", "spegni"]
    status = c.get("Status", "")
    return {
        "id": c["Id"],
        "nome": nome,
        "stack": stack,
        "completo": completo,
        "acceso": acceso,
        "problema": c["State"] in ("restarting", "dead") or "(unhealthy)" in status,
        "stato": descrivi(c["State"], status),
        "azioni": azioni,
    }


def elenco():
    lista = [riassumi(c) for c in docker("GET", "/containers/json?all=1")]
    # Prima gli spenti, poi per stack.
    return sorted(lista, key=lambda c: (c["acceso"], c["stack"] or "~", c["nome"]))


def esegui(id_, azione):
    """Azione su un container dell'elenco. Restituisce (codice HTTP, errore)."""
    scelto = next((c for c in elenco() if c["id"] == id_), None)
    if not scelto:
        return 404, "Il container non esiste più"
    if azione not in scelto["azioni"]:
        return 409, f"«{azione}» non è permesso ora per {scelto['nome']}"
    # Lo spegnimento aspetta che il processo si chiuda da solo.
    docker("POST", f"/containers/{quote(id_, safe='')}/{AZIONI[azione]}", timeout=120)
    print(f"{azione}: {scelto['completo']}")
    return 200, None


class Gestore(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30

    def rispondi(self, codice, corpo, tipo="application/json"):
        if not isinstance(corpo, bytes):
            corpo = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(codice)
        self.send_header("Content-Type", f"{tipo}; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
            "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'; "
            "frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        if self.path == "/":
            self.rispondi(200, PAGINA.read_bytes(), "text/html")
        elif self.path == "/salute":
            self.rispondi(200, {"ok": True})
        elif self.path == "/api/containers":
            try:
                self.rispondi(200, elenco())
            except ErroreDocker as e:
                self.rispondi(502, {"errore": str(e)})
        else:
            self.rispondi(404, {"errore": "Pagina sconosciuta"})

    def do_POST(self):
        # Il corpo non si usa: chiudere evita che resti nella connessione.
        self.close_connection = True
        # Un altro sito può far partire una POST dal tuo browser, ma non può
        # aggiungere questa intestazione.
        if self.headers.get("X-Containers") != "1":
            self.rispondi(403, {"errore": "Richiesta non valida"})
            return
        m = re.fullmatch(r"/api/containers/([0-9a-f]{64})/([a-z]+)", self.path)
        if not m or m[2] not in AZIONI:
            self.rispondi(404, {"errore": "Azione sconosciuta"})
            return
        try:
            codice, errore = esegui(m[1], m[2])
        except ErroreDocker as e:
            codice, errore = 502, str(e)
        self.rispondi(codice, {"errore": errore} if errore else {"ok": True})

    def log_message(self, *args):
        """Nei log restano solo le azioni, non ogni lettura."""


if __name__ == "__main__":
    print(f"In ascolto sulla porta {PORTA}")
    ThreadingHTTPServer(("", PORTA), Gestore).serve_forever()
