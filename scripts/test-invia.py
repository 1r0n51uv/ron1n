#!/usr/bin/env python3
"""Test dell'invio via FTP (INFRA-015), con un server FTP finto."""

import importlib.util
import json
import re
import socket
import socketserver
import stat
import tempfile
import threading
import time
import unittest
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "infra/pyload/app/invia.py"
spec = importlib.util.spec_from_file_location("invia", FILE)
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)


class FtpFinto(socketserver.StreamRequestHandler):
    """Quanto basta di FTP: cartelle e file stanno in due dizionari."""

    def di(self, testo):
        self.wfile.write(testo.encode() + b"\r\n")

    def handle(self):
        s, qui, da, dati = self.server, "/", None, None
        self.di("220 pronto")
        while riga := self.rfile.readline():
            comando, _, arg = riga.decode().rstrip("\r\n").partition(" ")
            percorso = arg if arg.startswith("/") else f"{qui.rstrip('/')}/{arg}"
            if comando == "USER":
                utente = arg
                self.di("331 password")
            elif comando == "PASS":
                self.di("230 ok" if (utente, arg) == ("u", "p") else "530 no")
            elif comando == "TYPE":
                self.di("200 ok")
            elif comando == "CWD":
                self.di("250 ok" if percorso in s.cartelle else "550 no")
                qui = percorso if percorso in s.cartelle else qui
            elif comando == "MKD":
                s.cartelle.add(percorso)
                self.di(f'257 "{percorso}"')
            elif comando in ("PASV", "EPSV"):
                dati = socket.create_server(("127.0.0.1", 0))
                porta = dati.getsockname()[1]
                if comando == "EPSV":
                    self.di(f"229 ok (|||{porta}|)")
                else:
                    self.di(f"227 ok (127,0,0,1,{porta >> 8},{porta & 255})")
            elif comando == "MLSD" and s.mlsd and percorso.rstrip("/") in s.cartelle | {""}:
                self.di("150 ecco")
                c, _ = dati.accept()
                base = percorso.rstrip("/") + "/"
                for f, corpo in s.file.items():
                    if f.startswith(base) and "/" not in f[len(base) :]:
                        c.sendall(f"type=file;size={len(corpo)}; {f[len(base) :]}\r\n".encode())
                c.close()
                self.di("226 fatto")
            elif comando == "SIZE" and percorso in s.file:
                self.di(f"213 {len(s.file[percorso])}")
            elif comando == "STOR":
                self.di("150 manda")
                c, _ = dati.accept()
                s.file[percorso] = b""
                while pezzo := c.recv(65536):
                    s.file[percorso] += pezzo
                    if s.lento:
                        time.sleep(0.02)
                c.close()
                if s.perde:
                    s.file[percorso] = s.file[percorso][:-1]
                self.di("226 fatto")
            elif comando == "RNFR":
                da = percorso
                self.di("350 e poi")
            elif comando == "RNTO":
                s.file[percorso] = s.file.pop(da)
                self.di("250 ok")
            elif comando == "DELE" and percorso in s.file:
                del s.file[percorso]
                self.di("250 ok")
            else:
                self.di("550 no")


