// Kevyt hash-pohjainen reititin (ei riippuvuuksia).
// Reitit:  #/                selailu (galleria + haku)
//          #/kortti/:id      kortin sivu
//          #/kamera          kameratunnistus
import { readable } from 'svelte/store'

function parse() {
  const hash = window.location.hash.replace(/^#/, '') || '/'
  const [path] = hash.split('?')
  const parts = path.split('/').filter(Boolean) // esim ["kortti","00-narri"]
  if (parts.length === 0) return { name: 'home' }
  if (parts[0] === 'kortti' && parts[1]) return { name: 'card', id: decodeURIComponent(parts[1]) }
  if (parts[0] === 'kamera') return { name: 'camera' }
  return { name: 'home' }
}

export const route = readable(parse(), (set) => {
  const update = () => set(parse())
  window.addEventListener('hashchange', update)
  return () => window.removeEventListener('hashchange', update)
})

export function navigate(to) {
  window.location.hash = to.startsWith('#') ? to : `#${to}`
}
