# Revisione dell'architettura: ron1n

_10 novembre 2026 · skill `improve-codebase-architecture` · ambito: hot spot recenti (`scripts/bootstrap.sh`, `infra.sh`, `scripts/cleanup.sh`, `scripts/cloudflare.sh`, `infra/ios/builder/ios-build.sh`, `infra/proxy/Caddyfile`)_

Non esistono `GLOSSARY.md` né `docs/adr/`. Il linguaggio di dominio viene dalle spec INFRA-, SETUP- e IOSB-. Le decisioni sono registrate come requisiti "superato da": SETUP-005 → 009 e SETUP-006 → 008.

**Vocabolario.** _modulo_ (module) · _interfaccia_ (interface) · _implementazione_ · _profondità_ (deep/shallow) · _seam_ · _adapter_ · _leverage_ · _locality_. In bash un modulo è uno script, una libreria caricata con `source` o un gruppo di funzioni.

## Il seam che c'è già

I test sostituiscono i comandi esterni con stub sul PATH: `docker` finto in `test-infra-sh.sh`, `curl` finto in `test-cloudflare-sh.sh`. È un seam vero: la porta è il nome del comando, l'adapter è lo script finto.

Funziona però solo negli script che hanno una guardia "solo libreria": `INFRA_LIB`, `RON1N_BOOTSTRAP_LIB`, `IOS_BUILD_LIB`. `cleanup.sh` e `cloudflare.sh` non ce l'hanno, quindi si possono testare solo da un capo all'altro.

Il filesystem non ha seam: i percorsi sono assoluti (`/etc/...`) e `/dev/tty` compare 14 volte in `bootstrap.sh`.

## Riepilogo

| #   | Candidato                                                           | Forza            | Dipendenze                         |
| --- | ------------------------------------------------------------------- | ---------------- | ---------------------------------- |
| 1   | Modulo "env degli stack": derivazioni dei `.env` in un posto        | **Strong**       | in-process + local-substitutable   |
| 2   | Voci simmetriche bootstrap/cleanup (applica/rimuovi)                | **Strong**       | local-substitutable + stub su PATH |
| 3   | Builder iOS: stato di `segui` separato dalla source, seam per xtool | **Strong** (bug) | local-substitutable + mock         |
| 4   | Catalogo dei siti e DOMINIO                                         | Worth exploring  | in-process                         |
| 5   | Helper duplicati (log, utente, `compose`)                           | Speculative      | in-process                         |

---

## 1. Modulo "env degli stack" — **Strong**

**Dipendenze:** in-process (la tabella delle derivazioni) + local-substitutable (cartella temporanea).

### File

- `infra.sh` (335): `env_create` L141-163, `make_envs` L168-194, `env_get` L112, `rand` L117
- `scripts/bootstrap.sh` (762): `env_get` L42, `rand` L47, `env_quote`/`env_set` L523-532, `ask_ron1nos` L564-586, `ask_stack_env` L591-648, `ask_envs` L653-684
- `scripts/cloudflare.sh` L66-73, `scripts/cleanup.sh` L71-80, `scripts/validate-infra.sh` L31: ognuno legge DOMINIO a modo suo

### Prima → Dopo

```mermaid
flowchart LR
  subgraph Prima
    I["infra.sh<br/>make_envs + env_create"] --> E[(".env degli stack")]
    B["bootstrap.sh<br/>ask_stack_env + env_set"] --> E
    C1[cloudflare.sh sed DOMINIO] -.-> E
    C2[cleanup.sh] -.-> E
  end
  subgraph Dopo
    L["lib/env.sh<br/>tabella derivazioni · ordine stack<br/>env_get / env_put"] --> E2[(".env")]
    S1[sorgente: casuale] --> L
    S2[sorgente: terminale] --> L
  end
```

**Problema.** Ogni derivazione è scritta due volte:

- `DATABASE_URL`: `infra.sh:192` e `bootstrap.sh:626`;
- credenziali di qBittorrent e PUID/PGID;
- l'ordine "postgres e torrent prima di ron1nos".

`CLAUDE.md` stesso dice di aggiornare sia `make_envs` sia `ask_stack_env`: ammette che la conoscenza sta in due posti.

