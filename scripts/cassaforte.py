#!/usr/bin/env python3
"""I file con le credenziali: cifrati su disco, in chiaro solo in RAM (INFRA-008).

    scripts/cassaforte.py apri     rimette in RAM quello che manca e cifra
                                   quello che è cambiato (anche dopo un riavvio)
    scripts/cassaforte.py stato    dice come sta ogni file, senza valori

Per ogni file (per esempio infra/tunnel/.env) la copia cifrata sta in
infra/vault/cifrati/, quella in chiaro in /dev/shm, e al suo posto c'è un
collegamento. Cifra `systemd-creds --user`: si apre solo su questa macchina e
solo dal suo utente. Un file modificato a mano, dal collegamento o
sostituendolo, si riprende da solo al giro dopo.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

RADICE = Path(os.environ.get("RON1N_DIR") or Path(__file__).resolve().parent.parent)
DOJO = Path(os.environ.get("DOJO_DIR", "/opt/ron1n-dojo"))
VAULT = RADICE / "infra" / "vault"
CIFRATI = VAULT / "cifrati"
RAM = Path(os.environ.get("CASSAFORTE_RAM", f"/dev/shm/ron1n-{os.getuid()}"))


class Errore(Exception):
    pass


def percorso(nome: str) -> Path:
    if nome.startswith("dojo:"):
        return DOJO / nome[5:]
    if nome.startswith("~/"):
        return Path.home() / nome[2:]
    return RADICE / nome


def protetti() -> list[str]:
    """I file nominati nella mappa, più quello del vault stesso."""
    regole = json.loads((VAULT / "mappa.json").read_text())
    nomi = {d["file"] for r in regole for d in r["destinazioni"]} | {"infra/vault/.env"}
    return sorted(n for n in nomi if percorso(n).is_symlink() or percorso(n).is_file())


def sigla(nome: str) -> str:
    return nome.replace("dojo:", "dojo-").replace("~/", "home-").replace("/", "-").replace(".", "_")


def _creds(verbo: str, nome: str, dati: bytes) -> bytes:
    r = subprocess.run(
        ["systemd-creds", verbo, "--user", f"--name={sigla(nome)}", "-", "-"], input=dati, capture_output=True,
        timeout=60)
    if r.returncode:
        raise Errore(f"{nome}: systemd-creds {verbo}: {r.stderr.decode(errors='replace').strip()[-200:]}")
    return r.stdout


def _scrivi(f: Path, dati: bytes) -> None:
    f.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = f.with_name(f.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as h:
        h.write(dati)
        h.flush()
        os.fsync(h.fileno())
    tmp.replace(f)


def cifrato(nome: str) -> Path:
    return CIFRATI / f"{sigla(nome)}.cred"


def in_ram(nome: str) -> Path:
    return RAM / sigla(nome)


def salva(nome: str, testo: str) -> None:
    """Cifra su disco, poi mette in RAM, poi il collegamento: in quest'ordine
    un'interruzione non perde mai l'unica copia."""
    if not testo.strip():
        raise Errore(f"{nome}: vuoto, non lo salvo")
    dati = testo.encode()
    prova = _creds("encrypt", nome, dati)
    if _creds("decrypt", nome, prova) != dati:
        raise Errore(f"{nome}: la copia cifrata non torna uguale")
    _scrivi(cifrato(nome), prova)
    RAM.mkdir(mode=0o700, exist_ok=True)
    if RAM.is_symlink() or RAM.stat().st_uid != os.getuid():
        raise Errore(f"{RAM} non è tua")
    RAM.chmod(0o700)
    _scrivi(in_ram(nome), dati)
    f = percorso(nome)
    if not (f.is_symlink() and f.readlink() == in_ram(nome)):
        tmp = f.with_name(f.name + ".link-tmp")
        tmp.unlink(missing_ok=True)
        tmp.symlink_to(in_ram(nome))
        tmp.replace(f)


def apri(nomi: list[str] | None = None) -> list[str]:
    """Riporta ogni file allo stato giusto. Ritorna cosa ha fatto."""
    fatto = []
    for nome in nomi or protetti():
        f, c = percorso(nome), cifrato(nome)
        su_disco = _creds("decrypt", nome, c.read_bytes()).decode() if c.is_file() else None
        if f.is_symlink() and not f.exists():
            if su_disco is None:
                raise Errore(f"{nome}: manca la copia cifrata")
            salva(nome, su_disco)
            fatto.append(f"{nome}: riaperto")
            continue
        testo = f.read_text()
        if not f.is_symlink() or testo != su_disco:
            salva(nome, testo)
            fatto.append(f"{nome}: cifrato")
    return fatto


def main() -> int:
    comando = sys.argv[1] if len(sys.argv) == 2 else ""
    try:
        if comando == "apri":
            for r in apri():
                print(r)
        elif comando == "stato":
            for n in protetti():
                f = percorso(n)
                stato = "IN CHIARO SU DISCO" if not f.is_symlink() else "cifrato, aperto" if f.exists() else "cifrato, chiuso"
                print(f"{stato:20} {f}")
        else:
            print(__doc__)
            return 2
    except (Errore, OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"cassaforte: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
