<script setup lang="ts">
const { m } = useLocale()
</script>

<template>
  <div>
    <NuxtRouteAnnouncer />
    <a class="skip-link" href="#content">{{ m.nav.skipToContent }}</a>
    <SiteHeader />
    <main id="content">
      <NuxtPage />
    </main>
    <SiteFooter />
  </div>
</template>
