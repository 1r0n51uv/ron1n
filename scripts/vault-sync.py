#!/usr/bin/env python3
"""Porta le credenziali dal vault ai .env dei servizi (INFRA-007).

    scripts/vault-sync.py              applica i cambi e riavvia chi serve
    scripts/vault-sync.py --prova      dice cosa cambierebbe e basta
    scripts/vault-sync.py --importa    crea nel vault le voci della mappa che
                                       mancano e ne riordina nomi e categorie
    scripts/vault-sync.py --metti ID   cambia o aggiunge un valore, chiesto da
                                       tastiera, e lo porta ai servizi
    scripts/vault-sync.py --invita EMAIL   ti rende proprietario della raccolta
    scripts/vault-sync.py --backup     copia del vault in ~/vault-backup

Quale voce va in quale file lo dice infra/vault/mappa.json. Il vault è la
fonte; i .env restano come copia, cifrata su disco (cassaforte.py), così i
servizi partono anche se è spento. Se una voce manca o è vuota non si tocca
niente. Quelle con `applica: false` non si scrivono mai: sono chiavi che non
basta cambiare in un .env.
Non stampa mai un valore. Solo libreria standard.
"""

import argparse
import datetime
import fcntl
import getpass
import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cassaforte  # noqa: E402
from cassaforte import DOJO, RADICE, VAULT, Errore, percorso  # noqa: E402

RIGA = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$")
# In un .env di Compose il resto va fra apici, o $ e # cambierebbero senso.
SEMPLICE = re.compile(r"[A-Za-z0-9_./:@+=,~-]+")
COPIE = 14


def servizio(nome: str) -> str | None:
    """Chi riavviare quando cambia un file."""
    if nome.startswith("dojo:"):
        return "dojo"
    m = re.fullmatch(r"infra/([a-z0-9-]+)/\.env", nome)
    return m[1] if m else None


def senza_apici(v: str) -> str:
    v = v.strip()
    return v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"" else v


def leggi_env(f: Path) -> dict[str, str]:
    return {m[1]: senza_apici(m[2]) for r in f.read_text().splitlines() if (m := RIGA.match(r))}


def scrivibile(nome: str, valore: str) -> str:
    """Il valore come va scritto nel file, o un errore se non ci può stare."""
    if re.search(r"[\x00-\x1f\x7f]", valore) or valore != valore.strip():
        raise Errore("ha a capo, tabulazioni o spazi ai bordi")
    # dojo.sh legge i file del dojo riga per riga, senza togliere gli apici.
    if nome.startswith("dojo:"):
        if valore[0] in "'\"" or (nome != "dojo:dojo.env" and not SEMPLICE.fullmatch(valore)):
            raise Errore("ha caratteri che il dojo non accetta: usa lettere, numeri e . _ - / : @ + =")
        return valore
    if SEMPLICE.fullmatch(valore):
        return valore
    if "'" in valore:
        raise Errore("contiene un apice, che in un .env non si può scrivere")
    return f"'{valore}'"


def scrivi_env(nome: str, nuovi: dict[str, str]) -> None:
    """Cambia o aggiunge le chiavi, lascia il resto com'è. Su disco va cifrato."""
    mancano = dict(nuovi)
    righe = []
    for r in percorso(nome).read_text().splitlines():
        m = RIGA.match(r)
        if m and m[1] in nuovi:
            mancano.pop(m[1], None)
            r = f"{m[1]}={nuovi[m[1]]}"
        righe.append(r)
    righe += [f"{k}={v}" for k, v in mancano.items()]
    cassaforte.salva(nome, "\n".join(righe) + "\n")


