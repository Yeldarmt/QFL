# Dead code — QFL-W7, этап 10 «Nuxt-лендинг на трёх языках»

База сравнения: `c569f3c` → рабочее дерево (включая untracked в `landing/`).

## Область просмотра
- `landing/app.vue`, `landing/error.vue`, `landing/nuxt.config.ts` (изменены)
- `landing/README.md`, `landing/package.json` (изменены — проверены на хвосты стартера)
- `landing/i18n/{index,scoring,kk,ru,en}.ts` (новые) — все экспорты и все ключи трёх словарей
- `landing/composables/{useLocale,usePageHead}.ts`, `landing/middleware/locale.global.ts` (новые)
- `landing/components/{SiteHeader,SiteFooter,LocaleSwitch,ScoringTable}.vue` (новые)
- `landing/pages/[[lang]]/{index,rules,privacy}.vue` (новые)
- `landing/assets/styles/main.css` — все классы против всех шаблонов
- `landing/public/{favicon.ico,robots.txt,screens/*.webp}`
- Стартер Nuxt: старый `app.vue` дёргал `<NuxtWelcome />` — проверено, что это компонент из пакета `nuxt` (`node_modules/nuxt/dist/app/components/welcome.vue`), не локальный файл, значит убрать вызов — не осиротить файл в репо.

`.nuxt/`, `.output/` — в `.gitignore`, вне дифа задачи, не проверялись.

## Находки

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | Ключ локали `site.tagline` | `landing/i18n/kk.ts:12`, `landing/i18n/ru.ts:12`, `landing/i18n/en.ts:10` | Определён во всех трёх словарях этой задачи, но ни один шаблон/composable его не читает — используются только `site.name` (`SiteHeader.vue`) и `site.description` (через `m.value.site.description` в `usePageHead` на главной) | `grep -rn "tagline"` по всему монорепо (не только `landing/`, исключая `node_modules`/`.nuxt`/`.output`) — 3 совпадения, все определения, ни одного чтения; проверены оба способа обращения к словарю в кодовой базе (`m.xxx` и `m.value.xxx`) — оба не содержат `tagline` | Высокая — удалить |

Итог: **1 удалить / 0 под вопросом**.

## Под вопросом
Нет пунктов — по всем найденным кандидатам подтверждение доведено до конца.

## Осознанно оставлено (выглядит мёртвым, но живое)
- **`landing/public/favicon.ico`, `landing/public/robots.txt`** — не тронуты этой задачей (существуют с коммита `4c21787`, заложившего монорепо); `favicon.ico` подключается неявной конвенцией Nuxt (`public/` → корень раздачи), явной ссылки в коде нет и не требуется. Пре-существующие, не в объёме этого чекера.
- **`landing/i18n/scoring.ts`: `ScoringRow` (тип), `SCORING_ROWS`, `formatPoints`** — используются в `components/ScoringTable.vue`. Проверено импортом `import { SCORING_ROWS, formatPoints } from '~/i18n/scoring'`.
- **`landing/i18n/index.ts`: все 8 экспортов** (`LOCALES`, `Locale`, `DEFAULT_LOCALE`, `MESSAGES`, `LOCALE_LABELS`, `LOCALE_TAGS`, `isLocale`, `toLocale`, `localePath`, `stripLocale`) — каждый читается минимум одним потребителем (`useLocale.ts`, `usePageHead.ts`, `LocaleSwitch.vue`, `middleware/locale.global.ts`). Проверено грепом по имени каждого экспорта.
- **`ru.ts`/`en.ts` объявлены типом `Messages = typeof kk`** — избыточное свойство сверх ключей `kk` дало бы ошибку компилятора (object-literal excess-property check), поэтому асимметрия ключей структурно исключена; подсчёт строк вида `key:` в трёх файлах совпал (127/127/127).
- **Все CSS-классы `assets/styles/main.css`** — каждый найден хотя бы в одном шаблоне (`container`, `hero*`, `site-header*`, `site-nav`, `locale-switch`, `section*`, `grid`, `card`, `notice`, `prose`, `rule-list`, `table-scroll`, `scoring-table`, `screens*`, `teaser`, `button`, `site-footer*`, `updated`, `skip-link`). Атрибутные селекторы `[aria-current='page']`/`[aria-current='true']` держатся на автоматическом поведении `NuxtLink`, а не на мёртвой разметке.
- **4 файла `public/screens/*.webp`** (`squad`, `points`, `matches`, `standings`) — все подставляются в `pages/[[lang]]/index.vue` через `:src="`/screens/${screen.file}.webp`"` по массиву `screens`; вычисляемый путь, но список файлов и массив совпадают 1:1.
- **`landing/error.vue`** — не импортируется нигде явно (конвенция Nuxt: файл на корневом уровне подхватывается фреймворком автоматически как страница ошибки), не мёртвый код.
