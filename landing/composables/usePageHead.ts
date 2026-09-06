import { LOCALES, LOCALE_TAGS, localePath, stripLocale } from '~/i18n'

interface PageHeadOptions {
  /** Геттеры, а не строки: при смене языка маршрут меняет только параметр, и компонент
   *  страницы переиспользуется — вычисленный один раз заголовок остался бы на прежнем языке. */
  title: () => string
  description: () => string
}

/**
 * Заголовок, описание и языковые связи страницы.
 *
 * Абсолютный адрес берётся из `NUXT_PUBLIC_SITE_URL`. Домена у проекта пока нет (R6), поэтому
 * переменная по умолчанию пуста — и тогда `canonical`, `og:url` и `hreflang` не выводятся
 * ВОВСЕ, а не выводятся относительными. Причина не в оформлении: относительный `canonical`
 * для поисковой системы невалиден, и Lighthouse снимает за него сразу два пункта SEO
 * (замерено: 85 против 100) — то есть неверная разметка стоила бы недельного DoD
 * «Lighthouse > 90». Отсутствие ссылок не стоит ничего: сайта по имени пока и нет.
 *
 * Когда домен появится (неделя 8), сборка получает `NUXT_PUBLIC_SITE_URL`, и все три вида
 * ссылок встают на место сами — правкой окружения, а не разметки девяти страниц
 * (решение 1 kickoff этапа 10).
 */
export function usePageHead(options: PageHeadOptions) {
  const route = useRoute()
  const { locale } = useLocale()
  const siteUrl = useRuntimeConfig().public.siteUrl.replace(/\/$/, '')

  const basePath = computed(() => stripLocale(route.path))
  const canonical = computed(() => `${siteUrl}${localePath(locale.value, basePath.value)}`)

  const alternates = [
    ...LOCALES.map((item) => ({
      rel: 'alternate',
      hreflang: LOCALE_TAGS[item],
      href: computed(() => `${siteUrl}${localePath(item, basePath.value)}`),
    })),
    { rel: 'alternate', hreflang: 'x-default', href: computed(() => `${siteUrl}${basePath.value}`) },
  ]

  useHead({
    htmlAttrs: { lang: computed(() => LOCALE_TAGS[locale.value]) },
    title: computed(options.title),
    meta: [
      { name: 'description', content: computed(options.description) },
      { property: 'og:title', content: computed(options.title) },
      { property: 'og:description', content: computed(options.description) },
      { property: 'og:type', content: 'website' },
      { property: 'og:locale', content: computed(() => LOCALE_TAGS[locale.value].replace('-', '_')) },
      ...(siteUrl ? [{ property: 'og:url', content: canonical }] : []),
    ],
    link: siteUrl ? [{ rel: 'canonical', href: canonical }, ...alternates] : [],
  })
}
