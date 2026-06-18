// Yhteys tunnistus-backendiin. Devissä /api proxytetaan localhost:8000:iin.
const API_BASE = (typeof __API_BASE__ !== 'undefined' && __API_BASE__) || ''
const RECOGNIZE_URL = `${API_BASE}/api/recognize`

/**
 * Lähettää JPEG-blobin tunnistettavaksi.
 * @returns {Promise<{card_id:string, confidence:number, top3:Array}>}
 */
export async function recognize(blob) {
  const form = new FormData()
  form.append('file', blob, 'card.jpg')
  const res = await fetch(RECOGNIZE_URL, { method: 'POST', body: form })
  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(`Tunnistus epäonnistui (${res.status}). ${detail}`)
  }
  return res.json()
}

/**
 * Skaalaa <video>/<canvas>-kuvan ~maxSide px JPEG-blobiksi (kevyt lähetys).
 */
export function frameToJpeg(source, maxSide = 640, quality = 0.85) {
  const sw = source.videoWidth || source.width
  const sh = source.videoHeight || source.height
  const scale = Math.min(1, maxSide / Math.max(sw, sh))
  const w = Math.round(sw * scale)
  const h = Math.round(sh * scale)
  const canvas = document.createElement('canvas')
  canvas.width = w
  canvas.height = h
  canvas.getContext('2d').drawImage(source, 0, 0, w, h)
  return new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', quality))
}
