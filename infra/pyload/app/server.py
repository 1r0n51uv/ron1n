#!/usr/bin/env python3
"""Pagina "Scarica": incolla un link, lo scarica pyLoad (INFRA-013). Gli
archivi li estrae estrai.py (INFRA-014), i file li manda invia.py (INFRA-015).

Solo libreria standard. Il browser non vede mai pyLoad né la sua chiave: qui
passano solo l'elenco dei download e le azioni della pagina.
"""

import base64
import hashlib
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

PYLOAD = os.environ.get("PYLOAD_URL", "http://pyload:8000")
ESTRAI = os.environ.get("ESTRAI_URL", "http://estrai:8081")
INVIA = os.environ.get("INVIA_URL", "http://invia:8082")
PORTA = int(os.environ.get("PORTA", "8080"))
PAGINA = Path(__file__).with_name("index.html")
MAX_CORPO = 64 * 1024
MAX_LINK = 100
# pyLoad accetta 100 richieste al minuto: lo stato si rilegge al massimo ogni
# 3 secondi, per quante pagine siano aperte.
DURATA_STATO = 3

STATI = {
    0: ("finito", "Completato"),
    1: ("errore", "Il file non esiste più"),
    2: ("attesa", "In coda"),
    3: ("attesa", "In coda"),
    4: ("finito", "Già presente"),
    5: ("attesa", "In attesa del sito"),
    6: ("errore", "Il sito non risponde, riprova più tardi"),
    7: ("attivo", "Si avvia"),
    8: ("errore", "Non riuscito"),
    9: ("errore", "Interrotto"),
    10: ("attivo", "Cerca i file"),
    11: ("attivo", "In lavorazione"),
    12: ("attivo", "Scarica"),
    13: ("attivo", "In lavorazione"),
    14: ("attesa", "In coda"),
}
# Pezzi dei messaggi di pyLoad, in minuscolo, e come dirli.
ERRORI = [
    ("no client connected for captcha", "Serve un captcha: premi Riprova e tieni aperta la pagina"),
    ("captcha", "Captcha non risolto: riprova"),
    ("premium", "Il sito lo dà solo a chi ha un account premium"),
    ("login", "Il sito chiede un account"),
    ("file not found", "Il file non esiste più"),
    ("404", "Il file non esiste più"),
    ("403", "Il sito rifiuta il download"),
    ("401", "Il sito chiede un account"),
    ("no space", "Spazio sul disco finito"),
    ("not enough space", "Spazio sul disco finito"),
    ("resolve host", "Indirizzo del sito inesistente"),
    ("timed out", "Il sito non risponde"),
    ("timeout", "Il sito non risponde"),
]


class ErrorePyload(Exception):
    pass


def chiave(password):
    """La chiave API che init/10-ron1n scrive in pyLoad, con id 1000."""
    impronta = hashlib.sha256(b"scarica:" + password.encode()).digest()
    return "pl_41000" + base64.urlsafe_b64encode(impronta).decode().rstrip("=")


def pyload(funzione, dati=None):
    richiesta = urllib.request.Request(
        f"{PYLOAD}/api/{funzione}",
        data=None if dati is None else json.dumps(dati).encode(),
        headers={"X-API-Key": chiave(os.environ.get("PYLOAD_PASSWORD", ""))},
    )
    # Solo se c'è un corpo: altrimenti pyLoad prova a leggerlo e va in errore.
    if dati is not None:
        richiesta.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(richiesta, timeout=20) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        e.close()
        if e.code == 401:
            raise ErrorePyload("pyLoad rifiuta la chiave: riavvia lo stack pyload") from e
        if e.code == 429:
            raise ErrorePyload("Troppe richieste a pyLoad, riprovo tra poco") from e
        raise ErrorePyload(f"pyLoad ha risposto con un errore ({e.code})") from e
    except (OSError, ValueError, http.client.HTTPException) as e:
        raise ErrorePyload("pyLoad non risponde, forse si sta avviando") from e


def interno(base, percorso, dati=None):
    """Chiama estrai.py o invia.py. Restituisce (codice HTTP, risposta)."""
    richiesta = urllib.request.Request(
        base + percorso, data=None if dati is None else json.dumps(dati).encode()
    )
    try:
        with urllib.request.urlopen(richiesta, timeout=10) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        with e:
            return e.code, json.load(e)
    except (OSError, ValueError, http.client.HTTPException) as e:
        raise ErrorePyload("Una parte del server non risponde, forse si sta avviando") from e


def con_archivi(voci):
    """Aggiunge alle voci finite l'estrazione, e in fondo gli archivi della
    cartella che non vengono da pyLoad e non sono ancora estratti."""
    try:
        codice, archivi = interno(ESTRAI, "/archivi")
    except ErrorePyload:
        return voci
    if codice != 200:
        return voci
    for v in voci:
        if v["gruppo"] == "finito" and v["nome"] in archivi:
            v["archivio"] = archivi[v["nome"]]
    noti = {v["nome"] for v in voci}
    for nome, a in sorted(archivi.items()):
        if nome not in noti and (a["lavoro"] or not a["estratto"]):
            voci.append(
                {
                    "id": f"archivio:{nome}",
                    "nome": nome,
                    "sito": "",
                    "gruppo": "finito",
                    "stato": "Nella cartella",
                    "totale": a["dimensione"],
                    "fuori": True,
                    "archivio": a,
                }
            )
    return voci


