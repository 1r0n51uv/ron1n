# ios

Le app iOS di ron1n si compilano qui, sul server, con
[xtool](https://github.com/xtool-org/xtool): niente Mac. L'IPA esce non
firmata e si installa sul telefono con SideStore, che la firma con il tuo
Apple ID. Specifica: [`docs/specs/ios-build.md`](../../docs/specs/ios-build.md).

| Servizio        | Cosa fa                                                                        |
| --------------- | ------------------------------------------------------------------------------ |
| `ios-builds`    | pagina `https://ios.ron1n.space` con le IPA, sempre accesa, dietro Access      |
| `ios-autobuild` | compila main a ogni commit nuovo e la mette nella source                       |
| `ios-builder`   | Swift e xtool; si lancia a mano, non parte con `./infra.sh up` (profilo build) |

## Configurazione

In `.env`:

- `IOS_DIR`: cartella dell'host per Xcode.xip, SDK, sorgenti e IPA,
  `/srv/ron1n-ios` di default. Servono una decina di GB liberi: non in
  `/var`.
- `IOS_REPO`: il repo dell'app, `ron1nOS` di default.
- `IOS_SOTTOCARTELLA`: la cartella dell'app nel repo, `ios` di default; vuota
  se è alla radice. `ios-autobuild` compila solo quando cambia lei.
- `GITHUB_TOKEN`: per un repo privato. Su GitHub, **Settings → Developer
  settings → Fine-grained tokens**, solo il repo dell'app, permesso
  **Contents: Read-only**. Vuoto per un repo pubblico.
- `IOS_URL`: indirizzo della pagina, per i link nella source di SideStore.
- `IOS_INTERVALLO`: ogni quanti secondi `ios-autobuild` controlla main.

`./infra.sh up` crea `.env` e le cartelle; dopo una modifica rilancia
`./infra.sh up ios`.

## SDK iOS, una volta sola

1. Da un browser qualsiasi, con il tuo Apple ID (basta quello gratuito),
   scarica **Xcode 27** da
   [developer.apple.com/download/all](https://developer.apple.com/download/all/?q=Xcode).
   Pesa diversi GB.
2. Copialo nella cartella `IOS_DIR` del server, per esempio
   `scp Xcode_27.xip <utente>@ron1n:/srv/ron1n-ios/`.
3. Installa l'SDK (qualche minuto; la prima volta costruisce anche
   l'immagine del builder):

   ```sh
   cd /opt/ron1n
   docker compose -f infra/ios/compose.yaml run --rm ios-builder sdk
   ```

4. Controlla che l'SDK sia sull'host, in `IOS_DIR/home/.swiftpm/swift-sdks`,
   poi il `.xip` si può cancellare.

La licenza di Xcode ne ammette l'uso solo su hardware Apple: estrarne
l'SDK su Linux è una zona grigia, scelta sapendolo.

## Build

```sh
docker compose -f infra/ios/compose.yaml run --rm ios-builder build        # main
docker compose -f infra/ios/compose.yaml run --rm ios-builder build v0.2   # un tag, branch o commit
```

L'IPA va in `IOS_DIR/builds` come `<app>-<commit>.ipa` e come `<app>.ipa`,
sempre l'ultima. Restano le ultime 5 build. Il numero di build è il numero
di commit e la versione diventa `major.minor.<commit>`: sale da sola.

Non serve lanciarla dopo un merge: `ios-autobuild` controlla main ogni 5
minuti e compila da solo. Per metterlo in pausa su un server basta un
`compose.override.yaml` accanto a `compose.yaml` che gli dà un profilo
(`profiles: ["autobuild"]`). Il suo log:
`docker compose -f infra/ios/compose.yaml logs -f ios-autobuild`.

## Segreti dell'app

I repo delle app sono pubblici, quindi un token dentro l'app non sta nel
codice: sta in `IOS_DIR/segreti/<bundle id>/`, e `build` ne copia il
contenuto sopra i sorgenti, con lo stesso percorso, prima di compilare. Per
ron1nOS iOS è `IOS_DIR/segreti/home.ron1n.ios/Sources/Ron1nKit/Incorporati+Build.swift`:

```swift
extension Incorporati {
  public static let dallaBuild = Incorporati(
    tokenApp: "r1n_…",  // creato dalle Impostazioni della dashboard
    accesso: CredenzialiAccesso(clientId: "…", clientSecret: "…"))  // ~/.cf-home/ron1nos-ios.json
}
```

Senza la cartella l'app esce con i segreti vuoti e si accede a mano. Chi
scarica l'IPA da `ios.ron1n.space/store` può estrarre i segreti: la
cartella è fuori da Access, per SideStore.

## La source delle app

`https://ios.ron1n.space/store/source.json` è un elenco solo, nel formato di
AltStore, da aggiungere una volta all'app con cui installi (FlareStore,
SideStore, Feather…). Le app stanno in [`store.json`](store.json):

| `tipo`   | Da dove viene                                                                                       |
| -------- | --------------------------------------------------------------------------------------------------- |
| `nostra` | compilata qui: ogni build di main lascia l'IPA e la sua scheda in `IOS_DIR/builds/store`            |
| `source` | dalla source di chi la sviluppa; l'IPA si scarica dalle sue release di GitHub, non da questo server |

`scripts/ios-store.py` la ricompone da cron ogni 30 minuti. Se una fonte non
risponde, o rimanda a un indirizzo diverso da `scaricaDa`, l'app resta com'era.

Con `"conBuild": true` il numero di build entra nella versione
(`1.1.0-beta.6.205`): serve per chi pubblica build diverse con lo stesso nome.
L'IPA dichiara ancora la versione senza: se uno store rifiuta l'installazione o
propone sempre l'aggiornamento, va tolto.

```cron
*/30 * * * * /opt/ron1n/scripts/ios-store.py >>$HOME/ios-store.log 2>&1
```

La cartella `store` è l'unica fuori da Cloudflare Access, perché questi
client non sanno fare il login: la prepara `scripts/cloudflare.sh` (SETUP-011).
È pubblica, quindi un'IPA con dei segreti dentro non ci deve finire.

Le novità di una nostra versione sono la sezione del `CHANGELOG.md` dell'app o,
se manca, i titoli dei commit nuovi (IOSB-005).

## Installazione sul telefono

Da Safari (al primo accesso Cloudflare Access chiede il codice via mail): `https://ios.ron1n.space`, tocca l'IPA, poi
**Condividi → SideStore** (oppure in SideStore **+** e scegli il file da
**Download**). SideStore la firma e la installa; con l'Apple ID gratuito
la firma dura 7 giorni e SideStore la rinnova da solo.

## Aggiornare Swift o xtool

Le versioni sono fisse in [`builder/Dockerfile`](builder/Dockerfile) e
nel tag dell'immagine in `compose.yaml`: cambiale insieme, poi
`docker compose -f infra/ios/compose.yaml build ios-builder`. Una versione
nuova di xtool può chiedere una versione nuova di Xcode: in quel caso
rifai l'SDK (`xtool sdk remove` dentro il builder, poi `sdk`).
