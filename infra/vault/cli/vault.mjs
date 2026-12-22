// Client minimo di Vaultwarden per l'account "server" (INFRA-006), con le
// sole librerie di Node. Le voci sono cifrate da chi le scrive: il server
// Vaultwarden non le può leggere, quindi si decifrano qui.
//
//   prepara          crea account, organizzazione e raccolte; da stdin le voci
//                    da importare [{id, raccolta, nome, utente, valore, note}]
//   leggi            stampa {id: {valore, utente}} della raccolta Servizi e
//                    di Consultazione
//   invita EMAIL     dà a un account esistente la proprietà dell'organizzazione
//
// Non è la CLI di Bitwarden perché quella rifiuta un server in HTTP, e qui si
// parla con il container sulla sua rete interna.
import {
  constants,
  createCipheriv,
  createDecipheriv,
  createHmac,
  generateKeyPairSync,
  pbkdf2Sync,
  privateDecrypt,
  publicEncrypt,
  randomBytes,
  timingSafeEqual,
} from 'node:crypto'

const URL_BASE = process.env.VAULT_URL
const EMAIL = (process.env.VAULT_EMAIL ?? '').trim().toLowerCase()
const PASSWORD = process.env.VAULT_PASSWORD ?? ''
const ORG = 'ron1n'
const RACCOLTE = ['Servizi', 'Consultazione']
const ITERAZIONI = 600_000
const DISPOSITIVO = '6f2d1c1e-0d0b-4c55-9a55-726f6e316e00'

const b64 = (b) => Buffer.from(b).toString('base64')
const da64 = (s) => Buffer.from(s, 'base64')

// Chiave simmetrica di 64 byte: i primi 32 cifrano, gli altri autenticano.
function cifra(dati, chiave) {
  const iv = randomBytes(16)
  const c = createCipheriv('aes-256-cbc', chiave.subarray(0, 32), iv)
  const ct = Buffer.concat([c.update(dati), c.final()])
  const mac = createHmac('sha256', chiave.subarray(32)).update(iv).update(ct).digest()
  return `2.${b64(iv)}|${b64(ct)}|${b64(mac)}`
}

function decifra(testo, chiave) {
  const [tipo, resto] = [testo.slice(0, 1), testo.slice(2)]
  if (tipo !== '2') throw new Error(`cifratura di tipo ${tipo} non prevista`)
  const [iv, ct, mac] = resto.split('|').map(da64)
  const atteso = createHmac('sha256', chiave.subarray(32)).update(iv).update(ct).digest()
  if (!timingSafeEqual(mac, atteso)) throw new Error('voce alterata o chiave sbagliata')
  const d = createDecipheriv('aes-256-cbc', chiave.subarray(0, 32), iv)
  return Buffer.concat([d.update(ct), d.final()])
}

const cifraTesto = (t, chiave) => (t ? cifra(Buffer.from(t, 'utf8'), chiave) : null)
const decifraTesto = (t, chiave) => (t ? decifra(t, chiave).toString('utf8') : '')

const OAEP = { padding: constants.RSA_PKCS1_OAEP_PADDING, oaepHash: 'sha1' }
const cifraRsa = (dati, spki) =>
  `4.${b64(publicEncrypt({ key: spki, format: 'der', type: 'spki', ...OAEP }, dati))}`
const decifraRsa = (testo, pkcs8) =>
  privateDecrypt({ key: pkcs8, format: 'der', type: 'pkcs8', ...OAEP }, da64(testo.slice(2)))

function coppiaRsa(chiave) {
  const { publicKey, privateKey } = generateKeyPairSync('rsa', {
    modulusLength: 2048,
    publicKeyEncoding: { type: 'spki', format: 'der' },
    privateKeyEncoding: { type: 'pkcs8', format: 'der' },
  })
  return { publicKey, corpo: { publicKey: b64(publicKey), encryptedPrivateKey: cifra(privateKey, chiave) } }
}

