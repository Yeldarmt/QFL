<script setup lang="ts">
const { m, path } = useLocale()
</script>

<template>
  <header class="site-header">
    <div class="container site-header__inner">
      <NuxtLink class="site-header__brand" :to="path('/')">
        <span class="site-header__mark" aria-hidden="true">Q</span>
        <span>{{ m.site.name }}</span>
      </NuxtLink>

      <nav class="site-nav" :aria-label="m.nav.sections">
        <NuxtLink :to="path('/')">{{ m.nav.home }}</NuxtLink>
        <NuxtLink :to="path('/rules')">{{ m.nav.rules }}</NuxtLink>
        <NuxtLink :to="path('/privacy')">{{ m.nav.privacy }}</NuxtLink>
      </nav>

      <LocaleSwitch />
    </div>
  </header>
</template>
