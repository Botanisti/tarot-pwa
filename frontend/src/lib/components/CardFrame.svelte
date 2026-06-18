<script>
  import { imageUrl, badge } from '../cards.js'
  let { card, extra = '' } = $props()
</script>

<div class={`frame ${extra}`}>
  {#if card.kuvatiedosto}
    <img src={imageUrl(card)} alt={card.nimi} loading="lazy" />
  {:else}
    <span class="glyph">{badge(card)}</span>
  {/if}
</div>