**Divergenza reale (verificata).** `IOS_URL` derivato da DOMINIO esiste solo in `bootstrap.sh:619`. Nel percorso senza terminale (`make_envs`) resta il default `ios.ron1n.space` anche se DOMINIO è diverso.

### Altre fragilità

- `env_create` usa `sed "s|…|$val|"` senza quoting e si rompe con `|` o `&`. `env_set` invece gestisce gli apici.
- `cloudflare.sh:70` legge DOMINIO senza togliere gli apici.

**Soluzione.** Una libreria `lib/env.sh` con un'interfaccia piccola:

- `env_get` e `env_put`, con un quoting unico;
- `stack_env STACK SORGENTE`, che contiene la tabella derivata/segreta/chiesta/default.

La sorgente è un adapter: `casuale` per `infra.sh`, `terminale` per bootstrap.

**Vincolo.** Bootstrap gira con `curl | sh` prima che il repo esista. Le voci `env` e `stack` però girano dopo `clone_repo`, quindi da lì in poi possono caricare la libreria.

### Benefici

- Locality: una derivazione si scrive una volta.
- Un test della tabella con una sorgente "risposte da file". Oggi `ask_*` non ha nessun test.
- `IOS_URL` e il quoting tornano coerenti.

---

## 2. Voci simmetriche bootstrap/cleanup — **Strong**

**Dipendenze:** local-substitutable (rootfs temporaneo) + stub su PATH (`apt-get`, `systemctl`, `ufw`, `sshd`, `tailscale`).

### File

- `scripts/bootstrap.sh`: `VOCI` L53, `setup_updates` L269, `install_docker` L283-337, `install_tailscale` L347, `setup_ssh` L371, `setup_firewall` L394
- `scripts/cleanup.sh` (340): `ITEMS` L35, `remove_firewall` L253, `remove_ssh` L265, `remove_tailscale` L288, `clean_*` L214-240

### Prima → Dopo

| Prima                                                                                                     | Dopo                                                                                        |
| --------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| `bootstrap.sh` conosce i marcatori `# BEGIN ron1n DOCKER-USER`, `10-ron1n.conf` e il keyring di Tailscale | `scripts/voci/firewall.sh` contiene `applica` e `rimuovi` e definisce le costanti una volta |
| `cleanup.sh` ripete gli stessi percorsi e marcatori                                                       | `bootstrap.sh` e `cleanup.sh` diventano dispatcher sulla stessa lista                       |
| due vocabolari: `aggiornamenti … stack` e `stacks volumes … repo`                                         | un vocabolario solo                                                                         |
| l'invariante "ciò che installo lo tolgo" è solo una frase in `CLAUDE.md`                                  | test di andata e ritorno per voce                                                           |

**Problema.** I dettagli interni sono copiati fra i due script e le copie stanno già divergendo:

- `remove_ssh` (`cleanup:273`) chiama `systemctl` senza il fallback `has_systemd` che bootstrap usa per WSL (SETUP-013);
- `clean_cert` toglie i file di SETUP-006, che è superato;
- `cleanup.sh` carica `infra.sh` e poi deve ricalcolare `ROOT`/`INFRA` (L59-67), quindi il seam lascia passare dettagli.

### Soluzione

- Un file per voce, con `applica` e `rimuovi`.
- Un prefisso `RON1N_ROOTFS` per i percorsi `/etc`, così i test possono puntarli in una cartella temporanea.

### Benefici

- Locality: un percorso o un marcatore in un posto solo.
- "Applica poi rimuovi lascia il rootfs com'era" diventa un test.
- `cleanup.sh` diventa caricabile nei test.

---

## 3. Builder iOS: stato di `segui` separato dalla source — **Strong**

**Dipendenze:** local-substitutable (repo git locale) + mock di `xtool` sul PATH.

**File:** `infra/ios/builder/ios-build.sh` (317): `cmd_build` L207-264, `pubblica` L160-205, `cmd_segui` L273-294.

