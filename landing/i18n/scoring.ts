/**
 * Таблица начисления очков — числа стартового набора серии (§4.2).
 *
 * Числа лежат здесь ОДИН раз и в локали не попадают: перевод меняет подписи, а не
 * коэффициенты, и три копии одной таблицы разошлись бы первой же правкой.
 *
 * Источник правды по числам — `ScoringRules` в базе, который администратор правит без
 * релиза (§4.2, §11), а лендинг статический и к API не обращается (§6.1). Значит таблица
 * ниже — снимок стартового набора (`backend/apps/fantasy/management/commands/
 * setup_scoring_rules.py`, `DEFAULT_RULES`), и страница правил говорит об этом прямо:
 * действующий набор серии виден в приложении. Решение 4 kickoff этапа 10.
 *
 * Сейвов и отражённых пенальти в наборе нет намеренно — источник не отдал ни одного сейва
 * ни в одном из 172 матчей сезона-2026, поэтому правило не введено, а потеря вратаря
 * компенсирована ценой сухого матча (6 вместо 4). Это объясняется на странице отдельно.
 */

/** Ключ строки совпадает с кодом правила на бэкенде и с ключом подписи в локали. */
export interface ScoringRow {
  key: 'appearance' | 'played60' | 'goal' | 'assist' | 'cleanSheet' | 'goalsConceded'
    | 'penaltyMissed' | 'yellowCard' | 'secondYellow' | 'redCard' | 'ownGoal'
  gk: number
  def: number
  mid: number
  fwd: number
}

export const SCORING_ROWS: readonly ScoringRow[] = [
  { key: 'appearance', gk: 1, def: 1, mid: 1, fwd: 1 },
  { key: 'played60', gk: 2, def: 2, mid: 2, fwd: 2 },
  { key: 'goal', gk: 6, def: 6, mid: 5, fwd: 4 },
  { key: 'assist', gk: 3, def: 3, mid: 3, fwd: 3 },
  { key: 'cleanSheet', gk: 6, def: 4, mid: 1, fwd: 0 },
  { key: 'goalsConceded', gk: -1, def: -1, mid: 0, fwd: 0 },
  { key: 'penaltyMissed', gk: -2, def: -2, mid: -2, fwd: -2 },
  { key: 'yellowCard', gk: -1, def: -1, mid: -1, fwd: -1 },
  { key: 'secondYellow', gk: -3, def: -3, mid: -3, fwd: -3 },
  { key: 'redCard', gk: -3, def: -3, mid: -3, fwd: -3 },
  { key: 'ownGoal', gk: -2, def: -2, mid: -2, fwd: -2 },
]

/**
 * Знак минуса — типографский (U+2212), а не дефис: в таблице чисел дефис читается как
 * перенос и на узких экранах прилипает к предыдущей колонке.
 */
export function formatPoints(value: number): string {
  return value < 0 ? `−${Math.abs(value)}` : String(value)
}
