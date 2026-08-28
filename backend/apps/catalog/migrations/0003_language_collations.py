"""Коллации для сортировки названий по языкам.

Порядок сортировки в Postgres зависит от локали базы, и без явной коллации он разный в
разных окружениях: локальная база сортировала по байтам (казахские Қ, Ө, Ұ уезжали в
конец алфавита), CI — иначе. Для приложения с казахским по умолчанию это значит, что
список клубов выглядит случайно упорядоченным — ровно то, от чего сортировка по языку
и вводилась. Поймано шагом CI на неделе 2.
"""

from django.contrib.postgres.operations import CreateCollation
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_team_logo_url")]

    operations = [
        CreateCollation("qfl_kk", provider="icu", locale="kk-KZ"),
        CreateCollation("qfl_ru", provider="icu", locale="ru-RU"),
        CreateCollation("qfl_en", provider="icu", locale="en-US"),
    ]
