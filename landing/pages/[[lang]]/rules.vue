<script setup lang="ts">
const { m } = useLocale()

usePageHead({
  title: () => m.value.rules.metaTitle,
  description: () => m.value.rules.metaDescription,
})
</script>

<template>
  <div class="container">
    <section class="hero">
      <h1>{{ m.rules.title }}</h1>
      <p class="hero__lead">{{ m.rules.lead }}</p>
      <p class="notice">{{ m.rules.liveNote }}</p>
    </section>

    <section class="section prose">
      <h2>{{ m.rules.squadTitle }}</h2>
      <ul class="rule-list">
        <li v-for="(item, key) in m.rules.squad" :key="key">{{ item }}</li>
      </ul>

      <h2>{{ m.rules.deadlineTitle }}</h2>
      <ul class="rule-list">
        <li v-for="(item, key) in m.rules.deadline" :key="key">{{ item }}</li>
      </ul>
    </section>

    <section class="section prose">
      <h2>{{ m.rules.chipsTitle }}</h2>
      <p>{{ m.rules.chipsLead }}</p>
      <ul class="rule-list">
        <li v-for="(item, key) in m.rules.chips" :key="key">{{ item }}</li>
      </ul>
    </section>

    <section class="section">
      <h2>{{ m.rules.scoringTitle }}</h2>
      <ScoringTable />
      <div class="prose">
        <p v-for="(note, key) in m.rules.scoringNotes" :key="key">{{ note }}</p>
      </div>
    </section>

    <section class="section prose">
      <h2>{{ m.rules.dataTitle }}</h2>
      <p>{{ m.rules.dataLead }}</p>
      <ul class="rule-list">
        <li v-for="(item, key) in m.rules.data" :key="key">{{ item }}</li>
      </ul>
    </section>
  </div>
</template>
