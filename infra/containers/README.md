# containers

Una pagina, `https://containers.ron1n.space`, con tutti i container del
server: quali sono accesi e tre pulsanti, **Accendi**, **Spegni** e
**Riavvia**. Specifica: INFRA-009 in
[`docs/specs/infra.md`](../../docs/specs/infra.md).

È uno script Python senza dipendenze ([`app/server.py`](app/server.py)) con
la sua pagina ([`app/index.html`](app/index.html)), senza database né
configurazione.

## Avvio

```sh
./infra.sh up containers
```

Il codice è montato dal repo: dopo una modifica
`docker compose -f infra/containers/compose.yaml restart`.

## Come si comporta

- Un container spento da qui resta spento anche dopo un riavvio del server,
  finché non lo riaccendi (o non rilanci `./infra.sh up`).
- Caddy, il tunnel e la pagina stessa si possono solo riavviare: spenti,
  la pagina non si raggiungerebbe più. Si spengono con `./infra.sh down`.
- Ogni azione resta nei log: `docker logs containers-containers-1`.

## Sicurezza

- La pagina non ha login: chi la apre comanda i container. Da Internet la
  protegge Cloudflare Access; i container sulla rete `proxy` invece la
  raggiungono, quindi su quella rete vanno solo servizi fidati.
- Il socket Docker dà pieno controllo di Docker. Lo script usa solo
  l'elenco e le tre azioni, su container presi dall'elenco; gira senza
  capability e con il filesystem in sola lettura.
- Le azioni vogliono un'intestazione che un altro sito non può aggiungere,
  così una pagina qualsiasi non può spegnere niente dal tuo browser.
