#!/usr/bin/env python3
"""Manda i file scaricati a un server FTP, o FTPS (INFRA-015).

Solo libreria standard. Lo chiama soltanto server.py, su una rete interna: qui
non ci sono login. Le password dei server salvati stanno in DATI e non escono
mai da qui.
"""

import ftplib
import json
import os
import re
import secrets
import ssl
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DOWNLOAD = Path(os.environ.get("CARTELLA", "/downloads"))
DATI = Path(os.environ.get("DATI", "/dati"))
PORTA = int(os.environ.get("PORTA", "8082"))
ATTESA = 60
MAX_FILE = 500
# Un file prende il suo nome solo quando è arrivato tutto.
PARTE = ".parte"


class ErroreInvio(Exception):
    def __init__(self, messaggio, conflitto=False):
        super().__init__(messaggio)
        self.conflitto = conflitto


class Annullato(Exception):
    pass


def trova(percorso):
    """Il percorso dentro la cartella dei download, o None. Niente file
    nascosti né collegamenti, che potrebbero portare fuori."""
    if not isinstance(percorso, str) or not percorso or "\0" in percorso:
        return None
    f = DOWNLOAD
    for pezzo in percorso.split("/"):
        if not pezzo or pezzo.startswith("."):
            return None
        f = f / pezzo
        if f.is_symlink():
            return None
    return f if f.is_file() or f.is_dir() else None


def contenuto(base):
    """I file sotto base, come (percorso relativo, dimensione), in ordine."""
    trovati = []
    for cartella, sotto, nomi in os.walk(base):
        sotto[:] = sorted(s for s in sotto if not s.startswith("."))
        for nome in sorted(nomi):
            f = Path(cartella, nome)
            if not nome.startswith(".") and f.is_file() and not f.is_symlink():
                trovati.append((f.relative_to(base).as_posix(), f.stat().st_size))
    return trovati


def elenco_file(dentro=None):
    if dentro is not None:
        base = trova(dentro)
        if not base or not base.is_dir():
            return []
        return [{"percorso": p, "dimensione": d} for p, d in contenuto(base)[:MAX_FILE]]
    voci = []
    for f in DOWNLOAD.iterdir():
        if not trova(f.name):
            continue
        cartella = f.is_dir()
        dimensione = sum(d for _, d in contenuto(f)) if cartella else f.stat().st_size
        voci.append({"nome": f.name, "cartella": cartella, "dimensione": dimensione, "data": f.stat().st_mtime})
    return sorted(voci, key=lambda v: -v["data"])


def leggi_server(corpo, vecchio=None):
    """I dati di un server da una richiesta, controllati."""

    def testo(chiave, massimo=255):
        v = corpo.get(chiave, "")
        if not isinstance(v, str) or len(v) > massimo or re.search(r"[\x00-\x1f\x7f]", v):
            raise ErroreInvio("Dati del server non validi")
        return v

    indirizzo = re.sub(r"^ftps?://", "", testo("indirizzo").strip(), flags=re.IGNORECASE).rstrip("/")
    # Accetta anche «host:porta» scritto tutto insieme.
    porta = corpo.get("porta") or 21
    if m := re.fullmatch(r"([^:/]+):(\d{1,5})", indirizzo):
        indirizzo, porta = m[1], m[2]
    try:
        porta = int(porta)
    except (TypeError, ValueError):
        porta = 0
    if not re.fullmatch(r"[A-Za-z0-9._-]+|\[?[0-9A-Fa-f:]+\]?", indirizzo):
        raise ErroreInvio("L'indirizzo del server non è valido")
    if not 1 <= porta <= 65535:
        raise ErroreInvio("La porta va da 1 a 65535")
    password = testo("password")
    utente = testo("utente").strip()
    if vecchio and not password and utente == vecchio["utente"]:
        password = vecchio["password"]
    return {
        "nome": testo("nome", 60).strip() or indirizzo,
        "indirizzo": indirizzo.strip("[]"),
        "porta": porta,
        "utente": utente,
        "password": password,
        "cartella": "/" + testo("cartella", 1000).strip().strip("/"),
        "cifrato": corpo.get("cifrato") is True,
    }