```mermaid
sequenceDiagram
  participant S as segui
  participant B as cmd_build
  participant P as pubblica
  S->>S: sha remoto ≠ $STORE/.commit ?
  S->>B: build main
  B-->>B: build OK, ma manca VERSIONE o bundle
  B--xP: (salta: L256)
  Note over S: .commit invariato, .fallito non scritto<br/>→ ricompila lo stesso sha a ogni giro
```

### Bug (verificato)

- `cmd_segui` confronta lo sha remoto con `$STORE/.commit`.
- Lo scrive solo `pubblica`, che però gira solo se `VERSIONE` e `bundle` non sono vuoti.
- Se manca `Info.plist` o il `bundleID`, la build riesce, `.fallito` non viene scritto e lo stesso commit si ricompila a ogni `IOS_INTERVALLO`, per sempre.

### Shallow

- `pubblica` prende 7 argomenti posizionali: un'interfaccia complessa quasi quanto il suo corpo.
- `cmd_build` mescola lock, clone, versione, build, prune e pubblicazione, e non ha test.

### Soluzione

- Un file di stato `.ultimo` (l'ultimo sha compilato), indipendente dalla source.
- `pubblica` riceve un descrittore `APP_*` invece degli argomenti posizionali.
- `xtool` diventa una porta, con uno stub che crea `App.ipa`.
- `segui` accetta un'opzione "un giro solo" per i test.

### Benefici

- Il ciclo di ricompilazione infinito sparisce.
- `cmd_build` si testa da un capo all'altro con un repo locale.
- L'interfaccia di `pubblica` si restringe.

---

## 4. Catalogo dei siti e DOMINIO — Worth exploring

**Dipendenze:** in-process.

### File

- `infra/proxy/Caddyfile` (56)
- `bootstrap.sh` `summary_stack` L701-706: legge gli host dal Caddyfile con una regex
- `cloudflare.sh` L195-198
- `ios-build.sh` L22, `infra/ios/compose.yaml` L32, `infra/ios/.env.example`
- `infra/_app-template/compose.yaml`

**Cosa non è un problema.** La lista dei siti non è duplicata fra Caddyfile e Cloudflare: il tunnel usa il wildcard `*.DOMINIO`.

### Le perdite vere

- `ios.` è scritto a mano in 5 posti.
- `/sidestore` è condiviso fra `ios-build.sh` e `cloudflare.sh` senza un posto unico.
- `hermes` punta a `dojo-dashboard:9119`, che appartiene a un altro repo: una dipendenza esterna non dichiarata.
- Aggiungere un'app richiede di toccare compose, Caddyfile e a volte `ORDER` e `make_envs`.

### Soluzione

- Minima: `infra.sh siti` stampa gli host, così il parser è uno solo.
- Più ambiziosa: ogni stack ha un frammento `infra/<stack>/Caddyfile` incluso con `import`.

**Nota collegata.** `ios` non è in `ORDER` (`infra.sh:18`), quindi parte dopo Caddy. È il contrario del commento "Caddy per ultimo".

---

## 5. Helper duplicati — Speculative

- `step`/`info`/`die` sono copiati in 4 file.
- `env_get` e `rand` sono duplicati fra `infra.sh` e `bootstrap.sh`.
- La ricerca del primo utente con UID ≥ 1000 è scritta due volte.
- `compose()` in `bootstrap.sh` L34-38 non lo chiama nessuno ed è da eliminare.

Deletion test: eliminare questi helper non sposta complessità da nessuna parte. Sono shallow ma banali. Conviene unificarli solo insieme al candidato 1. `ios-build.sh` gira nel container e non vedrebbe comunque la libreria.

---

## Termini di dominio da mettere in un GLOSSARY.md

stack · voce (bootstrap e cleanup) · `.env`/`.env.example` · valori condivisi (INFRA-002) · ORDER · DOMINIO · sito · tunnel/Access/policy/service token · source di SideStore · novità della versione · segui/autobuild.

## Raccomandazione principale

**Il #3 subito, perché è un bug concreto e piccolo. Poi il #1.**

Il #1 tocca i file che cambiano più spesso. Chiude la divergenza su `IOS_URL` e dà a bootstrap e `infra.sh` un'interfaccia unica e testabile per i `.env`. Il #2 si appoggia alla stessa libreria.
