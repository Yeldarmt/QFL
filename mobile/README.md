# mobile — Flutter-приложение QFL

Скелет создаётся на неделе 3 (тикет `QFL-W3`), чтобы не тянуть ~3 ГБ SDK раньше нужного:

```bash
brew install --cask flutter
flutter create --org kz.qfl --platforms=ios,android --project-name qfl mobile
```

Стек по ТЗ §6.1: Riverpod (+ `riverpod_generator`), Dio + Retrofit с клиентом,
**сгенерированным из OpenAPI** (`make gen-api`), `freezed` + `json_serializable`,
Drift (офлайн-кеш), `go_router` (диплинки), `firebase_messaging`, ARB-локализация kk/ru/en.

Первая же задача недели 3 — проверка рендера казахских глифов (ә, ғ, қ, ң, ө, ұ, ү, һ, і)
на iOS и Android: системный шрифт может их не покрыть, шрифт подключается явно.
