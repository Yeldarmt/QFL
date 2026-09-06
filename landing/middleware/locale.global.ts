import { isLocale } from '~/i18n'

/**
 * Неизвестный языковой префикс — это 404, а не молчаливая казахская страница.
 *
 * Тихий откат к языку по умолчанию означал бы, что `/de/rules` отдаёт содержание с кодом 200:
 * такой адрес попадает в поиск и в ссылки, а страницы за ним не существует. Заодно это
 * предохранитель маршрутизации: если необязательный параметр когда-нибудь начнёт перехватывать
 * `/rules`, страница упадёт заметно, а не подменится главной.
 */
export default defineNuxtRouteMiddleware((to) => {
  const lang = to.params.lang

  if (lang === undefined || lang === '' || isLocale(lang)) return

  throw createError({ statusCode: 404, statusMessage: 'Page not found', fatal: true })
})
