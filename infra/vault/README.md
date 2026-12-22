# vault

Le credenziali del server in un posto solo: [Vaultwarden](https://github.com/dani-garcia/vaultwarden),
compatibile con le app Bitwarden per telefono e browser. Specifica:
[`docs/specs/infra.md`](../../docs/specs/infra.md), INFRA-006 e INFRA-007.

Ascolta su `127.0.0.1:8222`; `tailscale serve` lo porta in HTTPS ai tuoi
dispositivi. Da Internet non si raggiunge.

## Come sono ordinate

Le voci stanno nell'organizzazione **ron1n**, una raccolta per categoria, e si
chiamano tutte `Dove · Cosa`:

| Categoria        | Cosa contiene                                                               |
| ---------------- | --------------------------------------------------------------------------- |
| `Dojo`           | agenti: bot, token, accessi a WebUI e dashboard                             |
| `ron1nOS`        | YAZIO, link di download, app iOS                                            |
| `Server`         | Cloudflare, GitHub, qBittorrent                                             |
| `Casa`           | quello che non è di un servizio, come il Wi-Fi                              |
| `Non modificare` | password di database e chiavi di cifratura: copie, il server non le applica |

Nomi, note e categorie delle voci dei servizi le decide
[`mappa.json`](mappa.json): `scripts/vault-sync.py --importa` le rimette in
ordine senza toccare i valori.

## Cambiare una credenziale

1. Se serve, rigenerala dove è nata (le note della voce dicono dove).
2. Nel vault apri la voce, incolla il valore nuovo nella password, salva.
3. Entro 5 minuti `scripts/vault-sync.py` la porta ai servizi giusti e riavvia
   solo quelli. Il log è in `~/vault-sync.log`.

Dal server, senza aprire il vault: `scripts/vault-sync.py --metti ID` chiede il
valore, lo mette nel vault e lo applica subito. Per una voce che non è nella
mappa servono anche `--nome "Casa · Wi-Fi"` e `--categoria Casa`.

Non togliere il campo `id` di una voce: è quello che la collega ai servizi. Se
una voce manca o è vuota non viene applicato niente.

Le tue password personali stanno nel tuo vault, fuori dall'organizzazione: il
server ha un account suo, `server@vault.local`, e non le vede.

## Cosa c'è sul disco

I `.env` con le credenziali sono cifrati (`cifrati/`, con `systemd-creds
--user`: si aprono solo su questa macchina e dal suo utente). In chiaro stanno
solo in RAM, in `/dev/shm`; al posto del file c'è un collegamento. Dopo un
riavvio li riapre cron, o `infra.sh` da solo. `scripts/cassaforte.py stato`
dice come sta ogni file.

Quello che non copre: Docker tiene le variabili dei container in
`/var/lib/docker`, leggibile solo da root, e chi entra come il tuo utente può
aprire tutto. Contro il furto del disco serve la cifratura del disco intero.

## Primo avvio

```sh
cd /opt/ron1n
cp infra/vault/.env.example infra/vault/.env && chmod 600 infra/vault/.env
# in .env: VAULT_DOMAIN con l'indirizzo Tailscale, VAULT_ISCRIZIONI=true
./infra.sh up vault
tailscale serve --bg 8222           # HTTPS acceso nella console di Tailscale
scripts/vault-sync.py --importa     # account server e valori dai .env
```

Crea il tuo account dalla pagina, poi `scripts/vault-sync.py --invita EMAIL`,
`VAULT_ISCRIZIONI=false` e di nuovo `./infra.sh up vault`. Infine `crontab -e`:

```cron
@reboot /opt/ron1n/scripts/cassaforte.py apri >>$HOME/vault-sync.log 2>&1
*/5 * * * * /opt/ron1n/scripts/vault-sync.py >>$HOME/vault-sync.log 2>&1
40 4 * * * /opt/ron1n/scripts/vault-sync.py --backup >>$HOME/vault-sync.log 2>&1
```

## Copie e ripristino

Ogni notte una copia va in `~/vault-backup` (ne restano 14). Il contenuto
delle voci è cifrato: si apre solo con la tua password principale, che nessuno
può recuperare. **Porta una copia fuori dal server.**

Per ripristinare: spegni lo stack, estrai l'archivio nel volume `vault_data`,
rinomina `db_<data>.sqlite3` in `db.sqlite3` e riaccendi.
