"""Инструменты разработчика: аудит источника и сборка фикстур.

Не рантайм-код приложения. Запускаются модулем из корня backend, чтобы импорты
рантайма (`apps.providers.kff.*`) работали без правки `sys.path`:

    docker compose exec -T -w /app web python -m scripts.probe_source /ru/matches/932
"""
