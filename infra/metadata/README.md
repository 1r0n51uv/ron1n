# metadata

[ron1n Metadata](https://github.com/1r0n51uv/ron1n-metadata): un addon per
Nuvio e ron1n-tvOS che unisce i cataloghi degli altri addon e dà schede
complete in italiano. Specifica: INFRA-018 in
[`docs/specs/infra.md`](../../docs/specs/infra.md).

## Avvio

1. Copia `.env.example` in `.env` e compila le tre chiavi.
2. `./infra.sh up metadata`, poi riavvia Caddy se il Caddyfile è cambiato.
3. `scripts/cloudflare.sh` apre il percorso pubblico `/a/`.
4. Su `metadata.ron1n.space` collega Nuvio e copia l'indirizzo dell'addon.

## Sicurezza

La paginetta non ha login: la protegge solo Cloudflare Access. L'addon sotto
`/a/<segreto>/` è fuori da Access, perché le app della TV non sanno fare il
login: senza il segreto risponde 404. Il segreto e il collegamento a Nuvio
stanno nel volume `metadata_data`.
