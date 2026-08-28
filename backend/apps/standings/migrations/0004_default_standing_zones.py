"""Дефолтные цветовые зоны КПЛ сезона-2026.

**Данные скопированы буквально, а не импортированы из кода команды `setup_standing_zones`.**
Миграция — снимок состояния на момент коммита: если завтра поправить константу в команде,
уже применённая миграция не должна незаметно менять поведение на чистой базе.

На пустой базе турнира ещё нет, поэтому здесь зоны создаются только для установок, где
справочник уже загружен. Свежая установка получает зоны из `setup_standing_zones`, которую
вызывает `seed_mock` (и `make zones` вручную).
"""

from django.db import migrations

# Снимок на 2026-08-28. Актуальный список — в apps/standings/management/commands/
# setup_standing_zones.py; расхождение между ними нормально и намеренно.
ZONES = (
    ("champion", "Чемпион", "Чемпион", "Champion", "#0B7A3B", 1, 1),
    (
        "champions_league",
        "Чемпиондар лигасы",
        "Лига чемпионов",
        "Champions League",
        "#1B7F5A",
        2,
        2,
    ),
    (
        "conference_league",
        "Конференция лигасы",
        "Лига конференций",
        "Conference League",
        "#2E6DB4",
        3,
        4,
    ),
    ("relegation", "Түсу аймағы", "Зона вылета", "Relegation", "#B23A3A", 15, 16),
)


def create_zones(apps, schema_editor):
    Tournament = apps.get_model("catalog", "Tournament")
    StandingZone = apps.get_model("standings", "StandingZone")

    tournament = Tournament.objects.filter(slug="premier-league").first()
    if tournament is None:
        return

    for code, name_kk, name_ru, name_en, color, first, last in ZONES:
        StandingZone.objects.update_or_create(
            tournament=tournament,
            season=2026,
            code=code,
            defaults={
                "name_kk": name_kk,
                "name_ru": name_ru,
                "name_en": name_en,
                "color": color,
                "position_from": first,
                "position_to": last,
            },
        )


def drop_zones(apps, schema_editor):
    StandingZone = apps.get_model("standings", "StandingZone")
    StandingZone.objects.filter(season=2026).delete()


class Migration(migrations.Migration):
    dependencies = [("standings", "0003_standingzone"), ("catalog", "0002_team_logo_url")]

    operations = [migrations.RunPython(create_zones, drop_zones)]
