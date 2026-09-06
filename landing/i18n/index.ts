/**
 * Локализация лендинга: три языка, казахский по умолчанию (§3.1).
 *
 * Модуль `@nuxtjs/i18n` не подключён намеренно (решение 6 kickoff этапа 10): страниц три,
 * обращений к API нет вовсе (§6.1), а единственная интерактивность — переключатель языка.
 * Модуль принёс бы `vue-i18n` в рантайм-бандл ради этого переключателя, то есть вес прямо
 * против Lighthouse > 90 — метрики, которой неделя закрывается (§10 DoD).
 *
 * Полнота локалей проверяется типами, а не вниманием: казахский словарь задаёт форму
 * `Messages`, русский и английский обязаны ей соответствовать, и пропущенный ключ роняет
 * `vue-tsc` в CI. По той же причине ключи не склеиваются из строк — обращение идёт полем
 * (`m.rules.title`), как в `rule_labels.dart` приложения.
 */

import { kk } from './kk'
import { ru } from './ru'
import { en } from './en'

export const LOCALES = ['kk', 'ru', 'en'] as const

export type Locale = (typeof LOCALES)[number]

/** Казахский — язык по умолчанию, поэтому живёт в корне, без префикса (§3.1). */
export const DEFAULT_LOCALE: Locale = 'kk'

export const MESSAGES = { kk, ru, en }

/** Подпись языка в переключателе — на самом языке, а не на языке текущей страницы. */
export const LOCALE_LABELS: Record<Locale, string> = {
  kk: 'Қазақша',
  ru: 'Русский',
  en: 'English',
}

/**
 * Значение `hreflang` и атрибута `lang` у `<html>`.
 *
 * У казахского и русского регион указан, у английского — нет, и это не пропуск: `kk-KZ` и
 * `ru-KZ` описывают аудиторию внутри страны (§3.1), а английская версия адресована всем,
 * и `en-KZ` сузил бы её до Казахстана в глазах поисковой системы.
 */
export const LOCALE_TAGS: Record<Locale, string> = {
  kk: 'kk-KZ',
  ru: 'ru-KZ',
  en: 'en',
}

export function isLocale(value: unknown): value is Locale {
  return typeof value === 'string' && (LOCALES as readonly string[]).includes(value)
}

/**
 * Префикс маршрута → язык. Пустой префикс (корень сайта) — казахский.
 *
 * Отсутствующий необязательный параметр приходит из vue-router пустой строкой, а не
 * `undefined`, поэтому проверяются оба случая: иначе корень лендинга оказался бы без языка.
 */
export function toLocale(param: unknown): Locale {
  if (Array.isArray(param)) return toLocale(param[0])
  if (param === undefined || param === '') return DEFAULT_LOCALE
  return isLocale(param) ? param : DEFAULT_LOCALE
}

/** Адрес страницы `path` на языке `locale`: казахский без префикса, остальные с ним. */
export function localePath(locale: Locale, path: string): string {
  const normalized = path === '/' ? '' : path
  return locale === DEFAULT_LOCALE ? normalized || '/' : `/${locale}${normalized}`
}

/** Обратное к `localePath`: адрес страницы без языкового префикса. */
export function stripLocale(path: string): string {
  for (const locale of LOCALES) {
    if (locale === DEFAULT_LOCALE) continue
    if (path === `/${locale}`) return '/'
    if (path.startsWith(`/${locale}/`)) return path.slice(locale.length + 1)
  }
  return path || '/'
}
