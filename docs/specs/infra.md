# Infra

Prefisso ID: `INFRA` · Label: `mod:infra`

Gli stack Docker Compose di [`infra/`](../../infra/) si accendono e si
spengono tutti insieme con un solo script, `infra.sh` nella radice del
repo, anche la prima volta su un server appena installato. Non installa Docker né configura il
sistema: quello resta al primo setup del server
([`server-setup.md`](../server-setup.md)).

## Requisiti

### INFRA-001 · Avviare tutti gli stack con un comando

Stato: fatto (#21)

Dalla radice del repo (sul server `/opt/ron1n`) `./infra.sh up` accende
tutti gli stack di `infra/` nell'ordine giusto.

Accettazione:

- [ ] Senza argomenti avvia ogni stack con un `compose.yaml` in `infra/`,
      tranne le cartelle che iniziano con `_` (i template).
- [ ] L'ordine rispetta le dipendenze: Postgres per primo e sano prima di
      ron1nOS, Caddy per ultimo. Uno stack nuovo, non ancora nell'elenco,
      parte dopo gli altri senza modificare lo script.
- [ ] Con uno o più nomi (`./infra.sh up torrent ron1nos`) avvia solo quegli
      stack; un nome sconosciuto è un errore che elenca gli stack validi.
- [ ] Si può rilanciare: gli stack già accesi restano accesi, quelli con il
      compose cambiato vengono ricreati.
- [ ] Se Docker manca o non risponde si ferma subito con un messaggio che
      dice cosa fare; se uno stack non parte si ferma e indica quale.
- [ ] Alla fine mostra lo stato dei container avviati.
- [ ] Funziona con Docker 29 (Watchtower compreso).

### INFRA-002 · Primo avvio senza passaggi a mano

Stato: fatto (#21)

Su un server dove gli stack non sono mai partiti, `./infra.sh up` prepara
da solo quello che serve, senza toccare ciò che esiste già.

Accettazione:

- [ ] Crea le reti Docker esterne `proxy` e `db` se mancano.
- [ ] Per ogni stack con `.env.example` e senza `.env` crea il `.env`
      (permessi 600) con password casuali al posto di quelle d'esempio.
- [ ] I valori condivisi fra stack sono coerenti: la password del database
      di ron1nOS in Postgres è quella di `DATABASE_URL`, le credenziali di
      qBittorrent sono le stesse in torrent e ron1nos.
- [ ] `PUID`/`PGID` sono quelli dell'utente che lancia lo script (con
      `sudo`, quelli dell'utente che ha chiamato sudo).
- [ ] Crea la cartella dei download (`DOWNLOADS_DIR`) se manca.
- [ ] Un `.env` che esiste già non viene mai modificato. Uno stack nuovo con
      `.env.example` ma senza regole note non parte finché il `.env` non
      c'è: lo script lo dice e prosegue con gli altri.
- [ ] Dopo il primo avvio stampa dove sono le credenziali generate.

### INFRA-003 · Spegnere tutti gli stack con un comando

Stato: fatto (#21)

`./infra.sh down` spegne tutti gli stack, nell'ordine inverso all'avvio.

Accettazione:

- [ ] Senza argomenti spegne ogni stack di `infra/` (stessa selezione di
      INFRA-001), con nomi spegne solo quelli.
- [ ] Ordine inverso: prima Caddy, così niente è più raggiungibile, per
      ultimo Postgres, così le app chiudono le connessioni prima.
- [ ] Rimuove i container ma conserva volumi, `.env` e reti: dopo
      `./infra.sh up` tutto torna com'era, dati compresi.
- [ ] Uno stack già spento non è un errore.

### INFRA-004 · Vedere lo stato degli stack

Stato: fatto (#21)

`./infra.sh status` mostra, stack per stack, i container e il loro stato.
`./infra.sh` senza comando o con un comando sconosciuto spiega l'uso.

Accettazione:

- [ ] Per ogni stack elenca i container con stato e salute, o dice che è
      spento.
- [ ] Non cambia niente: non crea reti, `.env` né container.

### INFRA-005 · Una sola copia accende gli stack

Stato: in corso · Richiesta del proprietario il 2026-12-22

Il 2 dicembre 2026 sei stack sono ripartiti da una seconda copia del repo, con
`.env` incompleti: login, Documenti e YAZIO di ron1nOS si sono spenti senza un
avviso.

Accettazione:

- [ ] `up` e `down` si fermano, senza toccare niente, se uno degli stack
      richiesti gira da un'altra cartella, e dicono quale.
- [ ] `INFRA_FORZA=1` li sposta nella copia da cui si lancia.
- [ ] `status` funziona da qualunque copia.

### INFRA-006 · Vault delle password

Stato: in corso · Richiesta del proprietario il 2026-12-22

Vaultwarden tiene le credenziali del server e le password personali.

Accettazione:

- [ ] Si apre solo dai dispositivi su Tailscale, in HTTPS; ascolta su
      `127.0.0.1` e non sta sulla rete `proxy`.
- [ ] Le iscrizioni sono chiuse e il pannello di amministrazione è spento.
- [ ] Il server usa un account suo, che vede solo l'organizzazione `ron1n`.
- [ ] Ogni notte una copia in `~/vault-backup`, con permessi 600.

### INFRA-007 · I servizi attingono dal vault

Stato: in corso · Richiesta del proprietario il 2026-12-22

`scripts/vault-sync.py` porta i valori dal vault ai `.env`.

Accettazione:

- [ ] Un valore cambiato nel vault arriva entro 5 minuti in tutti i `.env` che
      lo usano, e ripartono solo quei servizi.
- [ ] Una voce mancante, vuota o che romperebbe il file ferma tutto, senza
      toccare niente.
- [ ] Le voci con `applica: false` non si scrivono mai nei `.env`.
- [ ] Un riavvio non riuscito si riprova al giro dopo.
- [ ] Con il vault spento i servizi partono con l'ultimo valore.
- [ ] Nessun valore finisce nei log.

### INFRA-008 · Credenziali cifrate sul disco

Stato: in corso · Richiesta del proprietario il 2026-12-22

Accettazione:

- [ ] Ogni `.env` nominato nella mappa, e quello del vault, sul disco è
      cifrato; in chiaro sta solo in RAM.
- [ ] Dopo un riavvio si riaprono da soli; `infra.sh` non ne crea uno nuovo al
      posto di uno chiuso.
- [ ] Un file modificato a mano si cifra al giro dopo, e uno vuoto non prende
      il posto di quello buono.
- [ ] Un valore nuovo entra nel vault con `--metti`, mai dalla riga di comando.
- [ ] Le voci hanno nomi `Dove · Cosa` e una categoria.

### INFRA-009 · Pagina dei container

Stato: in corso · Richiesta del proprietario il 2026-12-22

Una pagina semplice e leggera su `containers.ron1n.space` per vedere quali
container sono accesi, e accenderli, spegnerli e riavviarli.

Accettazione:

- [ ] Elenca tutti i container, anche quelli fuori da `infra/`, con lo stato
      e da quanto tempo; quelli spenti stanno in cima.
- [ ] Accende, spegne e riavvia. Prima di spegnere chiede conferma.
- [ ] Caddy, il tunnel e la pagina stessa si possono solo riavviare.
- [ ] Non offre altro: niente rimozioni, creazioni, log o console.
- [ ] Un errore di Docker si legge nella pagina.
- [ ] Si raggiunge solo dietro Cloudflare Access.

### INFRA-010 · Home Assistant

Stato: in corso · Richiesta del proprietario il 2026-12-23

Home Assistant comanda i dispositivi di casa, per il pannello sul tablet
all'ingresso (repo `ron1n-home`).

Accettazione:

- [ ] Si configura da `casa.ron1n.space`, dietro Cloudflare Access.
- [ ] Sulla rete di casa la porta 8123 è aperta solo a `TABLET_IP`, a
      `CONSOLE_IP` (INFRA-017) e a `TV_IP` (INFRA-019); senza, a nessuno. Un indirizzo cambiato non lascia aperto quello di prima.
- [ ] Dalla rete di casa entrano solo le porte con cui i dispositivi Govee,
      Tuya e Roborock rispondono e si annunciano.
- [ ] Il tablet lo raggiunge anche con internet spento.
- [ ] I dispositivi Matter si comandano dalla rete di casa; il server Matter
      risponde solo a Home Assistant.
- [ ] Versione fissa; i dati stanno in un volume e restano dopo `down`.
- [ ] Nessuna password dei dispositivi nel repo o nei `.env`.

### INFRA-011 · JDownloader

Stato: tolto il 2026-12-27, sostituito da INFRA-013

JDownloader scarica dai siti di file hosting, comandato dal browser.

Accettazione:

- [ ] Si usa da `jdownloader.ron1n.space`, dietro Cloudflare Access.
- [ ] Nessuna porta sull'host.
- [ ] I file finiscono nella cartella dei download di qBittorrent, di proprietà
      dell'utente degli stack.
- [ ] Versione fissa; i dati stanno in un volume e restano dopo `down`.

### INFRA-012 · Client FTP

Stato: tolto il 2026-12-27, sostituito da INFRA-015

Dal browser, anche dal telefono, si mandano i file scaricati da qBittorrent e
pyLoad a server FTP esterni, e viceversa. Lo fa OpenList.

Accettazione:

- [ ] Si usa da `ftp.ron1n.space`, dietro Cloudflare Access e con un suo login.
- [ ] Mostra la cartella dei download e i server FTP o SFTP collegati.
- [ ] La copia la fa il server: continua anche a pagina chiusa.
- [ ] Nessuna porta sull'host; i file copiati nei download sono dell'utente
      degli stack.
- [ ] La password di accesso sta nel vault e non compare nei log.
- [ ] Versione fissa; i dati stanno in un volume e restano dopo `down`.

### INFRA-013 · Scaricare da un link

Stato: in corso · Richiesta del proprietario il 2026-12-27

Dal telefono si incolla un link e il server lo scarica. Prende il posto di
JDownloader, la cui finestra da telefono è scomoda.

Accettazione:

- [ ] `scarica.ron1n.space`, dietro Cloudflare Access, è pensata prima per il
      telefono: si usa con una mano, senza zoom né scorrimento laterale.
- [ ] Incollati uno o più link, il download parte senza altre conferme.
- [ ] Di ogni download si vedono avanzamento, velocità e tempo che resta; se non
      riesce, il motivo in italiano e il messaggio originale.
- [ ] Si riprova, si toglie, si mette tutto in pausa e si puliscono i completati.
- [ ] Un altro sito non può far partire download né azioni.
- [ ] Un captcha con un testo da leggere si risolve nella pagina.
- [ ] La chiave di pyLoad non arriva al browser; la password sta nel vault e
      quella predefinita non funziona.
- [ ] I file finiscono nella cartella dei download di qBittorrent, di proprietà
      dell'utente degli stack.

### INFRA-014 · Estrarre gli archivi

Stato: in corso · Richiesta del proprietario il 2026-12-27

Dalla pagina Scarica si estrae un archivio scaricato.

Accettazione:

- [ ] Un download completato che è un archivio (zip, 7z, rar, tar anche
      compresso) ha il pulsante Estrai. Così anche gli archivi arrivati nella
      cartella per altre vie, finché non sono estratti.
- [ ] I file finiscono in una cartella accanto all'archivio, con il suo nome senza
      estensione. L'archivio resta.
- [ ] Si vede la percentuale, e si può interrompere.
- [ ] La cartella compare solo a estrazione finita: un errore, un'interruzione o
      un riavvio non lasciano file a metà.
- [ ] Una cartella che c'è già non viene toccata.
- [ ] Se serve una password la chiede; non resta scritta da nessuna parte.
- [ ] Un archivio non può scrivere fuori dalla sua cartella. Sotto 1 GB liberi
      ci si ferma.

### INFRA-015 · Inviare i file via FTP

Stato: in corso · Richiesta del proprietario il 2026-12-27

Dalla pagina Scarica si manda un file scaricato o estratto a un server FTP. Prende
il posto di OpenList.

Accettazione:

- [ ] Si sceglie un file o una cartella dei download, o un solo file al suo
      interno, anche arrivato da qBittorrent.
- [ ] Il server è uno salvato o uno nuovo, che si può salvare. Quelli salvati si
      modificano e si eliminano.
- [ ] Si vedono percentuale, velocità e tempo che resta. Si interrompe e si
      riprova; di una cartella riparte da quello che manca.
- [ ] Un file prende il suo nome solo quando è arrivato tutto, e la dimensione
      viene controllata se il server la dice.
- [ ] Un file diverso con lo stesso nome non viene sostituito senza chiederlo.
- [ ] Le password dei server salvati non arrivano al browser.
- [ ] Chi invia legge i download senza poterli cambiare.

### INFRA-016 · Eliminare i file

Stato: in corso · Richiesta del proprietario il 2026-12-27

Dalla pagina Scarica si elimina dal server un file scaricato.

Accettazione:

- [ ] Chiede conferma, e distingue tra togliere dall'elenco ed eliminare.
- [ ] Di un archivio diviso si eliminano tutte le parti; la cartella estratta solo
      se lo si sceglie.
- [ ] Non si elimina quello che si sta estraendo, né niente fuori dalla cartella dei
      download.

### INFRA-017 · Giochi del PC

Stato: in corso · Richiesta del proprietario il 2026-12-28

Il pannello di casa mostra i giochi del PC e le ore giocate, che manda c0n50le.

Accettazione:

- [ ] Il sensore `sensor.console_pc` ha stato, minuti totali e gli ultimi 5 giochi
      con minuti, ultima partita e copertina.
- [ ] Dopo 3 minuti senza notizie il PC risulta spento.
- [ ] A PC spento, e dopo un riavvio di Home Assistant, giochi e ore restano.
- [ ] Il webhook risponde solo dalla rete locale, e il firewall apre la porta solo a
      `CONSOLE_IP`. Il suo indirizzo segreto non sta nel repo.

### INFRA-018 · Addon per Nuvio

Stato: in corso · Richiesta del proprietario il 2026-12-29

[ron1n Metadata](https://github.com/1r0n51uv/ron1n-metadata) unisce i cataloghi degli
addon di Nuvio e lo leggono le app della TV, anche fuori casa.

Accettazione:

- [ ] La paginetta è su `metadata.DOMINIO`, dietro Cloudflare Access.
- [ ] L'addon risponde senza login solo su `metadata.DOMINIO/a/<segreto>/`:
      `scripts/cloudflare.sh` crea l'eccezione solo per `/a`.
- [ ] Le scelte e il collegamento a Nuvio restano dopo un aggiornamento.

### INFRA-019 · Cosa va in onda sulla TV

Stato: in corso · Richiesta del proprietario il 2026-12-29

Il pannello di casa mostra cosa si guarda in ron1n tvOS, lo comanda e fa ripartire
un titolo lasciato a metà.

Accettazione:

- [ ] Il sensore `sensor.tv_in_onda` ha stato, titolo, immagine, posizione e durata.
- [ ] Dopo 90 secondi senza notizie la TV risulta ferma.
- [ ] `script.tv_riproduci` accende la TV se serve e apre il titolo in ron1n tvOS;
      accetta solo un id IMDb.
- [ ] Il webhook risponde solo dalla rete locale, e il firewall apre la porta solo a
      `TV_IP`. Il suo indirizzo segreto non sta nel repo.

### INFRA-020 · PS5 in Home Assistant

Stato: in corso · Richiesta del proprietario il 2026-12-29

La PS5 manda a Home Assistant temperature, consumi, gioco e trofei con
[ps5-homeassistant](https://github.com/Marice/ps5-homeassistant), e ne riceve
notifiche e comandi. Passano da un broker MQTT sul server.

Accettazione:

- [ ] In Home Assistant compare da solo il dispositivo "PS5".
- [ ] Il broker chiede sempre utente e password. Il firewall apre la porta solo a
      `PS5_IP`; senza, a nessuno.
- [ ] L'utente della console scrive solo i suoi valori e legge solo i suoi comandi.
- [ ] Le password le genera `infra.sh` e non stanno nel repo.
- [ ] I valori conservati restano dopo un riavvio del broker.
- [ ] `sensor.ps5_copertina` dà la copertina del gioco in corso, copiata dalla
      console; se la copia non riesce resta vuota.

### INFRA-021 · Dati di ron1nOS per il pannello

Stato: in corso · Richiesta del proprietario il 2026-12-30

Il pannello all'ingresso mostra i piatti di oggi, cosa scongelare o preparare
prima, calorie, download e stato del server.

Accettazione:

- [ ] Il tablet riceve i dati da Home Assistant e non ha un token di ron1nOS.
- [ ] L'API di ron1nOS è aperta in più solo sul server stesso (`127.0.0.1`).
- [ ] Senza token Home Assistant funziona e quei dati non compaiono.
- [ ] Le foto delle ricette generate da ron1nOS si copiano in Home Assistant; il
      token non compare tra i processi né nei log.
- [ ] Documenti e file non passano da qui.

### INFRA-022 · Raccolta rifiuti

Stato: in corso · Richiesta del proprietario il 2026-12-30

Il pannello all'ingresso dice cosa mettere fuori stasera e nei giorni dopo.

Accettazione:

- [ ] `sensor.rifiuti` dà i tipi da esporre per i prossimi 14 giorni.
- [ ] Il mercoledì segue la settimana del mese: vetro il primo e il terzo, lattine
      il secondo e il quarto; il quinto vale come il primo, vetro.
- [ ] Il calendario si cambia in un file solo, senza aggiornare l'app.

### INFRA-023 · Accendere e spegnere PC e PS5 dal pannello

Stato: in corso · Richiesta del proprietario il 2026-12-30

Dal pannello all'ingresso si accendono il PC dei giochi e la PS5.

Accettazione:

- [ ] `script.accendi_pc` accende il PC dalla sua presa smart, e non la spegne mai; con
      la presa già accesa non fa niente e lo scrive nel registro, tranne se il PC è
      appena stato spento: allora aspetta la presa e lo riaccende.
- [ ] Spento il PC, la presa si spegne da sola entro pochi minuti; mai mentre consuma
      o mentre c0n50le è aperto.
- [ ] `input_button.c0n50le_spegni_pc` fa spegnere il PC in modo pulito da c0n50le.
- [ ] `script.accendi_ps5` sveglia la PS5 dal riposo; senza indirizzo o codice dà un
      errore che dice cosa manca.
- [ ] Presa, indirizzo e codice stanno solo nel `.env`, e il codice non compare tra i
      processi.

## Note

- Niente backup, per scelta del 2026-10-22: lo spegnimento non salva nulla. Fa
  eccezione il vault (INFRA-006).
- Lo script di primo setup del server (`scripts/bootstrap.sh`, in prova)
  potrà chiamare `infra.sh up` invece di avviare gli stack da sé.
- Watchtower 1.7.1 parla con l'API Docker 1.25, che Docker 29 rifiuta:
  il suo compose fissa `DOCKER_API_VERSION=1.44`.
