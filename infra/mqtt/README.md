# mqtt

[Mosquitto](https://mosquitto.org/) è il broker con cui la PS5 parla a Home
Assistant (INFRA-020 in [`docs/specs/infra.md`](../../docs/specs/infra.md)). Sulla
console gira [ps5-homeassistant](https://github.com/Marice/ps5-homeassistant), che
funziona solo su una PS5 con jailbreak.

## Sul server

1. `./infra.sh up mqtt`: crea `infra/mqtt/.env` con due password casuali.
2. Fissa sul router l'indirizzo della PS5, scrivilo in `PS5_IP` nel `.env` e
   riapplica il firewall:

   ```sh
   sudo scripts/bootstrap.sh --only firewall
   ```

3. In Home Assistant, Impostazioni › Dispositivi e servizi › Aggiungi integrazione ›
   **MQTT**: broker `127.0.0.1`, porta `1883`, utente `homeassistant`, password
   `MQTT_HA_PASSWORD`.

## Sulla console

Servono `ps5-exporter.elf` (i valori) e `ps5-homeassistant.elf` (li manda), dalle
pagine delle release di [Marice](https://github.com/Marice). `ps5-signal.elf` è
facoltativo: aggiunge luce e suoni.

1. Crea via FTP `/data/ps5-homeassistant/config.json`:

   ```json
   {
     "host": "<IP del server>",
     "username": "ps5",
     "password": "<MQTT_PS5_PASSWORD>",
     "power_actions": false
   }
   ```

2. Carica i payload in quest'ordine: `ps5-exporter`, `ps5-homeassistant`,
   `ps5-signal`. Per averli a ogni avvio, mettili così nella lista
   dell'autoloader.
3. Sulla TV compare "connected to Home Assistant", e in Home Assistant il
   dispositivo "PS5".

[Signal Companion](https://github.com/Marice/ps5-signal-companion) fa gli stessi
passi da un'app sulla console.

## Da sapere

- Con `power_actions` a `true` compaiono i pulsanti di riposo e spegnimento. Lo
  spegnimento toglie il jailbreak fino al prossimo exploit.
- In riposo la console risulta non disponibile, e da Home Assistant non si può
  svegliare.
- MQTT viaggia in chiaro sulla rete di casa. Chi ha la password `ps5` può scrivere
  solo valori e dispositivi MQTT, non leggere il resto.
- `ps5-exporter` apre sulla console la porta 9100, senza password e in sola
  lettura, a tutta la rete di casa.
- Le notifiche sulla TV escono senza l'icona di Home Assistant: la console la
  scaricherebbe dalla porta 8123, che per lei resta chiusa.
- Per cambiare una password: `.env`, `./infra.sh up mqtt`, poi Home Assistant o
  la console.
