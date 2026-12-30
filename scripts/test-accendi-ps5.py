#!/usr/bin/env python3
"""Test di chi sveglia la PS5 (INFRA-023), con una console finta."""

import os
import socket
import subprocess
import sys
import unittest
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "infra/homeassistant/packages/accendi_ps5.py"


def lancia(**ambiente):
    return subprocess.run([sys.executable, FILE], env={"PATH": os.environ["PATH"], **ambiente}, capture_output=True, text=True, timeout=10)


class Accendi(unittest.TestCase):
    def test_manda_il_codice_alla_console(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as console:
            console.bind(("127.0.0.1", 9302))
            console.settimeout(5)
            self.assertEqual(lancia(PS5_IP="127.0.0.1", PS5_CODICE="1234567890").returncode, 0)
            righe = console.recv(1024).decode().splitlines()
        self.assertEqual(righe[0], "WAKEUP * HTTP/1.1")
        self.assertIn("user-credential:1234567890", righe)
        self.assertIn("device-discovery-protocol-version:00030010", righe)

    def test_dice_cosa_manca(self):
        for ambiente, manca in (
            ({}, "PS5_IP"),
            ({"PS5_IP": "casa", "PS5_CODICE": "1"}, "PS5_IP"),
            ({"PS5_IP": "127.0.0.1"}, "PS5_CODICE"),
            ({"PS5_IP": "127.0.0.1", "PS5_CODICE": "1\napp-type:x"}, "PS5_CODICE"),
        ):
            esito = lancia(**ambiente)
            self.assertNotEqual(esito.returncode, 0)
            self.assertIn(manca, esito.stderr)


if __name__ == "__main__":
    unittest.main()
