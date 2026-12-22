#!/usr/bin/env python3
"""Compone la source delle app iOS di casa (IOSB-008).

    scripts/ios-store.py      riscrive store/source.json, se è cambiata

Mette insieme le app elencate in infra/ios/store.json:

- `nostra`: compilata qui; il builder ne lascia la scheda in store/<file>;
- `source`: di altri, dalla loro source. L'IPA si scarica da dove la
  pubblicano loro (le release di GitHub), non passa da questo server. Fa
  eccezione `conBuild`: per build diverse con lo stesso nome il numero di build
  entra nella versione, anche dentro l'IPA, che quindi si ripubblica da qui.
  Se i due numeri non coincidono lo store propone l'aggiornamento all'infinito.

Se una fonte non risponde o manda qualcosa di inatteso, l'app resta com'era
nell'ultima source buona. Formato AltStore, letto anche da SideStore, Feather
e simili. Solo libreria standard; gira da cron.
"""

import fcntl
import json
import os
import plistlib
import re
import shutil
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
VERSIONI = 5
MASSIMO = 5 * 1024 * 1024
# Le IPA ripubblicate da qui pesano: se ne tengono poche.
RIPUBBLICATE = 2
MASSIMO_IPA = 500 * 1024 * 1024
INFO = re.compile(r"Payload/[^/]+\.app/(?:PlugIns/[^/]+\.appex/|Extensions/[^/]+\.appex/)?Info\.plist")


class Errore(Exception):
    pass


def env(chiave: str, altrimenti: str) -> str:
    if chiave in os.environ:
        return os.environ[chiave]
    f = RADICE / "infra/ios/.env"
    righe = f.read_text().splitlines() if f.is_file() else []
    return next((r.split("=", 1)[1].strip() for r in righe if r.startswith(chiave + "=")), "") or altrimenti


def scarica(url: str) -> dict:
    r = urllib.request.Request(url, headers={"User-Agent": "ios-store"})
    with urllib.request.urlopen(r, timeout=30) as h:
        dati = h.read(MASSIMO + 1)
    if len(dati) > MASSIMO:
        raise Errore("risposta troppo grande")
    return json.loads(dati)


def scarica_ipa(url: str, dimensione: int, dove: Path) -> None:
    if dimensione > MASSIMO_IPA:
        raise Errore("IPA troppo grande")
    r = urllib.request.Request(url, headers={"User-Agent": "ios-store"})
    with urllib.request.urlopen(r, timeout=60) as h, open(dove, "wb") as f:
        shutil.copyfileobj(h, f, 1 << 20)
    if dove.stat().st_size != dimensione:
        raise Errore(f"IPA incompleta: {dove.stat().st_size} byte invece di {dimensione}")


def riscrivi(da: Path, a: Path, bundle: str, versione: str) -> None:
    """Copia l'IPA con un'altra versione, nell'app e nelle sue estensioni. Il
    resto resta com'è; non è firmata, quindi non si rompe nessuna firma."""
    trovata = False
    with zipfile.ZipFile(da) as z, zipfile.ZipFile(a, "w", zipfile.ZIP_DEFLATED) as n:
        for voce in z.infolist():
            if INFO.fullmatch(voce.filename):
                dati = z.read(voce)
                p = plistlib.loads(dati)
                if voce.filename.count("/") == 2:
                    if p.get("CFBundleIdentifier") != bundle:
                        raise Errore("nell'IPA c'è un'altra app")
                    trovata = True
                p["CFBundleShortVersionString"] = versione
                formato = plistlib.FMT_BINARY if dati.startswith(b"bplist") else plistlib.FMT_XML
                n.writestr(voce, plistlib.dumps(p, fmt=formato))
                continue
            with z.open(voce) as i, n.open(voce, "w", force_zip64=True) as o:
                shutil.copyfileobj(i, o, 1 << 20)
    if not trovata:
        raise Errore("IPA senza Info.plist")


def ripubblica(app: dict, regola: dict, store: Path, base: str) -> dict:
    """L'app con il numero di build nella versione, servita da qui."""
    prefisso = regola["bundle"] + "-"
    uscita = []
    for v in app["versions"][:RIPUBBLICATE]:
        versione = f"{v['version']}.{v['buildVersion']}"
        if not re.fullmatch(r"[0-9A-Za-z.+-]{1,60}", versione):
            raise Errore("versione con caratteri inattesi")
        ipa = store / f"{prefisso}{versione}.ipa"
        if not ipa.is_file():
            with tempfile.TemporaryDirectory(dir=store.parent.parent) as t:
                originale, nuova = Path(t) / "originale.ipa", Path(t) / "nuova.ipa"
                scarica_ipa(v["downloadURL"], v["size"], originale)
                riscrivi(originale, nuova, regola["bundle"], versione)
                nuova.chmod(0o644)
                nuova.replace(ipa)
        uscita.append(v | {
            "version": versione, "downloadURL": f"{base}/{ipa.name}", "size": ipa.stat().st_size})
    tenute = {Path(v["downloadURL"]).name for v in uscita}
    for f in store.glob(prefisso + "*.ipa"):
        if f.name not in tenute:
            f.unlink()
    return app | {"versions": uscita} | {k: uscita[0][k] for k in ("version", "downloadURL", "size")}