def compose(*args: str, dentro: str = "") -> str:
    r = subprocess.run(
        ["docker", "compose", "--project-directory", str(VAULT), "-f", str(VAULT / "compose.yaml"), *args],
        input=dentro, capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise Errore((r.stderr.strip().splitlines() or ["errore sconosciuto"])[-1])
    return r.stdout


def cli(*args: str, dentro: str = "") -> str:
    return compose("run", "--rm", "-T", "--no-deps", "cli", *args, dentro=dentro)


def mappa() -> list[dict]:
    return json.loads((VAULT / "mappa.json").read_text())


def cambi(voci: dict, regole: list[dict]) -> dict[str, dict[str, str]]:
    """{file: {chiave: valore da scrivere}}, solo dove il vault è diverso."""
    problemi, uscita = [], {}
    for v in regole:
        if not v["applica"]:
            continue
        for d in v["destinazioni"]:
            campo = d.get("campo", "valore")
            valore = (voci.get(v["id"]) or {}).get(campo, "")
            if not valore:
                problemi.append(f"{v['nome']}: {campo} vuoto o voce mancante nel vault")
                continue
            try:
                scritto = scrivibile(d["file"], valore)
            except Errore as e:
                problemi.append(f"{v['nome']}: {campo} {e}")
                continue
            f = percorso(d["file"])
            if not f.is_file():
                problemi.append(f"{f} non esiste")
            elif leggi_env(f).get(d["chiave"]) != valore:
                uscita.setdefault(d["file"], {})[d["chiave"]] = scritto
    if problemi:
        raise Errore("non applico niente: " + "; ".join(dict.fromkeys(problemi)))
    return uscita


def riavvia(nome: str) -> None:
    cmd = [str(DOJO / "scripts/dojo.sh"), "up"] if nome == "dojo" else [str(RADICE / "infra.sh"), "up", nome]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise Errore(f"{nome} non è ripartito: {(r.stderr or r.stdout).strip().splitlines()[-1:]}")


def applica(prova: bool) -> None:
    # Chi va ancora riavviato si scrive prima di toccare i .env: se qualcosa si
    # interrompe, il giro dopo riprende da lì.
    sospesi = VAULT / ".da-riavviare"
    da_riavviare = set(sospesi.read_text().split()) if sospesi.is_file() else set()
    nuovi = cambi(json.loads(cli("leggi")), mappa())
    for f, chiavi in nuovi.items():
        print(f"{'cambierebbe' if prova else 'cambia'} {f}: {', '.join(chiavi)}")
    if prova:
        return
    da_riavviare |= {s for f in nuovi if (s := servizio(f))}
    if not da_riavviare and not nuovi:
        return
    sospesi.write_text("\n".join(sorted(da_riavviare)))
    for f, chiavi in nuovi.items():
        scrivi_env(f, chiavi)
    errori = []
    for s in sorted(da_riavviare):
        try:
            riavvia(s)
            da_riavviare.discard(s)
            print(f"riavviato {s}")
        except (Errore, subprocess.TimeoutExpired) as e:
            errori.append(str(e))
        sospesi.write_text("\n".join(sorted(da_riavviare)))
    if errori:
        raise Errore("; ".join(errori) + " (riprovo al prossimo giro)")
    sospesi.unlink(missing_ok=True)


def scheda(v: dict) -> dict:
    return {k: v[k] for k in ("id", "categoria", "nome", "note", "uri") if k in v}


def importa() -> None:
    """Crea quello che manca e mette in ordine nomi, note e categorie. I valori
    già nel vault non cambiano."""
    if not leggi_env(VAULT / ".env").get("VAULT_SERVER_PASSWORD"):
        scrivi_env("infra/vault/.env", {"VAULT_SERVER_PASSWORD": secrets.token_urlsafe(36)})
    voci = []
    for v in mappa():
        voce = scheda(v)
        for d in v["destinazioni"]:
            campo, f = d.get("campo", "valore"), percorso(d["file"])
            valore = leggi_env(f).get(d["chiave"], "") if f.is_file() else ""
            if voce.setdefault(campo, valore) != valore:
                raise Errore(f"{v['nome']}: valori diversi nei .env, decidi prima quale vale")
        voci.append(voce)
    print(cli("prepara", dentro=json.dumps(voci)).strip())


def metti(ident: str, nome: str, categoria: str, note: str, utente: str) -> None:
    """Un valore nel vault, da tastiera o da stdin: mai dalla riga di comando,
    che si legge in `ps` e resta nella cronologia della shell."""
    valore = getpass.getpass("Valore: ") if sys.stdin.isatty() else sys.stdin.read()
    valore = valore.strip("\r\n")
    if not valore:
        raise Errore("valore vuoto")
    v = next((scheda(x) for x in mappa() if x["id"] == ident), None)
    if v is None:
        if not nome or not categoria:
            raise Errore(f"{ident} non è nella mappa: servono --nome e --categoria")
        v = {"id": ident, "nome": nome, "categoria": categoria, "note": note}
    print(cli("prepara", dentro=json.dumps([v | {"valore": valore, "utente": utente, "forza": True}])).strip())


def backup() -> None:
    cartella = Path.home() / "vault-backup"
    cartella.mkdir(mode=0o700, exist_ok=True)
    # Il comando di Vaultwarden fa una copia coerente del database acceso.
    compose("exec", "-T", "vaultwarden", "sh", "-c", "rm -f /data/db_*.sqlite3 && /vaultwarden backup")
    f = cartella / f"vault-{datetime.date.today()}.tar.gz"
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as h:
        subprocess.run(
            ["docker", "compose", "--project-directory", str(VAULT), "-f", str(VAULT / "compose.yaml"), "exec", "-T",
             "vaultwarden", "tar", "-C", "/data", "--exclude=./db.sqlite3*", "--exclude=./icon_cache", "-czf", "-", "."],
            stdout=h, check=True, timeout=300)
    for vecchia in sorted(cartella.glob("vault-*.tar.gz"))[:-COPIE]:
        vecchia.unlink()
    print(f"copia in {f}")


def main() -> int:
    p = argparse.ArgumentParser(description="Credenziali dal vault ai servizi")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--prova", action="store_true")
    g.add_argument("--importa", action="store_true")
    g.add_argument("--backup", action="store_true")
    g.add_argument("--invita", metavar="EMAIL")
    g.add_argument("--metti", metavar="ID")
    p.add_argument("--nome", default="", help="per una voce che non è nella mappa")
    p.add_argument("--categoria", default="")
    p.add_argument("--note", default="")
    p.add_argument("--utente", default="")
    a = p.parse_args()
    with open(VAULT / ".vault-sync.lock", "w") as blocco:
        try:
            fcntl.flock(blocco, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        try:
            for r in cassaforte.apri():
                print(f"{time.strftime('%F %T')} {r}")
            if a.importa:
                importa()
            elif a.backup:
                backup()
            elif a.metti:
                metti(a.metti, a.nome, a.categoria, a.note, a.utente)
                applica(False)
            elif a.invita:
                print(cli("invita", a.invita).strip())
            else:
                applica(a.prova)
        except (Errore, subprocess.SubprocessError, OSError, ValueError) as e:
            print(f"{time.strftime('%F %T')} vault-sync: {e}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
