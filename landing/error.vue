<script setup lang="ts">
import type { NuxtError } from '#app'

/**
 * Своя страница ошибки вместо стандартной Nuxt-овой: та тянет собственные стили и шрифты
 * ради экрана, который на статическом сайте показывается только по неизвестному адресу.
 *
 * Язык здесь взять неоткуда — адрес неизвестен, а значит неизвестен и его префикс, — поэтому
 * страница молчит о содержании и просто возвращает на главную (казахскую, §3.1).
 */
const props = defineProps<{ error: NuxtError }>()

// Без заголовка вкладка осталась бы безымянной: страница ошибки не проходит через
// `usePageHead`, которому нужен язык маршрута.
useHead({ title: `${props.error.statusCode} — QFL Fantasy`, htmlAttrs: { lang: 'kk-KZ' } })
</script>

<template>
  <div class="container hero">
    <h1>{{ error.statusCode }}</h1>
    <p class="hero__note">
      <NuxtLink to="/">QFL Fantasy</NuxtLink>
    </p>
  </div>
</template>