def controlla(app: dict, regola: dict, scarica_da: str) -> dict:
    """L'app, solo se è quella attesa e si scarica da dove deve."""
    if app.get("bundleIdentifier") != regola["bundle"]:
        raise Errore("bundle id inatteso")
    versioni = app.get("versions") or []
    if not versioni:
        raise Errore("nessuna versione")
    for v in versioni[:VERSIONI]:
        if not str(v.get("downloadURL", "")).startswith(scarica_da):
            raise Errore(f"download da un indirizzo inatteso: {v.get('downloadURL')}")
        if not v.get("version") or not isinstance(v.get("size"), int) or v["size"] <= 0:
            raise Errore("versione incompleta")
    versioni = versioni[:VERSIONI]
    prima = versioni[0]
    # I campi in cima sono per i client vecchi: sempre quelli dell'ultima.
    return app | {
        "versions": versioni, "version": prima["version"], "versionDate": prima.get("date", ""),
        "downloadURL": prima["downloadURL"], "size": prima["size"]}


def leggi(regola: dict, store: Path, base: str) -> dict:
    if regola["tipo"] == "nostra":
        app = json.loads((store / regola["file"]).read_text())
        ipa = store / re.sub(r".*/", "", app["versions"][0]["downloadURL"])
        if not ipa.is_file():
            raise Errore(f"manca {ipa.name}")
        return controlla(app, regola, base + "/")
    if regola["tipo"] == "source":
        trovate = [a for a in scarica(regola["url"]).get("apps", []) if a.get("bundleIdentifier") == regola["bundle"]]
        if len(trovate) != 1:
            raise Errore("app non trovata nella source")
        app = controlla(trovate[0], regola, regola["scaricaDa"])
        if regola.get("nota"):
            app["localizedDescription"] = f"{app.get('localizedDescription', '')}\n\n{regola['nota']}".strip()
        return ripubblica(app, regola, store, base) if regola.get("conBuild") else app
    raise Errore(f"tipo sconosciuto: {regola['tipo']}")


def componi(conf: dict, store: Path, base: str) -> tuple[dict, list[str]]:
    f = store / "source.json"
    try:
        vecchie = {a["bundleIdentifier"]: a for a in json.loads(f.read_text())["apps"]}
    except (OSError, ValueError, KeyError):
        vecchie = {}
    app, avvisi = [], []
    for regola in conf["apps"]:
        try:
            app.append(leggi(regola, store, base))
        except (Errore, OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as e:
            avvisi.append(f"{regola['bundle']}: {e}" + (", resta com'era" if regola["bundle"] in vecchie else ", esclusa"))
            if regola["bundle"] in vecchie:
                app.append(vecchie[regola["bundle"]])
    testa = {k: v for k, v in conf.items() if k != "apps"}
    return testa | {"sourceURL": f"{base}/source.json", "iconURL": f"{base}/icon.png", "apps": app, "news": []}, avvisi


def main() -> int:
    store = Path(env("IOS_DIR", "/srv/ron1n-ios")) / "builds/store"
    base = env("IOS_URL", "https://ios.ron1n.space").rstrip("/") + "/store"
    store.mkdir(parents=True, exist_ok=True)
    # Un download lento può durare più dei 30 minuti fra un giro e l'altro.
    blocco = open(store.parent.parent / ".ios-store.lock", "w")
    try:
        fcntl.flock(blocco, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0
    source, avvisi = componi(json.loads((RADICE / "infra/ios/store.json").read_text()), store, base)
    adesso = time.strftime("%F %T")
    for a in avvisi:
        print(f"{adesso} ios-store: {a}", file=sys.stderr)
    f, testo = store / "source.json", json.dumps(source, ensure_ascii=False, indent=2) + "\n"
    if source["apps"] and (not f.is_file() or f.read_text() != testo):
        tmp = f.with_suffix(".tmp")
        tmp.write_text(testo)
        tmp.replace(f)
        print(f"{adesso} source aggiornata: " + ", ".join(f"{a['name']} {a['version']}" for a in source["apps"]))
    return 1 if avvisi else 0


if __name__ == "__main__":
    sys.exit(main())
