// Kopioi sisällön totuuden lähteestä (../data) frontendin käyttöön.
//   ../data/cards.json      → src/data/cards.json   (bundlataan, offline heti)
//   ../data/images/*.webp   → public/cards/*.webp   (palvellaan staattisesti)
// Aja: npm run sync-data (ja automaattisesti ennen dev/build).
import { cp, mkdir, readdir, copyFile, stat } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const root = resolve(here, '..')
const dataDir = resolve(root, '..', 'data')

const srcCards = join(dataDir, 'cards.json')
const srcImages = join(dataDir, 'images')
const dstCardsDir = join(root, 'src', 'data')
const dstCards = join(dstCardsDir, 'cards.json')
const dstImages = join(root, 'public', 'cards')

if (!existsSync(srcCards)) {
  console.error(`[sync-data] Lähdettä ei löydy: ${srcCards}`)
  process.exit(1)
}

await mkdir(dstCardsDir, { recursive: true })
await copyFile(srcCards, dstCards)

await mkdir(dstImages, { recursive: true })
let n = 0
for (const f of await readdir(srcImages)) {
  if (f.endsWith('.webp')) {
    await copyFile(join(srcImages, f), join(dstImages, f))
    n++
  }
}

console.log(`[sync-data] cards.json + ${n} korttikuvaa synkattu.`)
