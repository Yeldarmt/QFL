<script setup lang="ts">
import { SCORING_ROWS, formatPoints } from '~/i18n/scoring'

const { m } = useLocale()
</script>

<template>
  <div class="table-scroll">
    <table class="scoring-table">
      <caption>{{ m.rules.scoringLegend }}</caption>
      <thead>
        <tr>
          <th scope="col">{{ m.rules.scoringColumns.event }}</th>
          <th scope="col">{{ m.rules.scoringColumns.gk }}</th>
          <th scope="col">{{ m.rules.scoringColumns.def }}</th>
          <th scope="col">{{ m.rules.scoringColumns.mid }}</th>
          <th scope="col">{{ m.rules.scoringColumns.fwd }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in SCORING_ROWS" :key="row.key">
          <th scope="row">{{ m.rules.scoringLabels[row.key] }}</th>
          <td>{{ formatPoints(row.gk) }}</td>
          <td>{{ formatPoints(row.def) }}</td>
          <td>{{ formatPoints(row.mid) }}</td>
          <td>{{ formatPoints(row.fwd) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
