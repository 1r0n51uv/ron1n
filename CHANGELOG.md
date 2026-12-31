# Changelog

Cosa cambia nel hub ron1n (documentazione, `infra/`, script del server), il
giorno più recente in alto. Ogni PR aggiunge la sua riga in cima, sotto il
giorno del merge ([flusso](docs/flusso-sviluppo.md#changelog)).

## 2026-12-31

- Il PC si spegne dal pannello, con un pulsante che c0n50le legge da Home Assistant, e
  "Accendi" premuto subito dopo aspetta che la presa si stacchi (INFRA-023)
  ([#111](https://github.com/1r0n51uv/ron1n/pull/111))
- Il play dal pannello a TV spenta: `accendi_tv` ripete il segnale di accensione
  finché la TV risponde, e `tv_riproduci` la aspetta di più (INFRA-019)
  ([#110](https://github.com/1r0n51uv/ron1n/pull/110))
- Il PC si accende dal pannello con la sua presa smart, non più con Wake-on-LAN,
  e la presa si spegne da sola dopo il PC
  (INFRA-023) ([#109](https://github.com/1r0n51uv/ron1n/pull/109))

## 2026-12-30

- Dal pannello di casa si accendono il PC, con Wake-on-LAN, e la PS5 dal riposo
  (INFRA-023) ([#108](https://github.com/1r0n51uv/ron1n/pull/108))
- Pasti di oggi da ron1nOS e calendario dei rifiuti in Home Assistant, per le
  carte nuove del tablet; con i pasti arrivano anche calorie, download e server
  ([#107](https://github.com/1r0n51uv/ron1n/pull/107))

## 2026-12-29

- La copertina del gioco in corso sulla PS5 arriva a Home Assistant, per il pannello di casa (INFRA-020) ([#106](https://github.com/1r0n51uv/ron1n/pull/106))
- README di `mqtt`: l'icona da copiare sulla PS5, senza la quale il collegamento cade, e il firmware 14.42 (INFRA-020) ([#106](https://github.com/1r0n51uv/ron1n/pull/106))
- Nuovo stack `mqtt`: un broker con cui la PS5 parla a Home Assistant, aperto in casa solo a lei (INFRA-020) ([#105](https://github.com/1r0n51uv/ron1n/pull/105))
- Cosa va in onda sulla TV arriva a Home Assistant da ron1n tvOS, e il pannello di casa può far ripartire un titolo (INFRA-019) ([#104](https://github.com/1r0n51uv/ron1n/pull/104))
- Nuovo stack `metadata`: un addon per Nuvio che unisce i cataloghi degli altri, su `metadata.ron1n.space` (INFRA-018) ([#103](https://github.com/1r0n51uv/ron1n/pull/103))

## 2026-12-28

- I giochi del PC e le ore giocate arrivano a Home Assistant da c0n50le, per il pannello di casa (INFRA-017) ([#100](https://github.com/1r0n51uv/ron1n/pull/100))
- Il vault porta a ron1nOS il token di Home Assistant, di un utente non amministratore, per la casa nell'app iOS (INFRA-007) ([#101](https://github.com/1r0n51uv/ron1n/pull/101))
- La pagina Scarica non salta più da sola all'ultimo pulsante toccato durante gli aggiornamenti ([#99](https://github.com/1r0n51uv/ron1n/pull/99))
- La pagina Scarica elimina i file dal server, con conferma (INFRA-016) ([#98](https://github.com/1r0n51uv/ron1n/pull/98))

## 2026-12-27

- La pagina Scarica manda i file scaricati o estratti a un server FTP, salvato o nuovo, con la percentuale. Tolto `openlist` (INFRA-015) ([#97](https://github.com/1r0n51uv/ron1n/pull/97))
- La pagina Scarica estrae gli archivi in una cartella con lo stesso nome, con la percentuale (INFRA-014) ([#96](https://github.com/1r0n51uv/ron1n/pull/96))
- `scarica.ron1n.space`: dal telefono incolli un link e il server lo scarica, con avanzamento ed errori. Nuovo stack `pyload` al posto di `jdownloader` (INFRA-013) ([#95](https://github.com/1r0n51uv/ron1n/pull/95))
- Nuovo stack `openlist`: client web per server FTP e SFTP su `ftp.ron1n.space`, collegato alla cartella dei download (INFRA-012) ([#94](https://github.com/1r0n51uv/ron1n/pull/94))
- Nuovo stack `jdownloader`: JDownloader 2 su `jdownloader.ron1n.space`, scarica nella cartella di qBittorrent (INFRA-011) ([#93](https://github.com/1r0n51uv/ron1n/pull/93))

## 2026-12-23

- Server Matter accanto a Home Assistant, per le luci che non hanno un controllo locale proprio (INFRA-010) ([#91](https://github.com/1r0n51uv/ron1n/pull/91))
- Nuovo stack `homeassistant`: Home Assistant su `casa.ron1n.space`, e sulla rete di casa solo per il tablet all'ingresso (INFRA-010) ([#90](https://github.com/1r0n51uv/ron1n/pull/90))
- Caddy pubblica Voicebox su `voicebox.ron1n.space`, dietro Cloudflare Access
- Revisione dell'architettura del 10 novembre in `docs/revisione-architettura.md`
- Il token Cloudflare di Image Chef arriva anche a Chopper, per le foto dei piatti (INFRA-007)
- Il vault porta al dojo anche il token del bot Telegram di Concierge (INFRA-007)

## 2026-12-22

- README rifatto: badge, tutti i progetti di oggi (via 1r0-pkm), schema del server e screenshot della pagina dei container ([#85](https://github.com/1r0n51uv/ron1n/pull/85))
- Source iOS: il numero di build di Nuvio + IPTV sta anche dentro l'IPA, così lo store non propone più lo stesso aggiornamento (IOSB-008)
- Nuovo stack `containers`: una pagina su `containers.ron1n.space` per vedere, accendere, spegnere e riavviare i container (INFRA-009)
- `vault.ron1n.space` porta al vault su Tailscale
- Le credenziali sul disco sono cifrate (`scripts/cassaforte.py`) e in chiaro solo in RAM; il vault ha categorie e nomi coerenti, e `vault-sync.py --metti` aggiunge un valore dal server (INFRA-008)
- Caddy pubblica la WebUI del dojo su `dojo.ron1n.space`
- Source iOS: la versione di Nuvio + IPTV porta anche il numero di build, perché build diverse escono con lo stesso nome (IOSB-008)
- Una source sola per le app iOS, `ios.ron1n.space/store/source.json`, al posto di quella di SideStore: ron1nOS e Nuvio + IPTV, ricomposta ogni 30 minuti da `scripts/ios-store.py` (IOSB-008)
- Nuovo stack `vault`: Vaultwarden, raggiungibile solo da Tailscale, e `scripts/vault-sync.py`, che porta le credenziali dal vault ai `.env` e riavvia i servizi interessati (INFRA-006, INFRA-007)
- `infra.sh up` e `down` si fermano se uno stack gira da un'altra copia del repo, e dicono quale; `INFRA_FORZA=1` lo sposta (INFRA-005)
- Il builder iOS compila un'app che sta in una sottocartella del repo (`IOS_SOTTOCARTELLA`) e la ricompila solo quando cambia quella: l'app di ron1nOS passa da `ron1nos-ios` a `ron1nOS/ios` (IOSB-007)

## 2026-12-01

- Il builder iOS copia i file di `IOS_DIR/segreti/<bundle id>` sopra i sorgenti prima di compilare, per mettere nell'app un segreto senza metterlo nel repo pubblico (IOSB-006)

## 2026-11-12

- ron1nOS monta in sola lettura la cartella delle foto del dojo e riceve `HERMES_URL`, `HERMES_API_KEY` e `RECIPE_PHOTOS_DIR` per le foto delle ricette generate da image-chef (ROOM-016) ([#70](https://github.com/1r0n51uv/ron1n/pull/70))

## 2026-11-11

- L'icona dell'app nell'elenco di SideStore è il sigillo con la katana, al posto del cerchio rosso (IOSB-003) ([#69](https://github.com/1r0n51uv/ron1n/pull/69))

## 2026-11-05

- `hermes.ron1n.space`: la dashboard di Hermes del dojo, da Caddy verso `dojo-dashboard:9119` sulla rete `proxy`, dietro Cloudflare Access (SETUP-008) ([#68](https://github.com/1r0n51uv/ron1n/pull/68))

## 2026-10-28

- Novità di ogni versione nelle note di SideStore e CHANGELOG nei repo (IOSB-005) ([#67](https://github.com/1r0n51uv/ron1n/pull/67))
- Flusso: revisione del design con la skill apple-design ([#65](https://github.com/1r0n51uv/ron1n/pull/65))

## 2026-10-27

- SETUP-013: bootstrap a scelta ([#63](https://github.com/1r0n51uv/ron1n/pull/63))

## 2026-10-24

- SETUP-012: repo e stack senza sudo ([#61](https://github.com/1r0n51uv/ron1n/pull/61))
- IOSB-003: icona dell'app nella source di SideStore ([#59](https://github.com/1r0n51uv/ron1n/pull/59))
- Source di SideStore e build automatica dell'app iOS (IOSB-003, IOSB-004, SETUP-011) ([#57](https://github.com/1r0n51uv/ron1n/pull/57))

## 2026-10-23

- Cloudflare da script: tunnel, DNS e Access (SETUP-010) ([#53](https://github.com/1r0n51uv/ron1n/pull/53))
- Tailscale solo per l'SSH: via lo stack dns (SETUP-009) ([#52](https://github.com/1r0n51uv/ron1n/pull/52))
- README: l'app iOS nella tabella dei progetti ([#51](https://github.com/1r0n51uv/ron1n/pull/51))
- Tunnel in HTTP/2 invece di QUIC (SETUP-008) ([#50](https://github.com/1r0n51uv/ron1n/pull/50))
- SETUP-008: siti su \*.ron1n.space con Cloudflare Tunnel e Access ([#49](https://github.com/1r0n51uv/ron1n/pull/49))
- Spec SETUP-008/009: Cloudflare Tunnel e Access al posto di Tailscale ([#47](https://github.com/1r0n51uv/ron1n/pull/47))
- Spec SETUP-008: certificati Let's Encrypt per \*.home.ron1n.space ([#44](https://github.com/1r0n51uv/ron1n/pull/44))
- ios-builder: home di passwd in /work/home, così l'SDK resta sull'host ([#43](https://github.com/1r0n51uv/ron1n/pull/43))
- server-setup: spostamento di Docker su /srv senza rsync ([#42](https://github.com/1r0n51uv/ron1n/pull/42))
- Bootstrap: dati di Docker e containerd su /srv (SETUP-007) ([#41](https://github.com/1r0n51uv/ron1n/pull/41))
- Spec SETUP-007: dati di Docker su /srv ([#39](https://github.com/1r0n51uv/ron1n/pull/39))
- Builder iOS con xtool e pagina ios.ron1n.home (IOSB-001, IOSB-002) ([#38](https://github.com/1r0n51uv/ron1n/pull/38))
- Spec Build iOS: builder xtool e pagina di download (IOSB-001, IOSB-002) ([#35](https://github.com/1r0n51uv/ron1n/pull/35))
- infra: tolto lo stack webtop ([#34](https://github.com/1r0n51uv/ron1n/pull/34))
- ca.ron1n.home anche in HTTPS per Safari (SETUP-006) ([#32](https://github.com/1r0n51uv/ron1n/pull/32))
- DNS interno e certificato di Caddy per i client (SETUP-005, SETUP-006) ([#30](https://github.com/1r0n51uv/ron1n/pull/30))
- Bootstrap chiede i .env, cleanup senza Docker (SETUP-003, SETUP-004) ([#27](https://github.com/1r0n51uv/ron1n/pull/27))
- ron1nos: volume per il catalogo delle immagini degli esercizi ([#26](https://github.com/1r0n51uv/ron1n/pull/26))
- ron1nos: variabili per login e modulo Documenti ([#25](https://github.com/1r0n51uv/ron1n/pull/25))
- Bootstrap e cleanup del server (SETUP-001, SETUP-002) ([#24](https://github.com/1r0n51uv/ron1n/pull/24))

## 2026-10-22

- infra.sh: un solo script per avviare e spegnere tutti gli stack ([#21](https://github.com/1r0n51uv/ron1n/pull/21))
- Specifica INFRA: un solo script per accendere e spegnere l'infra ([#16](https://github.com/1r0n51uv/ron1n/pull/16))
- Pulizia: tolti backup, migrazione da EC2 e stati vecchi dalla documentazione ([#15](https://github.com/1r0n51uv/ron1n/pull/15))
- infra: variabili YAZIO nel .env.example di ron1nos ([#13](https://github.com/1r0n51uv/ron1n/pull/13))
- infra: tolti i dump notturni di Postgres ([#12](https://github.com/1r0n51uv/ron1n/pull/12))
- infra: stack postgres condiviso dalle app, database ron1nos ([#11](https://github.com/1r0n51uv/ron1n/pull/11))

## 2026-10-21

- Stack infra/ron1nos per la dashboard sul server ([#10](https://github.com/1r0n51uv/ron1n/pull/10))
- infra: stack webtop, desktop Linux nel browser ([#9](https://github.com/1r0n51uv/ron1n/pull/9))
- Regole di qualità, CI del hub e template app con lint, Prettier e test ([#7](https://github.com/1r0n51uv/ron1n/pull/7))
- infra/torrent: credenziali della Web UI da .env (admin/admin) ([#5](https://github.com/1r0n51uv/ron1n/pull/5))
- infra: stack glances per le risorse del server ([#3](https://github.com/1r0n51uv/ron1n/pull/3))
- infra: stack torrent con qBittorrent ([#2](https://github.com/1r0n51uv/ron1n/pull/2))
- Flusso di sviluppo: specifiche, issue, PR con CI, deploy su GHCR ([#1](https://github.com/1r0n51uv/ron1n/pull/1))

## 2026-10-20

- README: collega il repo ron1nOS
- Scheletro hub ron1n: README progetti, CLAUDE.md, infra home server
