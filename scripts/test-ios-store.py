#!/usr/bin/env python3
"""Test di ios-store.py (IOSB-008) senza rete."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

qui = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ios_store", qui / "ios-store.py")
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)
BASE, DA = "https://ios.esempio.it/store", "https://github.com/x/y/releases/download/"


def app(bundle, da, n=1, **altro):
    return {"name": bundle, "bundleIdentifier": bundle, "versions": [
        {"version": f"1.{i}", "date": "2026-01-01", "downloadURL": f"{da}a{i}.ipa", "size": 9} for i in range(n, 0, -1)
    ]} | altro


class Prove(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.store = Path(t.name)
        (self.store / "Nostra.json").write_text(json.dumps(app("it.nostra", BASE + "/")))
        (self.store / "a1.ipa").write_text("ipa")
        self.conf = {"name": "casa", "apps": [
            {"tipo": "nostra", "bundle": "it.nostra", "file": "Nostra.json"},
            {"tipo": "source", "bundle": "it.altra", "url": "u", "scaricaDa": DA}]}
        self.altra = {"apps": [app("it.altra", DA, 8, version="vecchia"), app("it.estranea", DA)]}
        st.scarica = lambda url: self.altra

    def componi(self):
        s, avvisi = st.componi(self.conf, self.store, BASE)
        (self.store / "source.json").write_text(json.dumps(s))
        return s, avvisi

    def test_unisce_solo_le_app_scelte(self):
        s, avvisi = self.componi()
        self.assertEqual([a["bundleIdentifier"] for a in s["apps"]], ["it.nostra", "it.altra"])
        self.assertEqual(avvisi, [])
        self.assertEqual((s["apps"][1]["version"], len(s["apps"][1]["versions"])), ("1.8", st.VERSIONI))
        self.assertEqual(s["sourceURL"], BASE + "/source.json")

    def test_build_nella_versione(self):
        self.conf["apps"][1]["conBuild"] = True
        for i, v in enumerate(self.altra["apps"][0]["versions"]):
            v |= {"version": "1.1.0-beta.6", "buildVersion": str(205 - i)}
        a = self.componi()[0]["apps"][1]
        self.assertEqual([a["version"], a["versions"][1]["version"]], ["1.1.0-beta.6.205", "1.1.0-beta.6.204"])
        # La source di prima si riusa com'è: il numero non si aggiunge due volte.
        self.altra = {"apps": []}
        self.assertEqual(self.componi()[0]["apps"][1]["version"], "1.1.0-beta.6.205")

    def test_fonte_rotta_resta_com_era(self):
        self.componi()

        def rotta(_):
            raise OSError("rete")

        st.scarica = rotta
        s, avvisi = self.componi()
        self.assertEqual(s["apps"][1]["version"], "1.8")
        self.assertIn("resta com'era", avvisi[0])

    def test_download_da_un_altro_posto_rifiutato(self):
        self.altra["apps"][0]["versions"][0]["downloadURL"] = "https://altrove.it/a.ipa"
        s, avvisi = self.componi()
        self.assertEqual(len(s["apps"]), 1)
        self.assertIn("inatteso", avvisi[0])

    def test_ipa_nostra_mancante(self):
        (self.store / "a1.ipa").unlink()
        s, avvisi = self.componi()
        self.assertEqual([a["bundleIdentifier"] for a in s["apps"]], ["it.altra"])
        self.assertIn("manca", avvisi[0])


if __name__ == "__main__":
    unittest.main()