def leggi_invii():
    """Invii in corso e server salvati; server None se invia.py non risponde."""
    try:
        codice, dati = interno(INVIA, "/stato")
    except ErrorePyload:
        codice = 0
    return dati if codice == 200 else {"invii": [], "server": None}


def spiega(errore):
    basso = errore.lower()
    return next((testo for pezzo, testo in ERRORI if pezzo in basso), "")


def nome_da_link(link):
    parti = urlsplit(link)
    ultimo = unquote(parti.path.rstrip("/").rsplit("/", 1)[-1])
    return (ultimo or parti.hostname or "download")[:120]


def leggi_link(testo):
    """I link in un testo qualsiasi, uno per volta e senza doppioni."""
    link = re.findall(r"(?:https?|ftp)://[^\s<>\"']+", testo, re.IGNORECASE)
    return list(dict.fromkeys(x.rstrip(",;") for x in link))


def riassumi(f, vivo):
    """Un file della coda, con i dati in diretta se sta scaricando."""
    stato = vivo["status"] if vivo else f["status"]
    gruppo, testo = STATI.get(stato, ("attesa", "In coda"))
    voce = {
        "id": f["fid"],
        "nome": (vivo or f)["name"] or nome_da_link(f["url"]),
        "sito": urlsplit(f["url"]).hostname or "",
        "gruppo": gruppo,
        "stato": testo,
        "totale": max((vivo or f)["size"], 0),
    }
    # Finché non parte, pyLoad usa il link come nome.
    if voce["nome"].startswith(("http://", "https://", "ftp://")):
        voce["nome"] = nome_da_link(voce["nome"])
    if gruppo == "errore":
        originale = (f.get("error") or "").strip()
        voce["stato"] = spiega(originale) or testo
        voce["dettaglio"] = originale
    if vivo and stato == 12:
        voce["percento"] = min(max(vivo["percent"], 0), 100)
        voce["fatti"] = max(vivo["size"] - vivo["bleft"], 0)
        voce["velocita"] = max(vivo["speed"], 0)
        voce["restano"] = max(vivo["eta"], 0)
    elif vivo and stato == 5:
        voce["stato"] += f" · {vivo['format_wait']}"
    return voce


def leggi_captcha():
    c = pyload("get_captcha_task")
    if c["tid"] < 0:
        return None
    dati = c.get("data") or {}
    src = dati.get("src", "")
    # Solo le immagini con un testo da scrivere: gli altri vogliono pyLoad.
    if c.get("result_type") == "textual" and src.startswith("data:image/"):
        return {"id": c["tid"], "immagine": src}
    return {"id": c["tid"]}


class Stato:
    def __init__(self):
        self.lucchetto = threading.Lock()
        self.dati, self.letto = None, 0.0
        self.spazio, self.spazio_letto = None, 0.0

    def leggi(self):
        with self.lucchetto:
            ora = time.monotonic()
            if self.dati is None or ora - self.letto >= DURATA_STATO:
                self.dati = self._rileggi(ora)
                self.letto = ora
            return self.dati

    def scaduto(self):
        with self.lucchetto:
            self.dati = None

    def _rileggi(self, ora):
        server = pyload("status_server")
        vivi = {d["fid"]: d for d in pyload("status_downloads")}
        coda = pyload("get_queue_data")
        if self.spazio is None or ora - self.spazio_letto > 60:
            self.spazio, self.spazio_letto = pyload("free_space"), ora
        voci = [riassumi(f, vivi.get(f["fid"])) for p in coda for f in p.get("links") or []]
        # Prima quello che si muove, poi errori, coda e finiti; i più nuovi in alto.
        ordine = {"attivo": 0, "errore": 1, "attesa": 2, "finito": 3}
        voci.sort(key=lambda v: (ordine[v["gruppo"]], -v["id"]))
        return {
            "pausa": server["pause"],
            "velocita": server["speed"],
            "spazio": self.spazio,
            "captcha": leggi_captcha() if server["captcha"] else None,
            "download": con_archivi(voci),
            **leggi_invii(),
        }


STATO = Stato()


def aggiungi(corpo):
    testo = corpo.get("testo")
    if not isinstance(testo, str) or not testo.strip():
        return 400, "Incolla un link"
    link = leggi_link(testo)
    if not link:
        if "magnet:" in testo.lower():
            return 400, "I magnet vanno in qBittorrent, non qui"
        return 400, "Non trovo nessun link: deve iniziare con https://"
    if len(link) > MAX_LINK:
        return 400, f"Al massimo {MAX_LINK} link alla volta"
    for x in link:
        pyload("add_package", {"name": nome_da_link(x), "links": [x], "dest": 1})
    print(f"aggiunti {len(link)} link")
    return 200, None


