import { MESSAGES, localePath, toLocale, type Locale } from '~/i18n'

/**
 * Язык текущей страницы, её словарь и построитель ссылок.
 *
 * Словарь отдаётся объектом, а не функцией `t('rules.title')`: обращение полем проверяет
 * компилятор, а склеенный из строк ключ не проверяет никто — та же причина, по которой
 * `rule_labels.dart` в приложении разбирает коды явным `switch`, а не `'rule_$code'`.
 */
export function useLocale() {
  const route = useRoute()
  const locale = computed<Locale>(() => toLocale(route.params.lang))
  const m = computed(() => MESSAGES[locale.value])

  /** Адрес страницы `path` на языке текущей страницы. */
  const path = (target: string) => localePath(locale.value, target)

  return { locale, m, path }
}
