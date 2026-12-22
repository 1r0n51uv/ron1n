#!/usr/bin/env python3
"""Compone la source delle app iOS di casa (IOSB-008).

    scripts/ios-store.py      riscrive store/source.json, se è cambiata

Mette insieme le app elencate in infra/ios/store.json:

- `nostra`: compilata qui; il builder ne lascia la scheda in store/<file>;
- `source`: di altri, dalla loro source. L'IPA si scarica da dove la
  pubblicano loro (le release di GitHub), non passa da questo server.

Se una fonte non risponde o manda qualcosa di inatteso, l'app resta com'era
nell'ultima source buona. Formato AltStore, letto anche da SideStore, Feather
e simili. Solo libreria standard; gira da cron.
"""

import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
VERSIONI = 5
MASSIMO = 5 * 1024 * 1024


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
    if regola.get("conBuild"):
        # Build diverse con lo stesso nome: senza il numero lo store non vede
        # l'aggiornamento. L'IPA dentro dichiara ancora la versione senza.
        versioni = [v | {"version": f"{v['version']}.{v['buildVersion']}"} for v in versioni]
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
        return controlla(trovate[0], regola, regola["scaricaDa"])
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
        except (Errore, OSError, ValueError, KeyError, TypeError) as e:
            avvisi.append(f"{regola['bundle']}: {e}" + (", resta com'era" if regola["bundle"] in vecchie else ", esclusa"))
            if regola["bundle"] in vecchie:
                app.append(vecchie[regola["bundle"]])
    testa = {k: v for k, v in conf.items() if k != "apps"}
    return testa | {"sourceURL": f"{base}/source.json", "iconURL": f"{base}/icon.png", "apps": app, "news": []}, avvisi


def main() -> int:
    store = Path(env("IOS_DIR", "/srv/ron1n-ios")) / "builds/store"
    base = env("IOS_URL", "https://ios.ron1n.space").rstrip("/") + "/store"
    store.mkdir(parents=True, exist_ok=True)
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