function chiaviPassword(iterazioni) {
  const principale = pbkdf2Sync(PASSWORD, EMAIL, iterazioni, 32, 'sha256')
  // Solo la fase expand di HKDF, come i client Bitwarden.
  const espandi = (info) =>
    createHmac('sha256', principale)
      .update(info)
      .update(Buffer.from([1]))
      .digest()
  return {
    hash: b64(pbkdf2Sync(principale, PASSWORD, 1, 32, 'sha256')),
    estesa: Buffer.concat([espandi('enc'), espandi('mac')]),
  }
}

let accesso = ''
async function api(metodo, percorso, corpo, tipo = 'application/json') {
  const r = await fetch(URL_BASE + percorso, {
    method: metodo,
    headers: {
      ...(corpo ? { 'Content-Type': tipo } : {}),
      ...(accesso ? { Authorization: `Bearer ${accesso}` } : {}),
      'Bitwarden-Client-Name': 'cli',
      'Device-Type': '8',
      // Vaultwarden la pretende: è la versione dei client di cui si segue il formato.
      'Bitwarden-Client-Version': '2026.11.2',
      Accept: 'application/json',
    },
    body: corpo && (tipo === 'application/json' ? JSON.stringify(corpo) : corpo),
    signal: AbortSignal.timeout(30_000),
  })
  const testo = await r.text()
  let dati = null
  try {
    dati = testo ? JSON.parse(testo) : null
  } catch {
    // Una pagina di errore non è JSON: basta lo stato qui sotto.
  }
  if (!r.ok) {
    const motivo = dati?.errorModel?.message ?? dati?.ErrorModel?.Message ?? dati?.message ?? ''
    throw new Error(`${metodo} ${percorso}: ${r.status} ${motivo}`)
  }
  return dati
}

async function entra() {
  const pre = await api('POST', '/identity/accounts/prelogin', { email: EMAIL })
  if ((pre.kdf ?? 0) !== 0) throw new Error("l'account server deve usare PBKDF2")
  const { hash, estesa } = chiaviPassword(pre.kdfIterations)
  const t = await api(
    'POST',
    '/identity/connect/token',
    new URLSearchParams({
      grant_type: 'password',
      username: EMAIL,
      password: hash,
      scope: 'api offline_access',
      client_id: 'cli',
      deviceType: '8',
      deviceIdentifier: DISPOSITIVO,
      deviceName: 'vault-sync',
    }).toString(),
    'application/x-www-form-urlencoded',
  )
  accesso = t.access_token
  const chiave = decifra(t.Key, estesa)
  const privata = decifra(t.PrivateKey, chiave)
  const sync = await api('GET', '/api/sync?excludeDomains=true')
  const org = sync.profile.organizations.find((o) => o.name === ORG)
  return { chiave, privata, sync, org, chiaveOrg: org && decifraRsa(org.key, privata) }
}

async function registra() {
  const { hash, estesa } = chiaviPassword(ITERAZIONI)
  const chiave = randomBytes(64)
  // Senza posta configurata il server dà subito il codice di verifica.
  const codice = await api('POST', '/identity/accounts/register/send-verification-email', {
    email: EMAIL,
    name: 'Server',
  })
  await api('POST', '/identity/accounts/register/finish', {
    email: EMAIL,
    emailVerificationToken: codice,
    masterPasswordHash: hash,
    masterPasswordHint: null,
    key: cifra(chiave, estesa),
    kdf: 0,
    kdfIterations: ITERAZIONI,
    keys: coppiaRsa(chiave).corpo,
  })
}

async function creaOrg(pubblica) {
  const chiaveOrg = randomBytes(64)
  return api('POST', '/api/organizations', {
    name: ORG,
    billingEmail: EMAIL,
    key: cifraRsa(chiaveOrg, pubblica),
    keys: coppiaRsa(chiaveOrg).corpo,
    collectionName: cifraTesto(RACCOLTE[0], chiaveOrg),
    planType: 0,
  })
}

const campo = (voce, nome, chiave) =>
  decifraTesto((voce.fields ?? []).find((f) => decifraTesto(f.name, chiave) === nome)?.value, chiave)

