#!/bin/sh
# Test della scelta delle voci di bootstrap.sh (SETUP-013): opzioni,
# variabili d'ambiente, default in WSL e dipendenze. Carica solo le
# funzioni, senza toccare il sistema.
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fails=0

ok() { echo "ok   $*"; }
ko() {
  echo "FAIL $*"
  fails=$((fails + 1))
}

# Le voci scelte con gli argomenti in $ARGS (una parola ciascuno) e le
# variabili date, o "errore". Ogni prova in una shell nuova, con solo le
# variabili che le passa env.
voci() {
  # ARGS va diviso in parole; il codice tra apici gira nella shell figlia.
  # shellcheck disable=SC2086,SC2016
  env -i PATH="$PATH" RON1N_BOOTSTRAP_LIB=1 RON1N_WSL="${WSL:-0}" "$@" \
    sh -c '
    . "$0"
    parse_args "$@"
    echo "$SCELTE|$CHIEDI"
  ' "$ROOT/scripts/bootstrap.sh" ${ARGS:-} 2>/dev/null || echo errore
}

expect() {
  desc=$1
  want=$2
  shift 2
  got=$(voci "$@")
  if [ "$got" = "$want" ]; then ok "$desc"; else ko "$desc: atteso '$want', avuto '$got'"; fi
}

tutte="aggiornamenti docker gruppi tailscale ssh firewall repo env stack"

expect "senza opzioni: tutte, con il menu" "$tutte|1"
senza_ts_ssh="aggiornamenti docker gruppi firewall repo env stack|0"
ARGS=--yes expect "--yes: tutte, senza menu" "$tutte|0"
ARGS="--skip tailscale,ssh" expect "--skip con virgole" "$senza_ts_ssh"
ARGS=--skip=tailscale,ssh expect "--skip=..." "$senza_ts_ssh"
ARGS="--skip tailscale --skip ssh" expect "--skip ripetuto" "$senza_ts_ssh"
ARGS="--only stack,repo" expect "--only, nell'ordine di esecuzione" "repo stack|0"
ARGS="--only repo,stack --skip stack" expect "--only e --skip insieme" "repo|0"
expect "RON1N_SKIP" "aggiornamenti docker gruppi tailscale firewall repo env stack|0" \
  RON1N_SKIP=ssh
expect "RON1N_ONLY con spazi" "docker stack|0" RON1N_ONLY="stack docker"
expect "RON1N_SKIP_TAILSCALE=1 come prima" \
  "aggiornamenti docker gruppi ssh firewall repo env stack|0" RON1N_SKIP_TAILSCALE=1
ARGS="--skip tailscal" expect "voce sconosciuta" "errore"
ARGS=--boh expect "opzione sconosciuta" "errore"
ARGS=--skip expect "--skip senza elenco" "errore"
WSL=1 expect "WSL: senza tailscale, ssh e firewall" \
  "aggiornamenti docker gruppi repo env stack|1"
WSL=1 ARGS="--only ssh" expect "WSL con --only: si può chiedere ssh" "ssh|0"

if ARGS=--help voci | grep -q '^Uso: bootstrap.sh'; then ok "--help"; else ko "--help"; fi

# Dipendenze: env e stack vogliono il repo, stack vuole docker.
dipendenze() {
  # shellcheck disable=SC2016 # gira nella shell figlia
  env -i PATH="$PATH" TESTPATH="$1" RON1N_BOOTSTRAP_LIB=1 RON1N_DIR="$tmp/repo" SCELTE="$2" sh -c '
    . "$0"
    PATH=$TESTPATH
    has_systemd() { return 0; }
    check_voci >/dev/null
    echo "$SCELTE"
  ' "$ROOT/scripts/bootstrap.sh" 2>/dev/null || echo errore
}

expect_dip() {
  got=$(dipendenze "$2" "$3")
  if [ "$got" = "$4" ]; then ok "$1"; else ko "$1: atteso '$4', avuto '$got'"; fi
}

nodocker=$tmp/bin
mkdir -p "$nodocker"
for c in sh sed tr grep cat env; do ln -s "$(command -v "$c")" "$nodocker/$c"; done
withdocker=$tmp/bin2
cp -a "$nodocker" "$withdocker"
printf '#!/bin/sh\n' >"$withdocker/docker"
chmod +x "$withdocker/docker"

expect_dip "stack senza repo né voce repo" "$withdocker" "stack" "errore"
expect_dip "stack con la voce repo" "$withdocker" "repo stack" "repo stack"
mkdir -p "$tmp/repo/.git"
expect_dip "stack con il repo già clonato" "$withdocker" "stack" "stack"
expect_dip "stack senza docker" "$nodocker" "stack" "errore"
expect_dip "stack con la voce docker" "$nodocker" "docker stack" "docker stack"
expect_dip "nessuna voce" "$withdocker" "" "errore"

