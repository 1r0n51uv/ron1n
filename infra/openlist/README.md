# openlist

[OpenList](https://github.com/OpenListTeam/OpenList) è il client FTP del server,
da browser e da telefono: mostra insieme la cartella dei download e i server FTP
o SFTP collegati, e copia dall'una agli altri. Le copie le fa il server in
background: la pagina si può chiudere. Specifica: INFRA-012 in
[`docs/specs/infra.md`](../../docs/specs/infra.md).

## Primo avvio

1. `./infra.sh up openlist`, poi riavvia Caddy.
2. Apri `https://ftp.ron1n.space`, dietro Cloudflare Access, ed entra come
   `admin` con la password "Server · Accesso OpenList" del vault.
3. In Gestisci › Archivi aggiungi la cartella dei download: driver `Local`,
   percorso di mount `/Download`, cartella radice `/downloads`. Ci sono sia i
   file di [`torrent`](../torrent/README.md) sia quelli di
   [`jdownloader`](../jdownloader/README.md).

## Collegare un server FTP

In Gestisci › Archivi › Aggiungi, driver `FTP` o `SFTP`:

- **Percorso di mount**: il nome con cui compare, per esempio `/NAS`.
- **Indirizzo**: host e porta, `ftp.esempio.it:21` o `esempio.it:22`.
- **Codifica** (solo FTP): `UTF-8`.

Il driver FTP non cifra: utente, password e file viaggiano in chiaro, e i server
che accettano solo FTPS non si collegano. Se il server offre SFTP, usa quello.

Per trasferire: seleziona i file, Copia, scegli la cartella di destinazione.
L'avanzamento è in Gestisci › Attività.

## Dati e aggiornamenti

Archivi collegati e impostazioni stanno nel volume `openlist_data`, password dei
server FTP comprese. Tag fisso, Watchtower non lo tocca: per aggiornare si
cambia il tag in `compose.yaml` in una PR. Conviene farlo spesso, le versioni
nuove correggono anche problemi di sicurezza.

Dal browser si caricano file fino a 100 MB, il limite di Cloudflare. Le copie
fra server non ci passano e non hanno limite.
