#!/bin/sh
# Scrive gli utenti dalle variabili d'ambiente e avvia Mosquitto. Si rifà a
# ogni avvio: per cambiare una password basta il .env.
set -eu
umask 077

utenti=/run/mosquitto/utenti
printf 'homeassistant:%s\nps5:%s\n' "$MQTT_HA_PASSWORD" "$MQTT_PS5_PASSWORD" >"$utenti"
mosquitto_passwd -U "$utenti"
# Dal repo sarebbe leggibile a tutti, e Mosquitto smetterà di accettarlo.
cat /etc/ron1n/permessi >/run/mosquitto/permessi

exec mosquitto -c /etc/ron1n/mosquitto.conf
