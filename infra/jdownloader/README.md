# jdownloader

[JDownloader 2](https://jdownloader.org/) scarica dai siti di file hosting. Gira
nell'immagine [`jlesage/jdownloader-2`](https://github.com/jlesage/docker-jdownloader-2),
che mostra la sua finestra nel browser. Specifica: INFRA-011 in
[`docs/specs/infra.md`](../../docs/specs/infra.md).

## Primo avvio

1. `./infra.sh up jdownloader`, poi ricarica Caddy (vedi
   [`infra/README.md`](../README.md)).
2. Apri `https://jdownloader.ron1n.space`, dietro Cloudflare Access. La prima
   volta JDownloader si aggiorna da solo e ci mette qualche minuto.

I file finiscono in `/output`, che sull'host è `DOWNLOADS_DIR`: la stessa
cartella dello stack [`torrent`](../torrent/README.md).

## Rete

- L'interfaccia (5800) non è pubblicata sull'host e non ha un suo login: la
  raggiunge Caddy, sempre dietro Cloudflare Access.
- Per l'app e l'estensione del browser serve un account MyJDownloader, da
  inserire in Impostazioni › MyJDownloader. Passano dai server di MyJDownloader,
  non da Cloudflare Access.

## Dati e aggiornamenti

Impostazioni, account e coda dei download stanno nel volume
`jdownloader_config`. JDownloader si aggiorna da solo; l'immagine ha il tag
fisso, Watchtower non la tocca: per aggiornarla si cambia il tag in
`compose.yaml` in una PR.
