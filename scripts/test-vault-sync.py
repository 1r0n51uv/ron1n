#!/usr/bin/env python3
"""Test di vault-sync.py (INFRA-007) su cartelle finte: niente Docker né vault."""

import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

tmp = tempfile.TemporaryDirectory()
BASE = Path(tmp.name)
os.environ["RON1N_DIR"], os.environ["DOJO_DIR"] = str(BASE / "ron1n"), str(BASE / "dojo")
qui = Path(__file__).resolve().parent
os.environ["CASSAFORTE_RAM"] = str(BASE / "ram")
spec = importlib.util.spec_from_file_location("vault_sync", qui / "vault-sync.py")
vs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vs)

# systemd-creds finto: capovolge i byte, così il "cifrato" non è il testo.
cf = vs.cassaforte
cf._creds = lambda verbo, nome, dati: dati[::-1]

REGOLE = [
    {"id": "qbt", "nome": "qBittorrent", "applica": True, "destinazioni": [
        {"file": "infra/torrent/.env", "chiave": "QBT_PASSWORD"},
        {"file": "infra/ron1nos/.env", "chiave": "QBT_PASSWORD"},
        {"file": "infra/torrent/.env", "chiave": "QBT_USERNAME", "campo": "utente"}]},
    {"id": "bot", "nome": "Bot", "applica": True, "destinazioni": [
        {"file": "dojo:dojo.env", "chiave": "CHOPPER_TELEGRAM_BOT_TOKEN"}]},
    {"id": "db", "nome": "Database", "applica": False, "destinazioni": [
        {"file": "infra/torrent/.env", "chiave": "ALTRO"}]},
]


