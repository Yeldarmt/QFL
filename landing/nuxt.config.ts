// https://nuxt.com/docs/api/configuration/nuxt-config
export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: true },

  css: ['~/assets/styles/main.css'],

  runtimeConfig: {
    public: {
      // Адрес сайта для canonical и hreflang. Домена у проекта пока нет (R6), поэтому
      // переменная пуста и ссылки остаются относительными; когда домен появится, его
      // задаёт `NUXT_PUBLIC_SITE_URL` при сборке — правкой окружения, а не разметки.
      siteUrl: '',
    },
  },

  nitro: {
    prerender: {
      // Девять адресов: три страницы × три языка. Перечислены явно, а не только обходом
      // ссылок: опечатка в ссылке иначе просто убрала бы страницу из сборки молча.
      routes: [
        '/', '/rules', '/privacy',
        '/ru', '/ru/rules', '/ru/privacy',
        '/en', '/en/rules', '/en/privacy',
      ],
      crawlLinks: true,
      failOnError: true,
    },
  },
})
