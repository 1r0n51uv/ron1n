# homeassistant

[Home Assistant](https://www.home-assistant.io/) comanda i dispositivi di
casa e tiene scene e automazioni. Lo usa il pannello sul tablet all'ingresso,
nel repo [`ron1n-home`](https://github.com/1r0n51uv/ron1n-home). Specifica:
INFRA-010 in [`docs/specs/infra.md`](../../docs/specs/infra.md).

## Primo avvio

1. `./infra.sh up homeassistant`, poi ricarica Caddy (vedi
   [`infra/README.md`](../README.md)).
2. Apri `https://casa.ron1n.space`, dietro Cloudflare Access, e crea subito
   l'utente amministratore: finché non c'è, lo crea chi arriva per primo.
3. In Impostazioni › Persone crea un utente per il tablet, senza diritti di
   amministratore.
4. Aggiungi i dispositivi in Impostazioni › Dispositivi e servizi. Le password
   dei loro account si scrivono solo lì.

## Matter

Il container `matter` tiene il collegamento con i dispositivi Matter, in casa e
senza account. In Home Assistant si aggiunge una volta l'integrazione
**Matter**, con indirizzo `ws://localhost:5580/ws`.

Un dispositivo va prima collegato al Wi-Fi con la sua app, che poi dà un codice
Matter per condividerlo. Fuori da Home Assistant OS questo server
[non ha supporto ufficiale](https://github.com/matter-js/matterjs-server/blob/main/docs/docker.md).

## Dati di ron1nOS

`ron1nos.yaml` legge calorie, download e stato del server dall'API di ron1nOS e
ne fa dei sensori, che il pannello mostra (INFRA-011). Il token resta sul
server: il tablet non lo vede.

1. In ron1nOS, Impostazioni › Token, creane uno di nome `casa` e scrivilo in
   `RON1NOS_TOKEN` del `.env`.
2. Una volta sola, in `/config/configuration.yaml` nel container:

   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```

3. `./infra.sh up ron1nos homeassistant`.

## Rete

- **Dal browser** si passa da Cloudflare Access e da Caddy, come gli altri siti.
- **Dal tablet** si va diretti a `http://<IP del server>:8123`: è l'eccezione a
  "solo via Cloudflare", così il pannello funziona anche senza internet. Il
  firewall apre la porta solo a `TABLET_IP`, che va fissato sul router.
- **Dai dispositivi** entrano solo le porte UDP con cui rispondono e si
  annunciano: 4002 (Govee), 6666, 6667 e 7000 (Tuya), 58866 (Roborock).
- Caddy toglie gli header `X-Forwarded-*`: senza configurazione, Home Assistant
  rifiuta le richieste che li hanno, e dal 2027.2 non si potrà più scriverla nel
  suo YAML. In cambio nei suoi log ogni accesso dal browser ha l'indirizzo di
  Caddy, e l'opzione "solo rete locale" degli utenti non vale: a quello pensa
  Access.

Dopo aver cambiato `TABLET_IP` in `.env`, si riapplicano le regole:

```sh
sudo scripts/bootstrap.sh --only firewall
```

## Dati e aggiornamenti

Configurazione, utenti e storico stanno nel volume `homeassistant_config`, le
chiavi della rete Matter in `homeassistant_matter`.
Tag fisso, Watchtower non lo tocca: per aggiornare si cambia il tag in
`compose.yaml` in una PR, dopo aver letto le note di rilascio.