class Prove(unittest.TestCase):
    def setUp(self):
        for cartella in ("ron1n", "dojo", "ram"):
            shutil.rmtree(BASE / cartella, ignore_errors=True)
        for f, testo in {
            "ron1n/infra/torrent/.env": "# commento\nQBT_USERNAME=admin\nQBT_PASSWORD='vec#chia'\nALTRO=resta\n",
            "ron1n/infra/ron1nos/.env": "QBT_PASSWORD='vec#chia'\n",
            "ron1n/infra/vault/.env": "VAULT_SERVER_PASSWORD=x\n",
            "ron1n/infra/vault/mappa.json": json.dumps(REGOLE),
            "dojo/dojo.env": "CHOPPER_TELEGRAM_BOT_TOKEN=1:a\n",
        }.items():
            (BASE / f).parent.mkdir(parents=True, exist_ok=True)
            (BASE / f).write_text(testo)
        self.voci = {
            "qbt": {"valore": "vec#chia", "utente": "admin"}, "bot": {"valore": "1:a", "utente": ""},
            "db": {"valore": "diverso", "utente": ""}}
        self.riavviati = []
        vs.cli = lambda *a, **k: json.dumps(self.voci)
        vs.riavvia = self.riavviati.append

    def test_uguale_non_tocca_niente(self):
        prima = (BASE / "ron1n/infra/torrent/.env").read_text()
        vs.applica(False)
        self.assertEqual(self.riavviati, [])
        self.assertEqual((BASE / "ron1n/infra/torrent/.env").read_text(), prima)

    def test_un_valore_in_due_file(self):
        self.voci["qbt"]["valore"] = "nu$ova 1"
        vs.applica(False)
        self.assertEqual(sorted(self.riavviati), ["ron1nos", "torrent"])
        testo = (BASE / "ron1n/infra/torrent/.env").read_text()
        self.assertIn("QBT_PASSWORD='nu$ova 1'\n", testo)
        self.assertIn("# commento\n", testo)
        self.assertIn("ALTRO=resta\n", testo)
        self.assertEqual((BASE / "ron1n/infra/torrent/.env").stat().st_mode & 0o777, 0o600)
        self.assertTrue((BASE / "ron1n/infra/torrent/.env").is_symlink())

    def test_prova_non_scrive(self):
        self.voci["bot"]["valore"] = "2:b"
        vs.applica(True)
        self.assertEqual(self.riavviati, [])
        self.assertIn("1:a", (BASE / "dojo/dojo.env").read_text())

    def test_vuoto_o_mancante_ferma_tutto(self):
        for rotto in ({"valore": "", "utente": ""}, None):
            self.voci["qbt"]["valore"] = "nuova"
            self.voci["bot"] = rotto
            with self.assertRaises(vs.Errore) as e:
                vs.applica(False)
            self.assertNotIn("nuova", str(e.exception))
            self.assertIn("vec#chia", (BASE / "ron1n/infra/torrent/.env").read_text())
        self.assertEqual(self.riavviati, [])

    def test_valori_che_romperebbero_il_file(self):
        for v in ("a\nB=1", " a", "a'b"):
            self.voci["qbt"]["valore"] = v
            with self.assertRaises(vs.Errore):
                vs.applica(False)

    def test_riavvio_fallito_si_riprova(self):
        self.voci["bot"]["valore"] = "2:b"

        def rotto(_):
            raise vs.Errore("no")

        vs.riavvia = rotto
        with self.assertRaises(vs.Errore):
            vs.applica(False)
        vs.riavvia = self.riavviati.append
        vs.applica(False)
        self.assertEqual(self.riavviati, ["dojo"])
        vs.applica(False)
        self.assertEqual(self.riavviati, ["dojo"])

    def test_cassaforte_dopo_un_riavvio(self):
        f = BASE / "ron1n/infra/torrent/.env"
        prima = f.read_text()
        cf.apri()
        self.assertTrue(f.is_symlink())
        in_chiaro = [p for p in (BASE / "ron1n").rglob("*") if p.is_file() and not p.is_symlink() and b"vec#chia" in p.read_bytes()]
        self.assertEqual(in_chiaro, [])
        shutil.rmtree(BASE / "ram")
        self.assertFalse(f.exists())
        self.assertTrue(any("riaperto" in r for r in cf.apri()))
        self.assertEqual(f.read_text(), prima)
        self.assertEqual(cf.apri(), [])

    def test_cassaforte_riprende_un_file_modificato_a_mano(self):
        f = BASE / "ron1n/infra/torrent/.env"
        cf.apri()
        f.write_text("QBT_PASSWORD=dal-collegamento\n")
        cf.apri()
        f.unlink()
        shutil.rmtree(BASE / "ram")
        f.write_text("QBT_PASSWORD=sostituito\n")
        cf.apri()
        shutil.rmtree(BASE / "ram")
        cf.apri()
        self.assertEqual(f.read_text(), "QBT_PASSWORD=sostituito\n")

    def test_cassaforte_non_salva_un_file_vuoto(self):
        f = BASE / "ron1n/infra/torrent/.env"
        cf.apri()
        f.write_text("")
        with self.assertRaises(cf.Errore):
            cf.apri()
        shutil.rmtree(BASE / "ram")
        cf.apri()
        self.assertIn("vec#chia", f.read_text())

    def test_mappa_vera(self):
        regole = json.loads((qui.parent / "infra/vault/mappa.json").read_text())
        ids = [r["id"] for r in regole]
        self.assertEqual(len(ids), len(set(ids)))
        for r in regole:
            self.assertIn(r["categoria"], ("Dojo", "ron1nOS", "Server", "Non modificare"))
            self.assertIn(" · ", r["nome"])
            self.assertFalse(r["applica"] and r["categoria"] == "Non modificare")
            for d in r["destinazioni"]:
                f = d["file"]
                if f.startswith("infra/"):
                    esempio = (qui.parent / f).with_name(".env.example").read_text()
                    self.assertIn(d["chiave"] + "=", esempio, r["id"])


if __name__ == "__main__":
    unittest.main()
