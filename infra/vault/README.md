# vault

Le credenziali del server in un posto solo: [Vaultwarden](https://github.com/dani-garcia/vaultwarden),
compatibile con le app Bitwarden per telefono e browser. Specifica:
[`docs/specs/infra.md`](../../docs/specs/infra.md), INFRA-006 e INFRA-007.

Ascolta su `127.0.0.1:8222`; `tailscale serve` lo porta in HTTPS ai tuoi
dispositivi. Da Internet non si raggiunge.

## Cambiare una credenziale

1. Se serve, rigenerala dove è nata (le note della voce dicono dove).
2. Nel vault, organizzazione **ron1n**, raccolta **Servizi**: apri la voce,
   incolla il valore nuovo nella password, salva.
3. Entro 5 minuti `scripts/vault-sync.py` la scrive nei `.env` giusti e
   riavvia solo i servizi che la usano. Il log è in `~/vault-sync.log`.

Non togliere il campo `id` di una voce: è quello che la collega ai servizi,
secondo [`mappa.json`](mappa.json). Il nome si può cambiare. Se una voce manca o
è vuota non viene applicato niente. La raccolta **Consultazione** non si
applica mai: sono password di database e chiavi di cifratura, tenute come
copia.

Le tue password personali stanno nel tuo vault, fuori dall'organizzazione: il
server ha un account suo, `server@vault.local`, e non le vede.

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
*/5 * * * * /opt/ron1n/scripts/vault-sync.py >>$HOME/vault-sync.log 2>&1
40 4 * * * /opt/ron1n/scripts/vault-sync.py --backup >>$HOME/vault-sync.log 2>&1
```

## Copie e ripristino

Ogni notte una copia va in `~/vault-backup` (ne restano 14). Il contenuto
delle voci è cifrato: si apre solo con la tua password principale, che nessuno
può recuperare. **Porta una copia fuori dal server.**

Per ripristinare: spegni lo stack, estrai l'archivio nel volume `vault_data`,
rinomina `db_<data>.sqlite3` in `db.sqlite3` e riaccendi.
