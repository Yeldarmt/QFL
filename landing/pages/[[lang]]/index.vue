<script setup lang="ts">
const { m, path } = useLocale()

usePageHead({
  title: () => m.value.home.metaTitle,
  description: () => m.value.site.description,
})

/**
 * Снимки экранов приложения. Сняты на казахской локали с ВЫКЛЮЧЕННЫМ рубильником
 * `club_logos_enabled`: включённый положил бы логотипы клубов в репозиторий картинкой,
 * что §11 запрещает прямым текстом, — на снимках монограммы (решение 5 kickoff этапа 10).
 *
 * Размеры заданы явно: без них браузер не знает высоты до загрузки, и страница прыгает —
 * это CLS, то есть прямо метрика Lighthouse, которой закрывается неделя (§10 DoD).
 */
const screens = [
  { key: 'squad', file: 'squad' },
  { key: 'points', file: 'points' },
  { key: 'matches', file: 'matches' },
  { key: 'standings', file: 'standings' },
] as const

// Собственный размер файлов: 520×1125 — примерно вдвое больше того, на котором они
// показываются в сетке. Отдавать исходные 780×1688 значило бы грузить втрое больше пикселей,
// чем нужно, и Lighthouse снимает за это отдельным пунктом.
const SCREEN_WIDTH = 520
const SCREEN_HEIGHT = 1125
</script>

<template>
  <div>
    <section class="container hero">
      <h1>{{ m.home.heroTitle }}</h1>
      <p class="hero__lead">{{ m.home.heroLead }}</p>
      <p class="hero__note">{{ m.home.heroNote }}</p>
    </section>

    <section class="container section">
      <h2>{{ m.home.featuresTitle }}</h2>
      <div class="grid">
        <article v-for="(feature, key) in m.home.features" :key="key" class="card">
          <h3>{{ feature.title }}</h3>
          <p>{{ feature.body }}</p>
        </article>
      </div>
    </section>

    <section class="container section">
      <h2>{{ m.home.screensTitle }}</h2>
      <p class="section__lead">{{ m.home.screensNote }}</p>
      <div class="screens">
        <figure v-for="screen in screens" :key="screen.key">
          <img
            :src="`/screens/${screen.file}.webp`"
            :alt="m.home.screens[screen.key]"
            :width="SCREEN_WIDTH"
            :height="SCREEN_HEIGHT"
            loading="lazy"
            decoding="async"
          >
          <figcaption>{{ m.home.screens[screen.key] }}</figcaption>
        </figure>
      </div>
    </section>

    <section class="container section">
      <div class="teaser">
        <div>
          <h2>{{ m.home.rulesTeaserTitle }}</h2>
          <p>{{ m.home.rulesTeaserBody }}</p>
        </div>
        <NuxtLink class="button" :to="path('/rules')">{{ m.home.rulesTeaserAction }}</NuxtLink>
      </div>
    </section>
  </div>
</template>
