<script>
  import { majors, filterCards, kw } from '../lib/cards.js'
  import CardFrame from '../lib/components/CardFrame.svelte'

  const FILTERS = ['Kaikki', 'Iso arkaani', 'Pieni arkaani']
  const featured = majors()

  let filter = $state('Kaikki')
  let query = $state('')
  let list = $derived(filterCards(filter, query))
</script>

<header>
  <h1 class="g-title">Tarot</h1>
  <div class="g-sub">Korttien kirja</div>
</header>

<!-- Suuren arkaanin karuselli -->
<section>
  <div class="section-head">
    <span class="it">Suuri arkaani</span>
    <span class="hint">Pyyhkäise →</span>
  </div>
  <div class="carousel hsnap">
    {#each featured as c (c.id)}
      <a class="feat" href={`#/kortti/${c.id}`}>
        <CardFrame card={c} />
        <div class="name">{c.nimi}</div>
        <div class="kw">{kw(c)}</div>
      </a>
    {/each}
  </div>
</section>

<!-- Haku -->
<div class="search" style="margin-top:26px">
  <span class="dot"></span>
  <input
    type="search"
    placeholder="Hae koko pakasta…"
    bind:value={query}
    autocomplete="off"
  />
</div>

<!-- Suodattimet -->
<div class="filters">
  {#each FILTERS as f}
    <button class="filter" class:active={filter === f} onclick={() => (filter = f)}>{f}</button>
  {/each}
</div>

<!-- Koko pakka -->
<section>
  <div class="section-head" style="margin-bottom:4px">
    <span class="it">Koko pakka <span class="count">· {list.length}</span></span>
  </div>
  {#if list.length === 0}
    <p class="empty">Ei osumia haulle "{query}".</p>
  {:else}
    {#each list as c (c.id)}
      <a class="row" href={`#/kortti/${c.id}`}>
        <CardFrame card={c} extra="thumb" />
        <div class="meta">
          <div class="name">{c.nimi}</div>
          <div class="kw">{kw(c)}</div>
        </div>
        <span class="chev">›</span>
      </a>
    {/each}
  {/if}
</section>
