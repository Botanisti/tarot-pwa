<script>
  import { route } from './lib/router.js'
  import { onMount, tick } from 'svelte'
  import Nav from './lib/components/Nav.svelte'
  import Home from './routes/Home.svelte'
  import Card from './routes/Card.svelte'
  import Camera from './routes/Camera.svelte'

  let r = $derived($route)

  // Selausposition muisti: kortti ja kamera avautuvat aina ylhäältä, mutta
  // galleriaan palatessa palautetaan aiempi vierityskohta (78 kortin listaa
  // ei tarvitse selata alusta joka kerta).
  let galleryY = 0
  onMount(() => {
    const onScroll = () => { if (r.name === 'home') galleryY = window.scrollY }
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  })

  $effect(() => {
    // Riippuvuus reittiin (nimi + kortin id) → ajetaan jokaisella navigoinnilla.
    const name = r.name
    void r.id
    // Luetaan galleryY vasta tickin jälkeen, ettei effect riipu siitä (muuten
    // jokainen vieritys laukaisisi sen uudelleen).
    tick().then(() => window.scrollTo(0, name === 'home' ? galleryY : 0))
  })
</script>

<main class="app">
  {#if r.name === 'home'}
    <Home />
  {:else if r.name === 'card'}
    <Card id={r.id} />
  {:else if r.name === 'camera'}
    <Camera />
  {/if}
</main>

<Nav />
