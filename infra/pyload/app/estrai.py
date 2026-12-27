#!/usr/bin/env python3
"""Estrae gli archivi della cartella dei download, ed elimina (INFRA-014,
INFRA-016).

Solo libreria standard, più 7z e unrar dell'immagine di pyLoad. Lo chiama
soltanto server.py, su una rete interna: qui non ci sono login. Accetta solo
nomi che vede nella cartella, mai percorsi.
"""

import json
import os
import re
import shutil
import subprocess
import tarfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DOWNLOAD = Path(os.environ.get("CARTELLA", "/downloads"))
PORTA = int(os.environ.get("PORTA", "8081"))
# Sotto questo spazio libero ci si ferma: sul disco stanno anche i torrent.
MARGINE = 1_000_000_000
SETTEZIP, UNRAR = ["7z"], ["unrar"]

TAR = re.compile(r"\.(tar(\.(gz|bz2|xz|zst))?|tgz|tbz2?|txz|tzst)$", re.IGNORECASE)
RAR = re.compile(r"(\.part0*1)?\.rar$", re.IGNORECASE)
ALTRA_PARTE = re.compile(r"\.part\d+\.rar$", re.IGNORECASE)
ZIP = re.compile(r"\.(7z|zip)(\.001)?$", re.IGNORECASE)
# La percentuale viene dopo spazi o ritorni indietro: così non si confonde con
# un «100%» nel nome di un file.
PERCENTO = re.compile(rb"(?:^|[\x08 ]{2})(\d{1,3})%")


class ErroreEstrazione(Exception):
    def __init__(self, messaggio, password=False):
        super().__init__(messaggio)
        self.password = password


class Annullata(Exception):
    pass


def cartella_di(nome):
    """Il nome della cartella estratta, o None se non è un archivio. Di un
    archivio in più parti conta solo la prima."""
    for forma in (TAR, RAR, ZIP):
        if m := forma.search(nome):
            if forma is RAR and not m[1] and ALTRA_PARTE.search(nome):
                return None
            return nome[: m.start()].rstrip(". ") or None
    return None


def parti_di(nome):
    """Le altre parti di un archivio diviso, di cui `nome` è la prima."""
    if m := re.fullmatch(r"(.+)\.part0*1\.rar", nome, re.IGNORECASE):
        forma = re.escape(m[1]) + r"\.part\d+\.rar"
    elif m := re.fullmatch(r"(.+\.(?:7z|zip))\.001", nome, re.IGNORECASE):
        forma = re.escape(m[1]) + r"\.\d{3}"
    elif m := re.fullmatch(r"(.+)\.rar", nome, re.IGNORECASE):
        forma = re.escape(m[1]) + r"\.r\d{2}"
    else:
        return []
    return [f.name for f in DOWNLOAD.iterdir() if f.name != nome and re.fullmatch(forma, f.name, re.IGNORECASE)]


def spiega(uscita):
    basso = uscita.lower()
    if "password" in basso or "encrypted" in basso:
        return ErroreEstrazione("Serve la password dell'archivio, o è sbagliata", password=True)
    if "no space" in basso or "write error" in basso:
        return ErroreEstrazione("Spazio sul disco finito")
    if "missing volume" in basso or "cannot find volume" in basso or "unexpected end" in basso:
        return ErroreEstrazione("L'archivio è incompleto, o manca una delle sue parti")
    if "crc failed" in basso or "checksum error" in basso or "data error" in basso:
        return ErroreEstrazione("L'archivio è rovinato: scaricalo di nuovo")
    return ErroreEstrazione("Non riesco ad aprire l'archivio")


