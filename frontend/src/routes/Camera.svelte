<script>
  import { onMount, onDestroy } from 'svelte'
  import { recognize, frameToJpeg } from '../lib/api.js'
  import { getCard, imageUrl } from '../lib/cards.js'
  import { navigate } from '../lib/router.js'

  let video
  let stream = null
  let status = $state('init') // init | live | working | result | error
  let error = $state('')
  let result = $state(null)

  onMount(async () => {
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 1280 } },
        audio: false,
      })
      video.srcObject = stream
      await video.play()
      status = 'live'
    } catch (e) {
      error = 'Kameraa ei voitu avata. Salli kamera ja käytä HTTPS:ää (tai localhost).'
      status = 'error'
    }
  })

  onDestroy(() => stream?.getTracks().forEach((t) => t.stop()))

  async function capture() {
    if (status !== 'live') return
    status = 'working'
    error = ''
    try {
      const blob = await frameToJpeg(video, 640, 0.85)
      result = await recognize(blob)
      status = 'result'
    } catch (e) {
      error = e.message ?? 'Tunnistus epäonnistui.'
      status = 'error'
    }
  }

  function retry() {
    result = null
    status = stream ? 'live' : 'error'
  }

  const card = $derived(result ? getCard(result.card_id) : null)
  const pct = (x) => `${Math.round(x * 100)} %`
</script>

<header>
  <h1 class="g-title" style="font-size:30px">Tunnista kortti</h1>
  <div class="g-sub">Osoita kameralla</div>
</header>

<div class="camera-wrap">
  <!-- svelte-ignore a11y_media_has_caption -->
  <video bind:this={video} playsinline muted></video>
  {#if status === 'live'}<div class="reticle"></div>{/if}
</div>

{#if status === 'error'}
  <div class="notice error">{error}</div>
{/if}

{#if status === 'result' && result}
  <div class="notice">
    {#if card}
      <strong>{card.nimi}</strong> — varmuus {pct(result.confidence)}
    {:else}
      Tunnistettu: {result.card_id} ({pct(result.confidence)})
    {/if}
    {#if result.top3?.length > 1}
      <div class="muted" style="margin-top:6px; font-size:0.8rem">
        Muut: {result.top3.slice(1).map((t) => `${getCard(t.card_id)?.nimi ?? t.card_id} (${pct(t.confidence)})`).join(', ')}
      </div>
    {/if}
  </div>
{/if}

<div class="btn-row">
  {#if status === 'result' && card}
    <button class="btn" onclick={() => navigate(`/kortti/${result.card_id}`)}>Avaa kortti ›</button>
    <button class="btn secondary" onclick={retry}>Uudelleen</button>
  {:else if status === 'error'}
    <button class="btn secondary" onclick={retry}>Yritä uudelleen</button>
  {:else}
    <button class="btn" onclick={capture} disabled={status !== 'live'}>
      {status === 'working' ? 'Tunnistetaan…' : 'Ota kuva'}
    </button>
  {/if}
</div>

<p class="muted center" style="margin-top:12px; font-size:0.8rem">
  Aseta kortti kehyksen sisään hyvässä valossa.
</p>
