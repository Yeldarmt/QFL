<script setup lang="ts">
const { m, path } = useLocale()
</script>

<template>
  <footer class="site-footer">
    <div class="container site-footer__inner">
      <div>
        <p>{{ m.footer.rights }}</p>
        <p>{{ m.footer.note }}</p>
      </div>
      <div class="site-footer__links">
        <NuxtLink :to="path('/rules')">{{ m.nav.rules }}</NuxtLink>
        <NuxtLink :to="path('/privacy')">{{ m.nav.privacy }}</NuxtLink>
      </div>
    </div>
  </footer>
</template>
