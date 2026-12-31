#!/usr/bin/env python3
"""Sveglia la PS5 dal riposo, come fa l'app PS Remote Play (INFRA-023).

Le manda un messaggio UDP con il codice ottenuto collegandosi una volta alla
console. PS5_IP e PS5_CODICE arrivano dall'ambiente, così il codice non compare
tra i processi. La console non risponde: se si è accesa lo dice il broker MQTT.
"""

import ipaddress
import os
import socket
import sys
import time

PORTA = 9302


def messaggio(codice: str) -> bytes:
    righe = [
        "WAKEUP * HTTP/1.1",
        f"user-credential:{codice}",
        "client-type:vr",
        "auth-type:R",
        "model:w",
        "app-type:r",
        "device-discovery-protocol-version:00030010",
    ]
    return ("\n".join(righe) + "\n").encode()


def main() -> None:
    try:
        ip = str(ipaddress.IPv4Address(os.environ.get("PS5_IP", "")))
    except ValueError:
        sys.exit("PS5_IP manca o non è un indirizzo")
    codice = os.environ.get("PS5_CODICE", "")
    if not (codice.isascii() and codice.isdigit()):
        sys.exit("PS5_CODICE manca o non è un numero")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        # UDP può perdersi per strada.
        for _ in range(3):
            s.sendto(messaggio(codice), (ip, PORTA))
            time.sleep(0.3)


if __name__ == "__main__":
    main()