class Lavoro:
    def __init__(self, nome, password=""):
        self.nome, self.password = nome, password
        self.stato, self.percento = "attesa", 0
        self.errore, self.chiede_password = "", False
        self.annullato = threading.Event()

    def controlla(self):
        if self.annullato.is_set():
            raise Annullata
        if shutil.disk_usage(DOWNLOAD).free < MARGINE:
            raise ErroreEstrazione("Spazio sul disco quasi finito: mi sono fermato")

    def esegui(self):
        archivio = DOWNLOAD / self.nome
        finale = DOWNLOAD / cartella_di(self.nome)
        # Si estrae di nascosto e si rinomina alla fine: la cartella con il suo
        # nome, se c'è, è completa.
        prova = DOWNLOAD / f".{finale.name}.estrazione"
        shutil.rmtree(prova, ignore_errors=True)
        try:
            if finale.exists():
                raise ErroreEstrazione("C'è già una cartella con quel nome")
            self.controlla()
            prova.mkdir()
            if TAR.search(self.nome):
                self._tar(archivio, prova)
            else:
                self._programma(archivio, prova)
            self.controlla()
            prova.rename(finale)
        finally:
            shutil.rmtree(prova, ignore_errors=True)

    def _tar(self, archivio, dove):
        lavoro = self

        class Letto:
            """Il file dell'archivio, contando quanto se ne è letto."""

            def __init__(self, f, totale):
                self.f, self.letti, self.totale, self.visto = f, 0, max(totale, 1), 0.0

            def read(self, n=-1):
                if time.monotonic() - self.visto > 0.5:
                    self.visto = time.monotonic()
                    lavoro.controlla()
                pezzo = self.f.read(n)
                self.letti += len(pezzo)
                lavoro.percento = min(self.letti * 100 // self.totale, 99)
                return pezzo

        try:
            with archivio.open("rb") as f, tarfile.open(
                fileobj=Letto(f, archivio.stat().st_size), mode="r|*"
            ) as t:
                # Il filtro rifiuta percorsi e collegamenti che escono da qui.
                t.extractall(dove, filter="data")
        except tarfile.FilterError as e:
            raise ErroreEstrazione("L'archivio contiene percorsi pericolosi: non lo estraggo") from e
        except OSError as e:
            raise spiega(str(e)) from e
        except (tarfile.TarError, EOFError, ValueError) as e:
            raise ErroreEstrazione("L'archivio è rovinato o incompleto") from e
        except Exception as e:
            if isinstance(e, (Annullata, ErroreEstrazione)):
                raise
            # lzma, zlib e zstd hanno ognuno il suo errore.
            raise ErroreEstrazione("L'archivio è rovinato o incompleto") from e

    def _programma(self, archivio, dove):
        # -p senza valore (o -p-) evita che resti in attesa di una password.
        if RAR.search(self.nome):
            comando = [*UNRAR, "x", "-y", "-o+", f"-p{self.password or '-'}", "--", str(archivio), f"{dove}/"]
        else:
            comando = [*SETTEZIP, "x", "-y", "-bsp1", "-bso0", f"-p{self.password}", f"-o{dove}", "--", str(archivio)]
        p = subprocess.Popen(
            comando,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=os.environ | {"LC_ALL": "C.UTF-8"},
        )
        coda = b""

        def leggi():
            nonlocal coda
            while pezzo := os.read(p.stdout.fileno(), 65536):
                coda = (coda + pezzo)[-16384:]
                if trovati := PERCENTO.findall(coda):
                    self.percento = max(self.percento, min(int(trovati[-1]), 99))

        lettore = threading.Thread(target=leggi, daemon=True)
        lettore.start()
        try:
            while True:
                try:
                    p.wait(timeout=0.5)
                    break
                except subprocess.TimeoutExpired:
                    self.controlla()
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            lettore.join(timeout=5)
            p.stdout.close()
        if p.returncode < 0:
            raise ErroreEstrazione("Estrazione fermata dal server: forse la memoria non basta")
        if p.returncode:
            raise spiega(coda.decode(errors="replace"))

    def descrivi(self):
        return {
            "stato": self.stato,
            "percento": self.percento,
            "errore": self.errore,
            "password": self.chiede_password,
        }


class Officina:
    """Un'estrazione per volta, nell'ordine in cui arrivano."""

    def __init__(self):
        self.lucchetto = threading.Condition()
        self.lavori, self.coda = {}, []

    def avvia(self):
        # Quello che un riavvio ha lasciato a metà.
        for resto in DOWNLOAD.glob(".*.estrazione"):
            shutil.rmtree(resto, ignore_errors=True)
        threading.Thread(target=self._lavora, daemon=True).start()

    def _lavora(self):
        while True:
            with self.lucchetto:
                while not self.coda:
                    self.lucchetto.wait()
                lavoro = self.coda.pop(0)
                lavoro.stato = "attivo"
            print("estraggo un archivio")
            try:
                lavoro.esegui()
                esito, errore, password = "finito", "", False
            except Annullata:
                esito, errore, password = "annullato", "", False
            except ErroreEstrazione as e:
                esito, errore, password = "errore", str(e), e.password
            except Exception as e:
                print(f"errore inatteso: {type(e).__name__}")
                esito, errore, password = "errore", "Estrazione non riuscita", False
            with self.lucchetto:
                lavoro.password = ""
                lavoro.stato, lavoro.errore, lavoro.chiede_password = esito, errore, password
                if esito == "annullato":
                    self.lavori.pop(lavoro.nome, None)
            print(f"estrazione: {esito}")

    def elenco(self):
        archivi = {}
        with self.lucchetto:
            for f in os.scandir(DOWNLOAD):
                cartella = cartella_di(f.name)
                if not cartella or f.name.startswith(".") or not f.is_file(follow_symlinks=False):
                    continue
                lavoro = self.lavori.get(f.name)
                archivi[f.name] = {
                    "cartella": cartella,
                    "estratto": (DOWNLOAD / cartella).is_dir(),
                    "dimensione": f.stat().st_size,
                    "lavoro": lavoro.descrivi() if lavoro and lavoro.stato != "finito" else None,
                }
        return archivi

    def estrai(self, nome, password):
        archivio = self.elenco().get(nome) if isinstance(nome, str) else None
        if not archivio:
            return 404, "L'archivio non c'è più"
        if archivio["estratto"]:
            return 409, "C'è già una cartella con quel nome"
        with self.lucchetto:
            vecchio = self.lavori.get(nome)
            if vecchio and vecchio.stato in ("attesa", "attivo"):
                return 409, "Lo sto già estraendo"
            self.lavori[nome] = lavoro = Lavoro(nome, password)
            self.coda.append(lavoro)
            self.lucchetto.notify()
        return 200, None

    def elimina(self, nome, cartella):
        """Toglie dal disco un file o una cartella; di un archivio tutte le
        parti e, se richiesto, anche la cartella estratta."""
        if not isinstance(nome, str) or nome not in os.listdir(DOWNLOAD) or nome.startswith("."):
            return 404, "Il file non c'è già più"
        estratta = cartella_di(nome)
        with self.lucchetto:
            for lavoro in self.lavori.values():
                if lavoro.stato in ("attesa", "attivo") and nome in (lavoro.nome, cartella_di(lavoro.nome)):
                    return 409, "Lo sto estraendo: prima interrompi"
            bersagli = [nome, *parti_di(nome)]
            if cartella and estratta and (DOWNLOAD / estratta).is_dir():
                bersagli.append(estratta)
            try:
                for b in bersagli:
                    f = DOWNLOAD / b
                    # Di un collegamento si toglie il collegamento, mai quello a cui porta.
                    if f.is_dir() and not f.is_symlink():
                        shutil.rmtree(f)
                    else:
                        f.unlink(missing_ok=True)
            except OSError as e:
                print(f"eliminazione: {type(e).__name__}")
                return 500, "Non riesco a eliminarlo del tutto"
            self.lavori.pop(nome, None)
        print("eliminato")
        return 200, None

    def annulla(self, nome):
        with self.lucchetto:
            lavoro = self.lavori.get(nome) if isinstance(nome, str) else None
            if not lavoro or lavoro.stato not in ("attesa", "attivo"):
                return 404, "Non lo sto estraendo"
            lavoro.annullato.set()
            if lavoro in self.coda:
                self.coda.remove(lavoro)
                del self.lavori[nome]
        return 200, None


OFFICINA = Officina()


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
        if self.path == "/archivi":
            self.rispondi(200, OFFICINA.elenco())
        else:
            self.rispondi(404, {"errore": "Pagina sconosciuta"})

    def do_POST(self):
        self.close_connection = True
        try:
            corpo = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", "0")), 65536)))
            nome, password = corpo.get("nome"), corpo.get("password") or ""
            if not isinstance(password, str) or "\0" in password:
                raise ValueError
        except (ValueError, AttributeError):
            self.rispondi(400, {"errore": "Richiesta non valida"})
            return
        if self.path == "/estrai":
            codice, errore = OFFICINA.estrai(nome, password)
        elif self.path == "/annulla":
            codice, errore = OFFICINA.annulla(nome)
        elif self.path == "/elimina":
            codice, errore = OFFICINA.elimina(nome, corpo.get("cartella") is True)
        else:
            codice, errore = 404, "Azione sconosciuta"
        self.rispondi(codice, {"errore": errore} if errore else {"ok": True})

    def log_message(self, *args):
        """Niente nomi di file nei log."""


if __name__ == "__main__":
    OFFICINA.avvia()
    print(f"In ascolto sulla porta {PORTA}")
    ThreadingHTTPServer(("", PORTA), Gestore).serve_forever()
