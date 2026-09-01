"""Снимок клуба в цене игрока: на нём стоит лимит «не больше трёх из одного клуба» (§4.1).

Уже заведённые цены добивает справочник — другого снимка для них не существует. Обратная
миграция клуб не восстанавливает: удаление колонки и есть потеря снимка.
"""

import django.db.models.deletion
from django.db import migrations, models


def fill_club_from_catalog(apps, schema_editor):  # type: ignore[no-untyped-def]
    PlayerPrice = apps.get_model("fantasy", "PlayerPrice")
    Player = apps.get_model("catalog", "Player")
    teams = dict(Player.objects.values_list("pk", "team_id"))
    for price in PlayerPrice.objects.filter(club__isnull=True).iterator():
        price.club_id = teams.get(price.player_id)
        if price.club_id is not None:
            price.save(update_fields=["club"])


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0003_language_collations"),
        ("fantasy", "0007_points_entry_match"),
    ]

    operations = [
        migrations.AddField(
            model_name="playerprice",
            name="club",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="fantasy_prices",
                to="catalog.team",
            ),
        ),
        migrations.RunPython(fill_club_from_catalog, migrations.RunPython.noop),
    ]