def intero(corpo):
    id_ = corpo.get("id")
    return id_ if type(id_) is int and id_ >= 0 else None


def riprova(corpo):
    if (id_ := intero(corpo)) is None:
        return 400, "Download sconosciuto"
    pyload("restart_file", {"file_id": id_})
    return 200, None


def rimuovi(corpo):
    if (id_ := intero(corpo)) is None:
        return 400, "Download sconosciuto"
    pyload("delete_files", {"file_ids": [id_]})
    return 200, None


def pulisci(corpo):
    pyload("delete_finished", {})
    return 200, None


def pausa(corpo):
    pyload("pause_server" if corpo.get("attiva") is True else "unpause_server", {})
    return 200, None


def captcha(corpo):
    testo = corpo.get("testo")
    if (id_ := intero(corpo)) is None or not isinstance(testo, str) or not testo.strip():
        return 400, "Scrivi il testo dell'immagine"
    pyload("set_captcha_result", {"tid": id_, "result": testo.strip()[:200]})
    return 200, None


def estrai(corpo):
    codice, risposta = interno(ESTRAI, "/estrai", {"nome": corpo.get("nome"), "password": corpo.get("password")})
    return codice, risposta.get("errore")


def annulla(corpo):
    codice, risposta = interno(ESTRAI, "/annulla", {"nome": corpo.get("nome")})
    return codice, risposta.get("errore")


def elimina(corpo):
    """Dal disco e, se viene da pyLoad, anche dal suo elenco."""
    codice, risposta = interno(
        ESTRAI, "/elimina", {"nome": corpo.get("nome"), "cartella": corpo.get("cartella") is True}
    )
    # Un file già sparito si toglie comunque dall'elenco.
    if codice in (200, 404) and (id_ := intero(corpo)) is not None:
        pyload("delete_files", {"file_ids": [id_]})
        return 200, None
    return codice, risposta.get("errore")


def a_invia(percorso):
    def azione(corpo):
        codice, risposta = interno(INVIA, percorso, corpo)
        return codice, risposta.get("errore")

    return azione


AZIONI = {
    "/api/aggiungi": aggiungi,
    "/api/riprova": riprova,
    "/api/rimuovi": rimuovi,
    "/api/pulisci": pulisci,
    "/api/pausa": pausa,
    "/api/captcha": captcha,
    "/api/estrai": estrai,
    "/api/annulla": annulla,
    "/api/elimina": elimina,
    "/api/invia": a_invia("/invia"),
    "/api/invii/annulla": a_invia("/annulla"),
    "/api/invii/riprova": a_invia("/riprova"),
    "/api/invii/togli": a_invia("/togli"),
    "/api/server/salva": a_invia("/salva"),
    "/api/server/elimina": a_invia("/elimina"),
}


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
        # Il link può arrivare in ?link=, da un Comando Rapido: lo legge la pagina.
        percorso = urlsplit(self.path).path
        if percorso == "/":
            self.rispondi(200, PAGINA.read_bytes(), "text/html")
        elif percorso == "/salute":
            self.rispondi(200, {"ok": True})
        elif percorso == "/api/stato":
            try:
                self.rispondi(200, STATO.leggi())
            except ErrorePyload as e:
                self.rispondi(502, {"errore": str(e)})
        elif percorso == "/api/file":
            domanda = urlsplit(self.path).query
            try:
                self.rispondi(*interno(INVIA, "/file" + (f"?{domanda}" if domanda else "")))
            except ErrorePyload as e:
                self.rispondi(502, {"errore": str(e)})
        else:
            self.rispondi(404, {"errore": "Pagina sconosciuta"})

    def do_POST(self):
        self.close_connection = True
        # Un altro sito può far partire una POST dal tuo browser, ma non può
        # aggiungere questa intestazione.
        if self.headers.get("X-Scarica") != "1":
            self.rispondi(403, {"errore": "Richiesta non valida"})
            return
        azione = AZIONI.get(self.path)
        if not azione:
            self.rispondi(404, {"errore": "Azione sconosciuta"})
            return
        try:
            lunghezza = int(self.headers.get("Content-Length", "0"))
            if not 0 <= lunghezza <= MAX_CORPO:
                self.rispondi(413, {"errore": "Testo troppo lungo"})
                return
            corpo = json.loads(self.rfile.read(lunghezza) or b"{}")
            if not isinstance(corpo, dict):
                raise ValueError
        except ValueError:
            self.rispondi(400, {"errore": "Richiesta non valida"})
            return
        try:
            codice, errore = azione(corpo)
        except ErrorePyload as e:
            codice, errore = 502, str(e)
        STATO.scaduto()
        self.rispondi(codice, {"errore": errore} if errore else {"ok": True})

    def log_message(self, *args):
        """Nei log restano solo le aggiunte, senza i link."""


if __name__ == "__main__":
    print(f"In ascolto sulla porta {PORTA}")
    ThreadingHTTPServer(("", PORTA), Gestore).serve_forever()