class Invia(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        srv.DOWNLOAD, srv.DATI = Path(tmp.name) / "download", Path(tmp.name) / "dati"
        srv.DOWNLOAD.mkdir()
        srv.DATI.mkdir()
        (srv.DOWNLOAD / "gioco/sotto").mkdir(parents=True)
        (srv.DOWNLOAD / "gioco/a.txt").write_text("ciao")
        (srv.DOWNLOAD / "gioco/sotto/è b.pkg").write_bytes(b"x" * 500_000)
        (srv.DOWNLOAD / "solo.txt").write_text("solo")
        (srv.DOWNLOAD / ".nascosto").write_text("x")
        (srv.DOWNLOAD / "link").symlink_to("/etc/passwd")

        socketserver.ThreadingTCPServer.allow_reuse_address = True
        self.ftp = socketserver.ThreadingTCPServer(("127.0.0.1", 0), FtpFinto)
        self.ftp.daemon_threads = True
        self.ftp.cartelle, self.ftp.file = {"/"}, {}
        self.ftp.mlsd, self.ftp.lento, self.ftp.perde = True, False, False
        threading.Thread(target=self.ftp.serve_forever, daemon=True).start()
        self.addCleanup(self.ftp.server_close)
        self.addCleanup(self.ftp.shutdown)

        self.server = {
            "nome": "Prova",
            "indirizzo": f"ftp://127.0.0.1:{self.ftp.server_address[1]}/",
            "utente": "u",
            "password": "p",
            "cartella": "dati/pkgs/",
        }
        self.posta = srv.Posta()
        self.posta.avvia()

    def primo(self):
        return self.posta.stato()["invii"][0]

    def aspetta(self, condizione):
        fine = time.monotonic() + 15
        while not condizione():
            self.assertLess(time.monotonic(), fine, "troppo lento")
            time.sleep(0.02)

    def invia(self, percorso, **altro):
        self.posta.invia({"percorso": percorso, **self.server, **altro})
        self.aspetta(lambda: self.primo()["stato"] in ("finito", "errore"))
        return self.primo()

    def test_cartella_intera(self):
        for mlsd in (True, False):
            self.ftp.mlsd = mlsd
            self.ftp.file.clear()
            i = self.invia("gioco")
            self.assertEqual((i["stato"], i["percento"], i["fatti"]), ("finito", 100, 500_004), i["errore"])
            self.assertEqual(
                {f: len(c) for f, c in self.ftp.file.items()},
                {"/dati/pkgs/gioco/a.txt": 4, "/dati/pkgs/gioco/sotto/è b.pkg": 500_000},
            )

    def test_un_file_della_cartella(self):
        self.assertEqual(self.invia("gioco/a.txt")["stato"], "finito")
        self.assertEqual(self.ftp.file, {"/dati/pkgs/a.txt": b"ciao"})

    def test_non_sostituisce_senza_chiedere(self):
        self.ftp.cartelle |= {"/dati", "/dati/pkgs"}
        self.ftp.file["/dati/pkgs/solo.txt"] = b"un altro"
        i = self.invia("solo.txt")
        self.assertTrue(i["conflitto"])
        self.assertEqual(self.ftp.file["/dati/pkgs/solo.txt"], b"un altro")
        self.posta.riprova({"id": i["id"], "sostituisci": True})
        self.aspetta(lambda: self.primo()["stato"] == "finito")
        self.assertEqual(self.ftp.file, {"/dati/pkgs/solo.txt": b"solo"})

    def test_interrotto_non_lascia_pezzi(self):
        self.ftp.lento = True
        (srv.DOWNLOAD / "grande").write_bytes(b"x" * 40_000_000)
        self.posta.invia({"percorso": "grande", **self.server})
        self.aspetta(lambda: self.primo()["percento"] > 0)
        self.assertLess(self.primo()["percento"], 100)
        self.posta.annulla({"id": self.primo()["id"]})
        self.aspetta(lambda: self.primo()["stato"] == "errore")
        self.assertEqual(self.primo()["errore"], "Interrotto")
        self.assertNotIn("/dati/pkgs/grande", self.ftp.file)

    def test_arrivo_incompleto(self):
        self.ftp.perde = True
        self.assertIn("incompleto", self.invia("solo.txt")["errore"])
        self.assertNotIn("/dati/pkgs/solo.txt", self.ftp.file)

    def test_errori_del_server(self):
        self.assertIn("password", self.invia("solo.txt", password="x")["errore"])
        libera = socket.create_server(("127.0.0.1", 0))
        porta = libera.getsockname()[1]
        libera.close()
        self.assertIn("acceso", self.invia("solo.txt", indirizzo="127.0.0.1", porta=porta)["errore"])
        self.assertIn("cifrato", self.invia("solo.txt", cifrato=True)["errore"])

    def test_server_salvati(self):
        self.invia("solo.txt", salva=True)
        (s,) = self.posta.stato()["server"]
        self.assertEqual((s["nome"], s["indirizzo"], s["cartella"]), ("Prova", "127.0.0.1", "/dati/pkgs"))
        self.assertNotIn("password", s)
        self.assertEqual(stat.S_IMODE((srv.DATI / "server.json").stat().st_mode), 0o600)

        # Senza riscriverla, la password resta; con un altro utente no.
        self.posta.rubrica.salva({**s, "nome": "Nuovo", "password": ""})
        self.assertEqual(self.posta.rubrica.tutti()[s["id"]]["password"], "p")
        self.posta.invia({"percorso": "gioco/a.txt", "id": s["id"]})
        self.aspetta(lambda: self.primo()["stato"] == "finito")
        self.assertEqual(self.primo()["server"], "Nuovo")
        self.posta.rubrica.salva({**s, "utente": "altro", "password": ""})
        self.assertEqual(self.posta.rubrica.tutti()[s["id"]]["password"], "")

        self.posta.rubrica.elimina(s["id"])
        self.assertEqual(self.posta.stato()["server"], [])
        self.assertNotIn('"p"', json.dumps(self.posta.stato()))

    def test_non_salvato(self):
        self.invia("solo.txt")
        self.assertEqual(self.posta.stato()["server"], [])

    def test_solo_i_download(self):
        for percorso in ("../dati", "/etc/passwd", "gioco/../../dati", "link", ".nascosto", "assente", "", None, 3):
            with self.assertRaises(srv.ErroreInvio, msg=percorso):
                self.posta.invia({"percorso": percorso, **self.server})
        self.assertEqual({f["nome"] for f in srv.elenco_file()}, {"gioco", "solo.txt"})
        self.assertEqual([f["percorso"] for f in srv.elenco_file("gioco")], ["a.txt", "sotto/è b.pkg"])
        self.assertEqual(srv.elenco_file("../dati"), [])

    def test_dati_non_validi(self):
        for sbagliato in (
            {"indirizzo": ""},
            {"indirizzo": "a b"},
            {"porta": 70000, "indirizzo": "a"},
            {"porta": "x", "indirizzo": "a"},
            {"cartella": "a\r\nDELE b"},
            {"password": 3},
        ):
            with self.assertRaises(srv.ErroreInvio, msg=sbagliato):
                self.posta.invia({"percorso": "solo.txt", **self.server, **sbagliato})

    def test_nomi_nei_messaggi(self):
        self.assertTrue(re.search("spazio", srv.spiega(srv.ftplib.error_perm("552 full"))))


if __name__ == "__main__":
    unittest.main()