class Rubrica:
    """I server salvati, in un file leggibile solo da qui."""

    def __init__(self):
        self.file = DATI / "server.json"
        self.lucchetto = threading.Lock()

    def tutti(self):
        try:
            return json.loads(self.file.read_text())
        except FileNotFoundError:
            return {}

    def pubblici(self):
        voci = [{"id": i, **{k: v for k, v in s.items() if k != "password"}} for i, s in self.tutti().items()]
        return sorted(voci, key=lambda s: s["nome"].lower())

    def _scrivi(self, server):
        nuovo = self.file.with_suffix(".tmp")
        with open(os.open(nuovo, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            json.dump(server, f)
            f.flush()
            os.fsync(f.fileno())
        nuovo.replace(self.file)

    def salva(self, corpo):
        with self.lucchetto:
            server = self.tutti()
            id_ = corpo.get("id")
            if id_ is not None and id_ not in server:
                raise ErroreInvio("Il server salvato non c'è più")
            dati = leggi_server(corpo, server.get(id_))
            id_ = id_ or secrets.token_hex(6)
            server[id_] = dati
            self._scrivi(server)
        return id_, dati

    def elimina(self, id_):
        with self.lucchetto:
            server = self.tutti()
            if server.pop(id_, None) is None:
                raise ErroreInvio("Il server salvato non c'è più")
            self._scrivi(server)


def spiega(e):
    testo = str(e)
    if isinstance(e, ftplib.error_perm) and testo.startswith("530"):
        return "Il server rifiuta utente o password"
    if testo.startswith(("452", "552")) or "no space" in testo.lower():
        return "Sul server non c'è più spazio"
    if isinstance(e, ftplib.error_perm):
        return f"Il server rifiuta l'operazione ({testo[:120]})"
    if isinstance(e, ssl.SSLError):
        return "Il server non accetta il collegamento cifrato, o il suo certificato non è valido"
    if isinstance(e, ConnectionRefusedError):
        return "Il server non accetta il collegamento: è acceso, con l'FTP avviato?"
    if isinstance(e, TimeoutError) or "unreachable" in testo or "No route" in testo:
        return "Il server non risponde: è acceso e sulla stessa rete?"
    if isinstance(e, OSError) and "resol" in testo.lower() or "Name does not" in testo:
        return "L'indirizzo del server non esiste"
    return "Collegamento interrotto"


class Remoto:
    """Il collegamento FTP, con le poche cose che servono."""

    def __init__(self, server):
        self.ftp = (
            ftplib.FTP_TLS(timeout=ATTESA, context=ssl.create_default_context())
            if server["cifrato"]
            else ftplib.FTP(timeout=ATTESA)
        )
        try:
            self.ftp.connect(server["indirizzo"], server["porta"])
            if server["cifrato"]:
                try:
                    self.ftp.auth()
                except ftplib.error_perm as e:
                    raise ErroreInvio("Il server non supporta il collegamento cifrato") from e
            self.ftp.login(server["utente"], server["password"])
            if server["cifrato"]:
                self.ftp.prot_p()
        except BaseException:
            self.ftp.close()
            raise
        self.visti = {}

    def chiudi(self):
        self.ftp.close()

    def crea(self, cartella):
        """La cartella, con quelle sopra che mancano."""
        fatta = ""
        for pezzo in cartella.strip("/").split("/"):
            if not pezzo:
                continue
            fatta += "/" + pezzo
            try:
                self.ftp.cwd(fatta)
            except ftplib.error_perm:
                self.ftp.mkd(fatta)

    def dimensione(self, percorso):
        """Quanto pesa un file sul server, o None se non c'è. Non tutti i
        server conoscono MLSD, non tutti SIZE."""
        cartella, nome = percorso.rsplit("/", 1)
        if cartella not in self.visti:
            try:
                self.visti[cartella] = {
                    n: int(f["size"]) if f.get("type", "file").lower() == "file" and "size" in f else -1
                    for n, f in self.ftp.mlsd(cartella or "/")
                    if n not in (".", "..")
                }
            except (ftplib.error_perm, ValueError):
                self.visti[cartella] = None
        if (visti := self.visti[cartella]) is not None:
            return visti.get(nome)
        try:
            self.ftp.voidcmd("TYPE I")
            return self.ftp.size(percorso)
        except ftplib.error_perm:
            return None

    def dimentica(self, percorso):
        self.visti.pop(percorso.rsplit("/", 1)[0], None)


class Invio:
    def __init__(self, id_, percorso, server, salvato=None):
        self.id, self.percorso, self.server = id_, percorso, server
        self.salvato = salvato
        self.sostituisci = False
        self.azzera()

    def azzera(self):
        self.stato, self.errore, self.conflitto = "attesa", "", False
        self.totale, self.fatti, self.file = 0, 0, ""
        self.passi = deque(maxlen=20)
        self.annullato = threading.Event()

    def _avanza(self, byte):
        if self.annullato.is_set():
            raise Annullato
        self.fatti += byte
        ora = time.monotonic()
        if not self.passi or ora - self.passi[-1][0] >= 0.5:
            self.passi.append((ora, self.fatti))

    def velocita(self):
        passi = list(self.passi)
        if self.stato != "attivo" or len(passi) < 2 or time.monotonic() - passi[-1][0] > 10:
            return 0
        return int((passi[-1][1] - passi[0][1]) / max(passi[-1][0] - passi[0][0], 0.001))

    def esegui(self):
        origine = trova(self.percorso)
        if not origine:
            raise ErroreInvio("Il file non c'è più nella cartella dei download")
        arrivo = self.server["cartella"].rstrip("/")
        if origine.is_dir():
            da_fare = [(origine / p, f"{arrivo}/{origine.name}/{p}", d) for p, d in contenuto(origine)]
            if not da_fare:
                raise ErroreInvio("La cartella è vuota")
        else:
            da_fare = [(origine, f"{arrivo}/{origine.name}", origine.stat().st_size)]
        self.totale = sum(d for *_, d in da_fare)

        remoto = Remoto(self.server)
        in_corso = None
        try:
            # Prima si guarda tutto: meglio fermarsi subito che a metà.
            gia_li = set()
            for _, dove, dimensione in da_fare:
                self._avanza(0)
                c_e = remoto.dimensione(dove)
                if c_e == dimensione:
                    gia_li.add(dove)
                elif c_e is not None and not self.sostituisci:
                    raise ErroreInvio(f"Sul server c'è già «{Path(dove).name}», diverso da questo", conflitto=True)
            create = set()
            for f, dove, dimensione in da_fare:
                self.file = f.name
                if dove in gia_li:
                    self._avanza(dimensione)
                    continue
                cartella = dove.rsplit("/", 1)[0]
                if cartella not in create:
                    remoto.crea(cartella)
                    create.add(cartella)
                in_corso = dove + PARTE
                with f.open("rb") as aperto:
                    remoto.ftp.storbinary(f"STOR {in_corso}", aperto, 262144, lambda b: self._avanza(len(b)))
                remoto.dimentica(dove)
                arrivati = remoto.dimensione(in_corso)
                if arrivati is not None and arrivati != dimensione:
                    raise ErroreInvio(f"«{f.name}» è arrivato incompleto: riprova")
                if self.sostituisci and remoto.dimensione(dove) is not None:
                    remoto.ftp.delete(dove)
                remoto.ftp.rename(in_corso, dove)
                remoto.dimentica(dove)
                in_corso = None
        finally:
            remoto.chiudi()
            if in_corso:
                self._togli(in_corso)

    def _togli(self, percorso):
        """Il pezzo di file rimasto sul server, se si riesce."""
        try:
            remoto = Remoto(self.server)
            try:
                remoto.ftp.delete(percorso)
            finally:
                remoto.chiudi()
        except (*ftplib.all_errors, ValueError):
            pass

    def descrivi(self):
        velocita = self.velocita()
        return {
            "id": self.id,
            "nome": self.percorso.rsplit("/", 1)[-1],
            "server": self.server["nome"],
            "stato": self.stato,
            "errore": self.errore,
            "conflitto": self.conflitto,
            "file": self.file,
            "totale": self.totale,
            "fatti": self.fatti,
            "percento": 100 if self.stato == "finito" else min(self.fatti * 100 // max(self.totale, 1), 99),
            "velocita": velocita,
            "restano": (self.totale - self.fatti) // velocita if velocita else 0,
        }


class Posta:
    """Un invio per volta, nell'ordine in cui arrivano."""

    def __init__(self):
        self.lucchetto = threading.Condition()
        self.invii, self.coda, self.prossimo = {}, [], 1
        self.rubrica = Rubrica()

    def avvia(self):
        threading.Thread(target=self._lavora, daemon=True).start()

    def _lavora(self):
        while True:
            with self.lucchetto:
                while not self.coda:
                    self.lucchetto.wait()
                invio = self.coda.pop(0)
                invio.stato = "attivo"
            esito, errore, conflitto = "finito", "", False
            try:
                invio.esegui()
            except Annullato:
                esito, errore = "errore", "Interrotto"
            except ErroreInvio as e:
                esito, errore, conflitto = "errore", str(e), e.conflitto
            except ftplib.all_errors as e:
                esito, errore = "errore", spiega(e)
                print(f"errore del server: {type(e).__name__}")
            except Exception as e:
                esito, errore = "errore", "Invio non riuscito"
                print(f"errore inatteso: {type(e).__name__}")
            with self.lucchetto:
                invio.stato, invio.errore, invio.conflitto = esito, errore, conflitto
            print(f"invio: {esito}")

    def stato(self):
        with self.lucchetto:
            invii = [i.descrivi() for i in reversed(self.invii.values())]
        return {"invii": invii, "server": self.rubrica.pubblici()}

    def _accoda(self, invio):
        self.coda.append(invio)
        self.lucchetto.notify()

    def invia(self, corpo):
        percorso = corpo.get("percorso")
        if not trova(percorso):
            raise ErroreInvio("Il file non c'è più nella cartella dei download")
        if "id" in corpo and not isinstance(corpo["id"], str):
            raise ErroreInvio("Il server salvato non c'è più")
        salvato = corpo.get("id")
        if "indirizzo" not in corpo:
            server = self.rubrica.tutti().get(salvato)
            if not server:
                raise ErroreInvio("Il server salvato non c'è più")
        elif corpo.get("salva") is True:
            salvato, server = self.rubrica.salva(corpo)
        else:
            server, salvato = leggi_server(corpo), None
        with self.lucchetto:
            for i in self.invii.values():
                if i.percorso == percorso and i.server == server and i.stato in ("attesa", "attivo"):
                    raise ErroreInvio("Lo sto già inviando")
            invio = Invio(self.prossimo, percorso, server, salvato)
            self.prossimo += 1
            self.invii[invio.id] = invio
            self._accoda(invio)

    def _uno(self, corpo, *stati):
        id_ = corpo.get("id")
        invio = self.invii.get(id_) if type(id_) is int else None
        if not invio or invio.stato not in stati:
            raise ErroreInvio("Questo invio non c'è più")
        return invio

    def annulla(self, corpo):
        with self.lucchetto:
            invio = self._uno(corpo, "attesa", "attivo")
            invio.annullato.set()
            if invio in self.coda:
                self.coda.remove(invio)
                invio.stato, invio.errore = "errore", "Interrotto"

    def riprova(self, corpo):
        with self.lucchetto:
            invio = self._uno(corpo, "errore")
            invio.sostituisci = corpo.get("sostituisci") is True
            # Se intanto il server salvato è stato corretto, vale quello nuovo.
            invio.server = self.rubrica.tutti().get(invio.salvato, invio.server)
            invio.azzera()
            self._accoda(invio)

    def togli(self, corpo):
        with self.lucchetto:
            del self.invii[self._uno(corpo, "errore", "finito").id]


POSTA = Posta()
AZIONI = {
    "/invia": lambda c: POSTA.invia(c),
    "/annulla": lambda c: POSTA.annulla(c),
    "/riprova": lambda c: POSTA.riprova(c),
    "/togli": lambda c: POSTA.togli(c),
    "/salva": lambda c: POSTA.rubrica.salva(c),
    "/elimina": lambda c: POSTA.rubrica.elimina(c.get("id")),
}


class Gestore(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30

    def rispondi(self, codice, corpo):
        corpo = json.dumps(corpo).encode()
        self.send_response(codice)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        parti = urlsplit(self.path)
        if parti.path == "/stato":
            self.rispondi(200, POSTA.stato())
        elif parti.path == "/file":
            self.rispondi(200, elenco_file(parse_qs(parti.query).get("dentro", [None])[0]))
        else:
            self.rispondi(404, {"errore": "Pagina sconosciuta"})

    def do_POST(self):
        self.close_connection = True
        azione = AZIONI.get(self.path)
        if not azione:
            self.rispondi(404, {"errore": "Azione sconosciuta"})
            return
        try:
            corpo = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", "0")), 65536)))
            if not isinstance(corpo, dict):
                raise ValueError
        except ValueError:
            self.rispondi(400, {"errore": "Richiesta non valida"})
            return
        try:
            azione(corpo)
        except ErroreInvio as e:
            self.rispondi(400, {"errore": str(e)})
        else:
            self.rispondi(200, {"ok": True})

    def log_message(self, *args):
        """Niente nomi di file né indirizzi nei log."""


def lascia_root():
    """Si parte da root solo per dare la cartella dei dati all'utente degli
    stack, poi si resta quell'utente."""
    if os.getuid() != 0:
        return
    uid, gid = int(os.environ.get("PUID", "1000")), int(os.environ.get("PGID", "1000"))
    os.chown(DATI, uid, gid)
    os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)
    DATI.chmod(0o700)


if __name__ == "__main__":
    lascia_root()
    POSTA.avvia()
    print(f"In ascolto sulla porta {PORTA}")
    ThreadingHTTPServer(("", PORTA), Gestore).serve_forever()
