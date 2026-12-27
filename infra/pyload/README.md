# pyload

Scarica dai link incollati dal telefono, estrae gli archivi e manda i file ai
server FTP. Specifiche: da INFRA-013 a INFRA-015 in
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
stessa cartella dello stack [`torrent`](../torrent/README.md).

## Estrarre gli archivi

Un archivio scaricato ha il pulsante **Estrai**: i file finiscono in una cartella
accanto, con lo stesso nome senza estensione, e l'archivio resta. Si vede la
percentuale e si può interrompere. Vale per zip, 7z, rar e tar, anche compressi;
di un archivio in più parti si estrae la prima, quando ci sono tutte.

Lo fa [`app/estrai.py`](app/estrai.py) nel container `estrai`, una per volta: è su
una rete che non esce, raggiungibile solo dalla pagina. Specifica: INFRA-014.

## Eliminare

**Elimina**, su un download finito, chiede se toglierlo solo dall'elenco o anche dal
server, con la cartella estratta o senza. Dal server non si recupera.

## Inviare via FTP

**Invia**, accanto a un download finito, o **Invia un file** per tutto quello che
c'è nella cartella. Si sceglie cosa e il server: uno salvato, o uno nuovo da
salvare. L'indirizzo può essere `host:porta`; senza utente l'accesso è anonimo.

- Durante l'invio il file sul server si chiama `nome.parte`, e prende il suo nome
  quando è arrivato tutto. Quelli già arrivati, con la stessa dimensione, si
  saltano: riprovare una cartella riparte da quello che manca.
- FTP non cifra né la password né i file. Con FTPS il certificato del server dev'essere
  valido. SFTP non c'è.
- I server salvati, password comprese, stanno nel volume `pyload_server`, che legge
  solo il container `invia`. L'elenco degli invii si svuota quando riparte.

Lo fa [`app/invia.py`](app/invia.py), che vede i download in sola lettura.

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