# INFRA-010: le regole di Home Assistant, con ip e ufw finti. L'elenco delle
# regole sta in un file, così si vede cosa resta dopo un cambio di indirizzo.
regole=$tmp/regole
finti=$tmp/finti
mkdir -p "$finti" "$tmp/casa/infra/homeassistant" "$tmp/casa/infra/mqtt"
printf '#!/bin/sh\necho "192.0.2.0/24 src 192.0.2.10"\n' >"$finti/ip"
cat >"$finti/ufw" <<'FAKE'
#!/bin/sh
case $1 in
  allow)
    regola=$*
    printf '%s # %s\n' "${regola% comment *}" "${regola##* comment }" >>"$REGOLE"
    ;;
  status) awk '{ printf "[%2d] %s\n", NR, $0 }' "$REGOLE" ;;
  --force) sed -i "$3d" "$REGOLE" ;;
esac
FAKE
chmod +x "$finti/ip" "$finti/ufw"

firewall_casa() {
  printf 'TABLET_IP=%s\nCONSOLE_IP=%s\nTV_IP=%s\n' "$1" "${2-}" "${3-}" >"$tmp/casa/infra/homeassistant/.env"
  # shellcheck disable=SC2016 # gira nella shell figlia
  env -i REGOLE="$regole" FINTI="$finti" RON1N_BOOTSTRAP_LIB=1 RON1N_DIR="$tmp/casa" PATH="$PATH" sh -c '
    . "$0"
    PATH=$FINTI:$PATH
    ext_if=eth0
    firewall_casa >/dev/null
  ' "$ROOT/scripts/bootstrap.sh"
}
# Gli indirizzi a cui la porta 8123 è aperta sulla rete di casa.
aperta_a() { sed -n 's/^allow in on eth0 proto tcp from \([^ ]*\) to any port 8123 .*/\1/p' "$regole" | tr '\n' ' '; }

expect_casa() {
  got=$(aperta_a)
  if [ "$got" = "$2" ]; then ok "$1"; else ko "$1: atteso '$2', avuto '$got'"; fi
}

: >"$regole"
firewall_casa ""
expect_casa "Home Assistant: senza TABLET_IP chiuso in casa" ""
firewall_casa 192.0.2.20
expect_casa "Home Assistant: aperto solo al tablet" "192.0.2.20 "
firewall_casa 192.0.2.30
expect_casa "Home Assistant: indirizzo cambiato, il vecchio si chiude" "192.0.2.30 "
firewall_casa ""
expect_casa "Home Assistant: TABLET_IP tolto, si richiude" ""
firewall_casa 192.0.2.20 192.0.2.40
expect_casa "Home Assistant: aperto anche al PC dei giochi" "192.0.2.20 192.0.2.40 "
firewall_casa 192.0.2.20 192.0.2.50
expect_casa "Home Assistant: PC cambiato, il tablet resta" "192.0.2.20 192.0.2.50 "
firewall_casa 192.0.2.20
expect_casa "Home Assistant: CONSOLE_IP tolto, resta il tablet" "192.0.2.20 "
firewall_casa 192.0.2.20 "" 192.0.2.60
expect_casa "Home Assistant: aperto anche alla TV" "192.0.2.20 192.0.2.60 "
firewall_casa 192.0.2.20
expect_casa "Home Assistant: TV_IP tolto, resta il tablet" "192.0.2.20 "
# INFRA-020: il broker MQTT solo alla PS5, che non raggiunge Home Assistant.
broker_a() { sed -n 's/^allow in on eth0 proto tcp from \([^ ]*\) to any port 1883 .*/\1/p' "$regole" | tr '\n' ' '; }
for ip in 192.0.2.70 192.0.2.80 ""; do
  echo "PS5_IP=$ip" >"$tmp/casa/infra/mqtt/.env"
  firewall_casa 192.0.2.20
  got=$(broker_a)
  if [ "$got" = "${ip:+$ip }" ]; then ok "MQTT: aperto solo a '$ip'"; else ko "MQTT: atteso '$ip', avuto '$got'"; fi
  expect_casa "MQTT: con PS5_IP '$ip' Home Assistant resta solo al tablet" "192.0.2.20 "
done
if grep -q 'from 192.0.2.0/24 to any port 4002,6666,6667,7000,58866 # dispositivi' "$regole"; then
  ok "Home Assistant: porte dei dispositivi solo dalla rete di casa"
else
  ko "Home Assistant: porte dei dispositivi solo dalla rete di casa"
fi

if [ "$fails" -gt 0 ]; then
  echo "$fails test falliti"
  exit 1
fi
echo "tutti i test passati"
