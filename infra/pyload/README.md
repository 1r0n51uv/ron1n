# pyload

Scarica dai link incollati dal telefono. Specifica: INFRA-013 in
[`docs/specs/infra.md`](../../docs/specs/infra.md).

- **[`scarica.ron1n.space`](https://scarica.ron1n.space)**: la pagina di tutti i
  giorni ([`app/`](app)). Incolli i link, vedi avanzamento ed errori, riprovi,
  togli, metti in pausa.
- **[`pyload.ron1n.space`](https://pyload.ron1n.space)**: l'interfaccia completa
  di [pyLoad](https://github.com/pyload/pyload), per gli account premium e le
  impostazioni. Utente `pyload`, password "Server · Accesso pyLoad" del vault.

Tutte e due stanno dietro Cloudflare Access. La pagina non ha un altro login.

## Primo avvio

`./infra.sh up pyload`, poi riavvia Caddy. I file finiscono in `DOWNLOADS_DIR`, la
stessa cartella dello stack [`torrent`](../torrent/README.md), visibile anche in
[`openlist`](../openlist/README.md).

## Dal menu Condividi di iPhone

In Comandi Rapidi crea un comando che riceve **URL** dal foglio di condivisione,
con due azioni: **Codifica URL** sull'input, poi **Apri URL** con
`https://scarica.ron1n.space/?link=` seguito dal testo codificato. La pagina si
apre con il link già scritto: a scaricare ci pensi tu, così un altro sito non può
far partire download al posto tuo.

## Limiti

- **Captcha**: quelli con un testo da leggere si risolvono nella pagina, che va
  tenuta aperta. Gli altri, come reCAPTCHA, solo nell'interfaccia di pyLoad e con
  il suo script per il browser.
- **Download interrotti o non riusciti**: possono lasciare nella cartella pezzi di
  file (`.chunk0`, `.chunks`), da togliere a mano.
- **Magnet e torrent** vanno in qBittorrent.

## Come funziona

[`init/10-ron1n`](init/10-ron1n) gira a ogni avvio, prima di pyLoad: imposta la
password dal `.env`, crea la chiave API della pagina, che deriva dalla password, e
spegne il debug. Il server della pagina parla con pyLoad e al browser dà solo
l'elenco e le azioni: la chiave non esce.

## Aggiornamenti

L'immagine esce solo dal ramo di sviluppo di pyLoad, quindi il tag indica una
build precisa e Watchtower non la tocca. Per aggiornare si cambia il tag in
`compose.yaml` in una PR, provando che la pagina legga ancora lo stato. Conviene
farlo spesso: gli aggiornamenti sistemano i siti che cambiano e problemi di
sicurezza.
