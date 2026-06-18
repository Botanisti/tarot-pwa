// Korttisisältö (totuuden lähde ../../data/cards.json, synkattu sync-data.mjs:llä).
// Lisäksi design-version B (Tähtikartta) johdetut kentät: badge, tag, kw, glyph.
import data from '../data/cards.json'

export const deck = data
export const cards = data.kortit

const byId = new Map(cards.map((c) => [c.id, c]))
export const getCard = (id) => byId.get(id)
export const imageUrl = (card) => `/cards/${card.kuvatiedosto}`

// Maan symboli + elementti (Thoth): Sauvat=Tuli, Maljat=Vesi, Miekat=Ilma, Lantit=Maa.
const SUIT_META = {
  sauvat: { name: 'Sauvat', glyph: '△', elementti: 'Tuli' },
  maljat: { name: 'Maljat', glyph: '▽', elementti: 'Vesi' },
  miekat: { name: 'Miekat', glyph: '◇', elementti: 'Ilma' },
  lantit: { name: 'Lantit', glyph: '○', elementti: 'Maa' },
}

export const isMajor = (c) => c.kategoria === 'Suuri arkaani'
export const suitOf = (c) => (isMajor(c) ? null : SUIT_META[c.id.split('-')[0]] ?? null)

// Korttinipun badge: suuri arkaani → roomalainen numero, pieni → maan symboli.
export const badge = (c) => (isMajor(c) ? c.numero : suitOf(c)?.glyph ?? '✦')
// Tag-teksti: "Suuri arkaani" tai maan nimi.
export const tag = (c) => (isMajor(c) ? 'Suuri arkaani' : suitOf(c)?.name ?? 'Pieni arkaani')
// Kolme ensimmäistä avainsanaa yhdistettynä.
export const kw = (c) => (c.avainsanat ?? []).slice(0, 3).join('  ·  ')

export const majors = () => cards.filter(isMajor)

// Galleria-suodatus + haku (nimi + avainsanat, case-insensitive substring).
export function filterCards(filter, query) {
  return cards.filter((c) => {
    if (filter === 'Iso arkaani' && !isMajor(c)) return false
    if (filter === 'Pieni arkaani' && isMajor(c)) return false
    const q = query.trim().toLowerCase()
    if (q) {
      const hay = `${c.nimi} ${(c.avainsanat ?? []).join(' ')}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
}

// Kortin näkymän osiot (avain → otsikko + teksti + tyyli).
export function buildSections(c) {
  if (!c) return []
  const yLabel =
    c.yhteys_tyyppi === 'astrologinen' ? 'Astrologinen yhteys'
    : c.yhteys_tyyppi === 'elementaalinen' ? 'Elementti'
    : 'Yhteys'
  const defs = [
    ['kuvaus', 'Kuvaus', c.kuvaus, false],
    ['neuvo', 'Neuvo', c.neuvo, false],
    ['joht', 'Johtopäätökset', c.johtopaatokset, false],
    ['kaant', 'Käänteinen merkitys', c.kaanteinen_merkitys, false],
    ['yht', yLabel, c.yhteys, false],
    ['kys', 'Pohdittavaksi', c.kysymys, true],
    ['med', 'Meditaatio', c.meditaatio, true],
  ]
  return defs
    .filter(([, , text]) => text)
    .map(([key, label, text, isQuote]) => ({ key, label, text, isQuote }))
}

// Välilehti → osioavaimet (Tähtikartta-näkymä).
export const TAB_MAP = {
  merkitys: ['kuvaus', 'yht'],
  neuvo: ['neuvo', 'joht'],
  varjo: ['kaant'],
  mieti: ['kys', 'med'],
}
export const TABS = [
  { key: 'merkitys', label: 'Merkitys' },
  { key: 'neuvo', label: 'Neuvo' },
  { key: 'varjo', label: 'Varjo' },
  { key: 'mieti', label: 'Mietiskely' },
]
