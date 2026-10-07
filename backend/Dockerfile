FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# `postgresql-client-16` — из репозитория PGDG, а не штатного apt: бэкапы (`apps/backups`)
# зовут `pg_dump`/`pg_restore`, и их мажор обязан совпадать с сервером (`postgres:16`). Штатный
# клиент trixie — 17: его `pg_dump` пишет в дамп `SET transaction_timeout`, которого сервер 16
# не знает, и восстановление падает на первой же строке. Кодовое имя дистрибутива берётся из
# `/etc/os-release`, чтобы смена базового образа не оставила репозиторий от чужого релиза.
# Ключ качает Python образа, а не curl: curl понадобился бы ради одной загрузки и остался бы в
# рантайме лишним сетевым инструментом (deps-audit этапа 3).
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libpq-dev gettext ca-certificates \
    && install -d /usr/share/postgresql-common/pgdg \
    && python -c "import urllib.request; urllib.request.urlretrieve(\
'https://www.postgresql.org/media/keys/ACCC4CF8.asc', \
'/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc')" \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] \
https://apt.postgresql.org/pub/repos/apt $(. /etc/os-release && echo "$VERSION_CODENAME")-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update && apt-get install -y --no-install-recommends postgresql-client-16 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements/ requirements/
ARG REQUIREMENTS=requirements/dev.txt
RUN pip install -r ${REQUIREMENTS}

COPY . .

EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
