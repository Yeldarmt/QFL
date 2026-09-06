<script setup lang="ts">
import { LOCALES, LOCALE_LABELS, LOCALE_TAGS, localePath, stripLocale } from '~/i18n'

const route = useRoute()
const { m } = useLocale()

/** Переключатель ведёт на ТУ ЖЕ страницу на другом языке, а не на главную: человек,
 *  открывший правила по ссылке, не должен терять место, переключив язык (§3.1). */
const basePath = computed(() => stripLocale(route.path))
</script>

<template>
  <div class="locale-switch" role="group" :aria-label="m.nav.languageLabel">
    <NuxtLink
      v-for="item in LOCALES"
      :key="item"
      :to="localePath(item, basePath)"
      :lang="LOCALE_TAGS[item]"
      :hreflang="LOCALE_TAGS[item]"
      aria-current-value="true"
    >
      {{ LOCALE_LABELS[item] }}
    </NuxtLink>
  </div>
</template>
