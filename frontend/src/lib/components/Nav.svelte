<script>
  import { route } from '../router.js'
  let current = $derived($route.name)
</script>

<nav class="nav">
  <a href="#/" class:active={current === 'home' || current === 'card'}>
    <span class="ico">✦</span>
    <span>Pakka</span>
  </a>
  <a href="#/kamera" class:active={current === 'camera'}>
    <span class="ico">◎</span>
    <span>Tunnista</span>
  </a>
</nav>
