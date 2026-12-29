<div align="center">

<img src="infra/ios/builder/icon.png" width="112" alt="Sigillo di ron1n">

# ron1n

**I progetti, l’identità e il server di casa di ron1n, in un solo posto.**

[![CI](https://img.shields.io/github/actions/workflow/status/1r0n51uv/ron1n/ci.yml?branch=main&label=CI&style=for-the-badge)](https://github.com/1r0n51uv/ron1n/actions/workflows/ci.yml)

[![Ultimo commit](https://img.shields.io/github/last-commit/1r0n51uv/ron1n?label=ultimo%20commit&style=flat-square)](https://github.com/1r0n51uv/ron1n/commits/main)
[![Commit al mese](https://img.shields.io/github/commit-activity/m/1r0n51uv/ron1n?label=commit%20al%20mese&style=flat-square)](https://github.com/1r0n51uv/ron1n/commits/main)
[![Debian](https://img.shields.io/badge/Debian-13-A81D33?style=flat-square&logo=debian&logoColor=white)](docs/server-setup.md)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)](infra/README.md)
[![Caddy](https://img.shields.io/badge/Caddy-2-1F88C0?style=flat-square&logo=caddy&logoColor=white)](infra/proxy/README.md)
[![Cloudflare](https://img.shields.io/badge/Cloudflare-Tunnel%20%C2%B7%20Access-F38020?style=flat-square&logo=cloudflare&logoColor=white)](infra/tunnel/README.md)
[![Tailscale](https://img.shields.io/badge/Tailscale-SSH-242424?style=flat-square&logo=tailscale&logoColor=white)](docs/server-setup.md)

[Progetti](#-progetti) · [Home server](#-home-server) · [Installazione](#installazione) · [Novità](CHANGELOG.md)

</div>

---

ron1n è un brand personale di sviluppo software. Questo repo è l'hub: raccoglie i progetti, l'identità visiva e la configurazione dell'home server su cui girano. Ogni app vive nel suo repo.

## 🧩 Progetti

| Progetto                                                         | Cosa è                                                                   | Stato                                                                                                                         |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------- |
| [ron1nOS](https://github.com/1r0n51uv/ron1nOS)                   | Dashboard dell'homelab: pasti, allenamento, documenti, server e download | attivo                                                                                                                        |
| [ron1nOS iOS](https://github.com/1r0n51uv/ron1nOS/tree/main/ios) | L'app per iPhone della dashboard, in `ios/`                              | in pausa dal 2026-12-22                                                                                                       |
| [ron1n-dojo](https://github.com/1r0n51uv/ron1n-dojo)             | Gli agenti di casa: tuttofare, benessere e foto delle ricette            | attivo                                                                                                                        |
| [ron1n-metadata](https://github.com/1r0n51uv/ron1n-metadata)     | Addon per Nuvio che unisce i cataloghi degli altri                       | attivo                                                                                                                        |
| [ron1n tvOS](https://github.com/1r0n51uv/ron1n-tvOS)             | Home e centro dei contenuti per Fire TV e Android TV                     | attivo, ![release](https://img.shields.io/github/v/release/1r0n51uv/ron1n-tvOS?label=&style=flat-square&color=FF2A2A)         |
| [ron1n tv](https://github.com/1r0n51uv/ron1n-tv)                 | Fork italiano di Nuvio + IPTV                                            | segue l'upstream, ![release](https://img.shields.io/github/v/release/1r0n51uv/ron1n-tv?label=&style=flat-square&color=FF2A2A) |
| [c0n50le](https://github.com/1r0n51uv/ron1n-c0n50le)             | Home a schermo intero per i giochi del PC, con il controller             | attivo, ![release](https://img.shields.io/github/v/release/1r0n51uv/ron1n-c0n50le?label=&style=flat-square&color=FF2A2A)      |

## 🎨 Identità

Liquid glass su nero, un solo accento rosso `#FF2A2A`. Font: Chakra Petch,
IBM Plex Sans, JetBrains Mono, Shippori Mincho. Logo: sigillo Hanko · Fasce.
Il design system ron1nOS (namespace `Ron1n`, 17 componenti React, token) è
la fonte di verità per tutte le interfacce.

## 🏠 Home server

Mini PC Ryzen 5 5300U, 16 GB di RAM, Debian e Docker Compose. I siti passano solo da Cloudflare Tunnel e Access; Tailscale serve per l'SSH e per il vault.

```mermaid
flowchart LR
  web([Internet]) --> access[Cloudflare Access] --> tunnel[tunnel] --> caddy[Caddy]
  caddy --> os[ron1nOS]
  caddy --> dojo[dojo]
  caddy --> ios[app iOS]
  caddy --> cont[containers]
  caddy --> ha[Home Assistant]
  caddy --> pyl[Scarica e pyLoad]
  tablet([Tablet]) -- rete di casa --> ha
  os --> pg[(Postgres)]
  os --> qbt[qBittorrent]
  os --> glances[Glances]
  ghcr[(GHCR)] -. Watchtower .-> os
  ghcr -. Watchtower .-> dojo
  ts([Tailscale]) --> vault[Vaultwarden]
```

Uno stack per cartella in [`infra/`](infra/README.md), tutti gestiti da [`infra.sh`](infra.sh):

```sh
./infra.sh up        # avvia tutto, anche la prima volta
./infra.sh status    # container di ogni stack
./infra.sh down      # spegne tutto, i dati restano
```

La pagina [`containers`](infra/containers/README.md) li accende, li spegne e li riavvia dal browser (nell'immagine, dati di esempio):

<p align="center"><img src="docs/screenshots/containers.jpg" width="640" alt="La pagina dei container"></p>

## Installazione

Setup completo su Debian 13 appena installato: da root (`su -`) scarica ed
esegue [`scripts/bootstrap.sh`](scripts/bootstrap.sh), che chiede i valori
dei `.env` e alla fine stampa indirizzi e posizione dei `.env`.

```sh
curl -fsSL https://raw.githubusercontent.com/1r0n51uv/ron1n/main/scripts/bootstrap.sh | sh
```

Per tornare indietro: `sudo /opt/ron1n/scripts/cleanup.sh`.

## 🔁 Come si sviluppa

Ogni app segue lo stesso flusso: specifica, issue con label, PR con CI, immagine su GHCR, aggiornamento automatico sul server.

## 📚 Documenti

| Documento                                     | Cosa contiene                                       |
| --------------------------------------------- | --------------------------------------------------- |
| [Flusso di sviluppo](docs/flusso-sviluppo.md) | Dalla specifica al server, con le regole di qualità |
| [Setup del server](docs/server-setup.md)      | Dal disco vuoto agli stack accesi                   |
| [Stack](infra/README.md)                      | Cosa gira sul server e come si aggiunge un servizio |
| [Specifiche](docs/specs/README.md)            | I requisiti di infra, setup e build iOS             |
| [Template](templates/app/)                    | Il punto di partenza per il repo di una nuova app   |
| [Novità](CHANGELOG.md)                        | Cosa è cambiato, giorno per giorno                  |
