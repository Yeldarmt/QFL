<script setup lang="ts">
const { m } = useLocale()

usePageHead({
  title: () => m.value.privacy.metaTitle,
  description: () => m.value.privacy.metaDescription,
})

/**
 * Дата последней правки документа. Одна на все три языка и в словари не попадает: перевод
 * меняет подпись «Обновлено», а не дату.
 *
 * Формат — ISO 8601, без `Intl`: он одинаково читается на трёх языках, а главное — не зависит
 * от того, совпадают ли таблицы ICU у Node, который собирает страницу, и у браузера, который
 * её оживляет. Расхождение между ними дало бы несовпадение разметки при гидратации, то есть
 * ошибку в консоли на ровном месте.
 */
const UPDATED_AT = '2026-09-06'
</script>

<template>
  <div class="container">
    <section class="hero">
      <h1>{{ m.privacy.title }}</h1>
      <p class="updated">
        {{ m.privacy.updatedLabel }}:
        <time :datetime="UPDATED_AT">{{ UPDATED_AT }}</time>
      </p>
      <p class="notice">
        <strong>{{ m.privacy.draftTitle }}</strong>
        {{ m.privacy.draftBody }}
      </p>
    </section>

    <section class="section prose">
      <h2>{{ m.privacy.guestTitle }}</h2>
      <p>{{ m.privacy.guestBody }}</p>

      <h2>{{ m.privacy.accountTitle }}</h2>
      <p>{{ m.privacy.accountBody }}</p>

      <h2>{{ m.privacy.fantasyTitle }}</h2>
      <p>{{ m.privacy.fantasyBody }}</p>

      <h2>{{ m.privacy.whereTitle }}</h2>
      <p>{{ m.privacy.whereBody }}</p>

      <h2>{{ m.privacy.outsideTitle }}</h2>
      <ul class="rule-list">
        <li v-for="(item, key) in m.privacy.outside" :key="key">{{ item }}</li>
      </ul>

      <h2>{{ m.privacy.notCollectedTitle }}</h2>
      <p>{{ m.privacy.notCollectedBody }}</p>

      <h2>{{ m.privacy.deletionTitle }}</h2>
      <p>{{ m.privacy.deletionBody }}</p>

      <h2>{{ m.privacy.contactTitle }}</h2>
      <p>{{ m.privacy.contactBody }}</p>
    </section>
  </div>
</template>
