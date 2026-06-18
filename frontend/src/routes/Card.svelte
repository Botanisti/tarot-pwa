<script>
  import { getCard, badge, tag, kw, buildSections, TAB_MAP, TABS } from '../lib/cards.js'
  import { navigate } from '../lib/router.js'
  import { tick } from 'svelte'
  import CardFrame from '../lib/components/CardFrame.svelte'

  let { id } = $props()
  let card = $derived(getCard(id))
  let tab = $state('merkitys')
  let tabsEl
  let bodyEl

  // Väli palkin alareunan ja osion otsikon välissä, ettei otsikko jää piiloon.
  const GAP = 14

  // Välilehden vaihto: jos palkki on jo kiinni ylälaidassa, vieritä uusi osio
  // sen alta alusta. Estää hypyn kun siirrytään lyhyeen osioon (esim. Varjo).
  async function selectTab(key) {
    const pinned = tabsEl && tabsEl.getBoundingClientRect().top <= 0
    tab = key
    if (pinned) {
      await tick()
      // Mitatut todelliset sijainnit (offsetTop ei vastaa pinnatun palkin kohtaa).
      const barRect = tabsEl.getBoundingClientRect()
      const bodyTop = window.scrollY + bodyEl.getBoundingClientRect().top
      // Sijoita sisällön alku palkin alapuolelle pienellä välillä.
      window.scrollTo(0, Math.max(0, bodyTop - barRect.height - GAP))
    }
  }

  // Nollaa välilehti kun kortti vaihtuu.
  $effect(() => {
    id
    tab = 'merkitys'
  })

  let sections = $derived(
    card ? buildSections(card).filter((s) => TAB_MAP[tab].includes(s.key)) : []
  )
</script>

<button class="back" onclick={() => navigate('/')}>
  <span class="lt">‹</span> Pakka
</button>

{#if !card}
  <div class="notice error">Korttia "{id}" ei löytynyt.</div>
{:else}
  <div class="hero">
    <div class="watermark">{badge(card)}</div>
    <div class="hero-inner">
      <CardFrame {card} />
      <div class="d-tag">{tag(card)}</div>
      <div class="d-name">{card.nimi}</div>
      <div class="d-kw">{kw(card)}</div>
    </div>
  </div>

  <div class="tabs" bind:this={tabsEl}>
    <div class="tabbar">
      {#each TABS as t}
        <button class="tab" class:active={tab === t.key} onclick={() => selectTab(t.key)}>{t.label}</button>
      {/each}
    </div>
  </div>

  <div class="tabbody" bind:this={bodyEl}>
    {#each sections as sec (sec.key)}
      <div class="sec" class:quote={sec.isQuote}>
        <div class="label">{sec.label}</div>
        <div class="text">{sec.text}</div>
      </div>
    {/each}
    {#if card.kirjan_sivut?.length}
      <p class="src">Lähde: kirjan sivut {card.kirjan_sivut.join(', ')}</p>
    {/if}
  </div>
{/if}
