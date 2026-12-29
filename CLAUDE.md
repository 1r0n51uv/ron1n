# CLAUDE.md

Contesto per le sessioni di Claude che lavorano su questo repo.

- ron1n è un hub: qui stanno README, documentazione e `infra/` dell'home
  server. Il codice delle app va nei loro repo (vedi la tabella nel README).
- Documentazione e commenti in italiano.
- Ogni servizio del server è uno stack in `infra/<nome>/compose.yaml`.
  Gli stack esposti via web si collegano alla rete Docker esterna `proxy`
  e vengono pubblicati da Caddy (`infra/proxy/Caddyfile`), mai con `ports:`
  propri sulla 80/443.
- Tutti gli stack si avviano e spengono con `./infra.sh up|down|status`
  (spec `docs/specs/infra.md`): uno stack nuovo con dipendenze va in `ORDER`,
  le sue password generate in `make_envs`.
- Primo setup del server: `scripts/bootstrap.sh`; il suo opposto è
  `scripts/cleanup.sh` (spec `docs/specs/server-setup.md`). Se il bootstrap
  installa qualcosa di nuovo, il cleanup deve saperlo togliere; Docker
  Engine fa eccezione e resta. Una variabile nuova in un `.env.example` la
  chiede il bootstrap: se va derivata da un altro stack o è commentata,
  aggiorna `ask_stack_env` o `ask_ron1nos`.
- Segreti solo in file `.env` non versionati; versiona un `.env.example`.
- Immagini sempre con tag esplicito; niente `latest` per i servizi con dati.
- Siti e API solo via Cloudflare Tunnel, dietro Cloudflare Access; Tailscale
  resta solo per l'SSH. Uniche eccezioni: il tablet all'ingresso, il PC dei
  giochi e la TV vanno diretti a Home Assistant sulla rete di casa (INFRA-010,
  INFRA-017, INFRA-019), e la PS5 al suo broker MQTT (INFRA-020).
- Flusso di sviluppo delle app (specifica → issue con label → PR con CI →
  immagine GHCR → Watchtower): `docs/flusso-sviluppo.md`. Il template per un
  nuovo repo app è in `templates/app/`.
- Ogni PR aggiunge in cima a `CHANGELOG.md` una riga su cosa cambia, con il
  link alla PR, sotto la sezione del giorno (`## AAAA-MM-GG`). Regole in
  `docs/flusso-sviluppo.md` › CHANGELOG.
- Prima di consegnare: `npm run check` pulito (Prettier, markdownlint,
  shellcheck e test di `infra.sh`, validazione di `infra/`). La CI fa anche `caddy validate` e actionlint.
- Le regole di lint, formato e test delle app sono in
  `docs/flusso-sviluppo.md` e la configurazione in `templates/app/`:
  se cambiano, aggiorna entrambi.
