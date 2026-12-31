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

Dopo aver cambiato `TABLET_IP`, `CONSOLE_IP` o `TV_IP` in `.env`, si riapplicano le regole:

```sh
sudo scripts/bootstrap.sh --only firewall
```

## Giochi del PC

[c0n50le](https://github.com/1r0n51uv/ron1n-c0n50le) manda a Home Assistant i giochi
del PC e le ore giocate, e il pannello li mostra (INFRA-017). Dentro il volume
`homeassistant_config`:

1. Copia `packages/console_pc.yaml` in `/config/packages/`. La configurazione
   deve avere `packages: !include_dir_named packages` sotto `homeassistant:`.
2. Aggiungi a `/config/secrets.yaml` `console_pc_webhook`, con un valore casuale,
   per esempio da `openssl rand -hex 32`. Chi lo conosce può scrivere nel sensore.
3. Scrivi l'indirizzo del PC in `CONSOLE_IP` e riapplica il firewall come sopra.
4. Riavvia Home Assistant.
5. In c0n50le, Sistema › Widget › Pannello di casa, scrivi
   `http://<IP del server>:8123/api/webhook/<valore>`.

## Cosa va in onda sulla TV

[ron1n tvOS](https://github.com/1r0n51uv/ron1n-tvOS) manda a Home Assistant cosa
c'è nel player, e il pannello lo mostra, lo comanda e fa ripartire un titolo
(INFRA-019). La TV va già collegata con l'integrazione Android Debug Bridge.

1. Copia `packages/tv.yaml` in `/config/packages/`, come per i giochi del PC.
2. Aggiungi a `/config/secrets.yaml` `tv_webhook`, con un valore casuale, per
   esempio da `openssl rand -hex 32`.
3. Scrivi l'indirizzo della TV in `TV_IP` e riapplica il firewall come sopra.
4. Riavvia Home Assistant.
5. Sulla TV, Impostazioni › Sistema › Pannello di casa, inquadra il codice e
   incolla `http://<IP del server>:8123/api/webhook/<valore>`.

Per far partire un titolo a TV spenta serve anche `script.accendi_tv`, che la
sveglia e finisce quando è accesa. Un solo segnale Wake-on-LAN a volte si perde:
lo script lo ripete finché la TV risponde. Si crea dall'interfaccia, con il
pulsante dell'integrazione Wake on LAN e il nome della propria TV:

```yaml
alias: Accendi TV
mode: single
variables:
  spenta: ['off', standby, unavailable, unknown]
sequence:
  - repeat:
      while: "{{ states('media_player.LA_TUA_TV') in spenta and repeat.index <= 18 }}"
      sequence:
        - action: button.press
          target:
            entity_id: button.IL_TUO_PULSANTE
        - if: "{{ states('media_player.LA_TUA_TV') in ['off', 'standby'] }}"
          then:
            - action: media_player.turn_on
              target:
                entity_id: media_player.LA_TUA_TV
              continue_on_error: true
        # Ripartito a TV spenta, Home Assistant la cerca sempre più di rado.
        - if: "{{ repeat.index in [3, 8, 13] and states('media_player.LA_TUA_TV') in ['unavailable', 'unknown'] }}"
          then:
            - action: homeassistant.reload_config_entry
              target:
                entity_id: media_player.LA_TUA_TV
              continue_on_error: true
        - wait_template: "{{ states('media_player.LA_TUA_TV') not in spenta }}"
          timeout: '00:00:05'
  - if: "{{ states('media_player.LA_TUA_TV') in spenta }}"
    then:
      - stop: La TV non si è accesa
        error: true
```

## Copertina del gioco sulla PS5

La PS5 dice a Home Assistant che gioco è in corso (stack `mqtt`), ma non ne
manda la copertina. `packages/ps5.yaml` la copia dalla console via FTP, in sola
lettura, e il pannello di casa la mostra (INFRA-020).

1. Crea la cartella `/config/www`, se non c'è.
2. Copia `packages/ps5.yaml` in `/config/packages/`, come per i giochi del PC.
3. Riavvia Home Assistant: compare `sensor.ps5_copertina`.

Serve il server FTP acceso sulla PS5, sulla porta 2121. Se è spento, il gioco si
vede lo stesso, senza copertina. Le immagini stanno in `/config/www/ps5`, che
Home Assistant serve a chiunque arrivi al suo indirizzo, senza accesso.

## Accendere e spegnere PC e PS5

`packages/accendi.yaml` porta `script.accendi_pc` e `script.accendi_ps5`: il pannello
di casa mostra "Accendi" quando il PC o la console sono spenti (INFRA-023).

1. Copia `packages/accendi.yaml` e `packages/accendi_ps5.py` in `/config/packages/`,
   come per i giochi del PC. Se ti serve uno solo dei due, togli l'altro script.
2. **PC**: attaccalo a una presa smart e scrivi la sua entità in `CONSOLE_PRESA` nel
   `.env`. Nel BIOS imposta l'accensione al ritorno della corrente. Lo script accende
   la presa e non la spegne mai: se è già accesa non fa niente e lo scrive nel registro.
   Con il suo sensore di potenza in `CONSOLE_POTENZA`, la presa si spegne da sola
   circa 3 minuti dopo il PC, fino a 6 se c0n50le era aperto, ed è pronta per la
   volta dopo. Disattiva la sospensione in Windows: a PC sospeso la presa gli
   toglierebbe corrente e si perderebbe il lavoro aperto.
   Per spegnerlo c'è `input_button.c0n50le_spegni_pc`: lo legge c0n50le (0.5.4 o
   successiva), se è aperto e ha il token di Home Assistant in Sistema › Widget. Il
   PC si spegne 30 secondi dopo, anche con un gioco in corso.
3. **PS5**: in Impostazioni › Sistema › Risparmio energetico › Funzioni disponibili
   in modalità di riposo, attiva la connessione a Internet e l'accensione dalla
   rete. In Sistema › Riproduzione remota attivala, poi scrivi l'indirizzo della
   console in `PS5_IP` e il codice in `PS5_CODICE`.
4. `./infra.sh up homeassistant`.

Il codice della PS5 si ottiene una volta sola, collegandosi alla console come fa
PS Remote Play, per esempio con [chiaki-ng](https://github.com/streetpea/chiaki-ng) o
[pyremoteplay](https://pypi.org/project/pyremoteplay/): è il numero che si ricava da
`RegistKey`. Chi lo conosce, in casa, può accendere la console: non va nel repo.

La PS5 si accende solo dal riposo. Da spenta non ascolta la rete, e serve il
controller o il tasto.

## Pasti e dati di ron1nOS

`packages/ron1nos.yaml` legge da ron1nOS i piatti di oggi, cosa scongelare o
preparare, calorie, download e stato del server (INFRA-021). Il token resta sul
server: il tablet non lo vede.

1. In ron1nOS, Impostazioni › App iOS, creane uno di nome `casa` e scrivilo in
   `RON1NOS_TOKEN` del `.env`.
2. Copia `packages/ron1nos.yaml` in `/config/packages/`, come per i giochi del PC.
3. `./infra.sh up ron1nos homeassistant`: riavvia entrambi.

Gli avvisi sono le azioni delle ricette, che si scrivono nell'app iOS: per esempio
"Scongela il pesce", un giorno prima alle 21. Le foto generate da ron1nOS si
copiano in `/config/www/ron1nos`, che Home Assistant serve senza accesso.

## Raccolta rifiuti

`packages/rifiuti.yaml` ha il calendario di cosa mettere fuori ogni sera
(INFRA-022). Copialo in `/config/packages/` e riavvia Home Assistant. Per cambiare
un giorno si modifica il file, poi Strumenti per sviluppatori › YAML › Entità
modello.

## Dati e aggiornamenti

Configurazione, utenti e storico stanno nel volume `homeassistant_config`, le
chiavi della rete Matter in `homeassistant_matter`.
Tag fisso, Watchtower non lo tocca: per aggiornare si cambia il tag in
`compose.yaml` in una PR, dopo aver letto le note di rilascio.