// Le voci dell'organizzazione con il campo `id`. Le altre, e quelle nel
// cestino, si ignorano.
function voci({ sync, org, chiaveOrg }) {
  const uscita = {}
  for (const v of sync.ciphers) {
    if (v.organizationId !== org.id || v.deletedDate) continue
    // Una voce può avere la sua chiave, cifrata con quella dell'organizzazione.
    const chiave = v.key ? decifra(v.key, chiaveOrg) : chiaveOrg
    const id = campo(v, 'id', chiave)
    if (!id) continue
    if (uscita[id]) throw new Error(`due voci con id ${id}`)
    uscita[id] = {
      valore: decifraTesto(v.login?.password, chiave),
      utente: decifraTesto(v.login?.username, chiave),
    }
  }
  return uscita
}

async function stdin() {
  let t = ''
  for await (const pezzo of process.stdin) t += pezzo
  return t
}

async function prepara() {
  const daImportare = JSON.parse((await stdin()) || '[]')
  let s
  try {
    s = await entra()
  } catch (e) {
    // Solo "email o password sbagliate" può voler dire che l'account manca.
    if (!/: 400 |PBKDF2/.test(e.message)) throw e
    await registra()
    s = await entra()
  }
  if (!s.org) {
    const { publicKey } = await api('GET', `/api/users/${s.sync.profile.id}/public-key`)
    await creaOrg(da64(publicKey))
    s = await entra()
  }
  const { org, chiaveOrg } = s
  const raccolte = Object.fromEntries(
    s.sync.collections
      .filter((c) => c.organizationId === org.id)
      .map((c) => [decifraTesto(c.name, chiaveOrg), c.id]),
  )
  for (const nome of RACCOLTE) {
    if (raccolte[nome]) continue
    const c = await api('POST', `/api/organizations/${org.id}/collections`, {
      name: cifraTesto(nome, chiaveOrg),
      groups: [],
      users: [{ id: org.organizationUserId, readOnly: false, hidePasswords: false, manage: true }],
    })
    raccolte[nome] = c.id
  }
  const gia = voci(s)
  let nuove = 0
  for (const v of daImportare) {
    if (gia[v.id]) continue
    await api('POST', '/api/ciphers/create', {
      cipher: {
        type: 1,
        organizationId: org.id,
        name: cifraTesto(v.nome, chiaveOrg),
        notes: cifraTesto(v.note, chiaveOrg),
        login: { username: cifraTesto(v.utente, chiaveOrg), password: cifraTesto(v.valore, chiaveOrg) },
        fields: [{ type: 0, name: cifraTesto('id', chiaveOrg), value: cifraTesto(v.id, chiaveOrg) }],
      },
      collectionIds: [raccolte[v.raccolta]],
    })
    nuove++
  }
  console.log(`voci importate: ${nuove}, già presenti: ${daImportare.length - nuove}`)
}

async function invita(email) {
  const { org, chiaveOrg } = await entra()
  const membri = async () => (await api('GET', `/api/organizations/${org.id}/users`)).data
  let m = (await membri()).find((x) => x.email === email)
  if (!m) {
    await api('POST', `/api/organizations/${org.id}/users/invite`, {
      emails: [email],
      type: 0,
      collections: [],
      groups: [],
      permissions: {},
      accessSecretsManager: false,
    })
    m = (await membri()).find((x) => x.email === email)
  }
  // 0 invitato, 1 accettato, 2 confermato.
  if (m.status === 2) return console.log('già confermato')
  if (m.status !== 1) throw new Error('prima crea il tuo account con questa email')
  const { publicKey } = await api('GET', `/api/users/${m.userId}/public-key`)
  await api('POST', `/api/organizations/${org.id}/users/${m.id}/confirm`, {
    key: cifraRsa(chiaveOrg, da64(publicKey)),
  })
  console.log('confermato')
}

async function leggi() {
  const s = await entra()
  if (!s.org) throw new Error('organizzazione non trovata: lancia prima prepara')
  console.log(JSON.stringify(voci(s)))
}

const [comando, argomento] = process.argv.slice(2)
const comandi = { prepara, leggi, invita: () => invita((argomento ?? '').trim().toLowerCase()) }
if (!comandi[comando] || !PASSWORD) {
  console.error('uso: vault.mjs prepara | leggi | invita EMAIL (serve VAULT_PASSWORD)')
  process.exit(2)
}
comandi[comando]().catch((e) => {
  console.error(`vault: ${e.message}`)
  process.exit(1)
})
