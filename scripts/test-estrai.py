#!/usr/bin/env python3
"""Test dell'estrazione degli archivi (INFRA-014), con un 7z finto."""

import importlib.util
import io
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "infra/pyload/app/estrai.py"
spec = importlib.util.spec_from_file_location("estrai", FILE)
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)

# Il contenuto dell'archivio dice al 7z finto come comportarsi.
FINTO = r"""
import sys, time
from pathlib import Path
opzioni = sys.argv[1:sys.argv.index("--")]
modo = Path(sys.argv[-1]).read_text()
dove = Path(next(o[2:] for o in opzioni if o.startswith("-o")))
password = next(o[2:] for o in opzioni if o.startswith("-p"))
if modo == "chiuso" and password != "segreta":
    sys.exit("ERROR: Wrong password : a.txt")
if modo == "rotto":
    sys.exit("ERROR: CRC Failed : a.txt")
(dove / "a.txt").write_text("ciao")
for n in (10, 40):
    sys.stdout.write("\b\b\b\b    \b\b\b\b %d%% 1 - parte 100%% vero.txt" % n)
    sys.stdout.flush()
if modo == "lento":
    time.sleep(30)
"""


class Estrai(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name) / "download"
        self.d.mkdir()
        finto = Path(self.tmp.name) / "7z.py"
        finto.write_text(FINTO)
        srv.DOWNLOAD, srv.SETTEZIP, srv.MARGINE = self.d, [sys.executable, str(finto)], 0
        self.o = srv.Officina()

    def lavoro(self, nome):
        return self.o.elenco()[nome]["lavoro"]

    def aspetta(self, condizione):
        fine = time.monotonic() + 10
        while not condizione():
            self.assertLess(time.monotonic(), fine, "troppo lento")
            time.sleep(0.02)

    def estrai(self, nome, password=""):
        self.assertEqual(self.o.estrai(nome, password), (200, None))
        self.aspetta(lambda: (self.lavoro(nome) or {}).get("stato") not in ("attesa", "attivo"))
        return self.lavoro(nome)

    def resti(self):
        return [f.name for f in self.d.iterdir() if f.name.startswith(".")]

    def test_nome_della_cartella(self):
        for nome, cartella in {
            "Film.2026.zip": "Film.2026",
            "a.7z": "a",
            "a.7z.001": "a",
            "a.7z.002": None,
            "a.rar": "a",
            "a.part1.rar": "a",
            "a.part01.rar": "a",
            "a.part2.rar": None,
            "a.part10.rar": None,
            "a.tar.gz": "a",
            "a.TGZ": "a",
            "a.txt": None,
            ".zip": None,
            "...zip": None,
        }.items():
            self.assertEqual(srv.cartella_di(nome), cartella, nome)

    def test_estrae_accanto(self):
        (self.d / "gioco.7z").write_text("bene")
        self.o.avvia()
        self.assertIsNone(self.estrai("gioco.7z"))
        self.assertEqual((self.d / "gioco/a.txt").read_text(), "ciao")
        self.assertTrue((self.d / "gioco.7z").exists())
        self.assertTrue(self.o.elenco()["gioco.7z"]["estratto"])
        self.assertEqual(self.o.estrai("gioco.7z", "")[0], 409)
        self.assertEqual(self.resti(), [])

    def test_percentuale_e_interruzione(self):
        (self.d / "a.zip").write_text("lento")
        (self.d / "b.zip").write_text("bene")
        self.o.avvia()
        self.o.estrai("a.zip", "")
        self.o.estrai("b.zip", "")
        self.aspetta(lambda: self.lavoro("a.zip")["percento"] == 40)
        self.assertEqual(self.lavoro("b.zip")["stato"], "attesa")
        self.assertEqual(self.o.estrai("a.zip", "")[0], 409)
        self.assertEqual(self.o.annulla("b.zip"), (200, None))
        self.assertIsNone(self.lavoro("b.zip"))
        self.assertEqual(self.o.annulla("a.zip"), (200, None))
        self.aspetta(lambda: self.lavoro("a.zip") is None)
        self.assertFalse((self.d / "a").exists())
        self.assertEqual(self.resti(), [])
        self.assertEqual(self.o.annulla("a.zip")[0], 404)

    def test_password_ed_errori(self):
        (self.d / "a.zip").write_text("chiuso")
        (self.d / "b.zip").write_text("rotto")
        self.o.avvia()
        self.assertTrue(self.estrai("a.zip")["password"])
        self.assertFalse((self.d / "a").exists())
        self.assertIsNone(self.estrai("a.zip", "segreta"))
        self.assertIn("rovinato", self.estrai("b.zip")["errore"])
        self.assertEqual(self.resti(), [])

    def tar(self, nome, percorso):
        with tarfile.open(self.d / nome, "w:gz") as t:
            voce = tarfile.TarInfo(percorso)
            voce.size = 4
            t.addfile(voce, io.BytesIO(b"ciao"))

    def test_tar(self):
        self.tar("bene.tar.gz", "dentro/a.txt")
        self.tar("male.tgz", "../../fuori.txt")
        (self.d / "rotto.tar.gz").write_bytes((self.d / "bene.tar.gz").read_bytes()[:40])
        self.o.avvia()
        self.assertIsNone(self.estrai("bene.tar.gz"))
        self.assertEqual((self.d / "bene/dentro/a.txt").read_text(), "ciao")
        self.assertIn("pericolosi", self.estrai("male.tgz")["errore"])
        self.assertEqual(self.estrai("rotto.tar.gz")["stato"], "errore")
        self.assertFalse((Path(self.tmp.name) / "fuori.txt").exists())
        self.assertEqual(self.resti(), [])

    def test_spazio_finito(self):
        (self.d / "a.zip").write_text("bene")
        srv.MARGINE = 1 << 62
        self.o.avvia()
        self.assertIn("Spazio", self.estrai("a.zip")["errore"])

    def test_elimina(self):
        (self.d / "a.zip").write_text("bene")
        (self.d / "a").mkdir()
        (self.d / "a/x").write_text("x")
        self.assertEqual(self.o.elimina("a.zip", False), (200, None))
        self.assertTrue((self.d / "a/x").exists())
        (self.d / "a.zip").write_text("bene")
        self.assertEqual(self.o.elimina("a.zip", True), (200, None))
        self.assertEqual(list(self.d.iterdir()), [])
        self.assertEqual(self.o.elimina("a.zip", True)[0], 404)

    def test_elimina_tutte_le_parti(self):
        for nome in ("f.part1.rar", "f.part2.rar", "g.7z.001", "g.7z.002", "h.rar", "h.r00", "f.txt", "g.7z"):
            (self.d / nome).write_text("x")
        for nome in ("f.part1.rar", "g.7z.001", "h.rar"):
            self.assertEqual(self.o.elimina(nome, False), (200, None))
        self.assertEqual({f.name for f in self.d.iterdir()}, {"f.txt", "g.7z"})

    def test_elimina_solo_quello_che_vede(self):
        fuori = Path(self.tmp.name) / "fuori"
        fuori.mkdir()
        (fuori / "x").write_text("x")
        (self.d / ".a.estrazione").mkdir()
        for nome in ("", ".", "..", "../fuori", str(fuori), ".a.estrazione", "assente", None, 3):
            self.assertEqual(self.o.elimina(nome, True)[0], 404, nome)
        (self.d / "link").symlink_to(fuori)
        self.assertEqual(self.o.elimina("link", True), (200, None))
        self.assertTrue((fuori / "x").exists())

    def test_non_elimina_mentre_estrae(self):
        (self.d / "a.zip").write_text("lento")
        self.o.avvia()
        self.o.estrai("a.zip", "")
        self.aspetta(lambda: self.lavoro("a.zip")["percento"] == 40)
        self.assertEqual(self.o.elimina("a.zip", False)[0], 409)
        self.o.annulla("a.zip")
        self.aspetta(lambda: self.lavoro("a.zip") is None)
        self.assertEqual(self.o.elimina("a.zip", False), (200, None))

    def test_solo_archivi_della_cartella(self):
        (Path(self.tmp.name) / "fuori.zip").write_text("bene")
        (self.d / "link.zip").symlink_to(Path(self.tmp.name) / "fuori.zip")
        (self.d / "nota.txt").write_text("x")
        for nome in ("../fuori.zip", "link.zip", "nota.txt", "assente.zip", None, 3):
            self.assertEqual(self.o.estrai(nome, "")[0], 404, nome)

    def test_avvio_toglie_i_resti(self):
        (self.d / ".a.estrazione").mkdir()
        (self.d / ".a.estrazione/x").write_text("x")
        self.o.avvia()
        self.assertEqual(self.resti(), [])


if __name__ == "__main__":
    unittest.main()
