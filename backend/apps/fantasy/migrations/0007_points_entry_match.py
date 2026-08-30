"""Матч входит в ключ начисления: в двойном туре игрок выходит на поле дважды.

§6.2 задал уникальность начисления как `(team, round, player, event, rule_code)`, молча
предполагая, что клуб играет в туре один раз. Решение этапа 1 разрешает обратное —
перенесённый матч привязывается к туру серии явно, — и в двойном туре второе «вышел на
поле» упиралось в это ограничение: пересчёт падал `IntegrityError`, а вместе с ним
останавливался `recalculate_active_rounds`, идущий по турам циклом.

Существующие начисления удаляются, а не заполняются задним числом: восстановить, из какого
матча пришла строка, по самой строке нельзя, а таблица производная — пересчёт собирает её
заново из событий и составов (§4.3, «результат — функция от данных»). Итоги в
`FantasyRoundScore` остаются прежними до ближайшего пересчёта, то есть до пяти минут.
"""

from django.db import migrations, models
import django.db.models.deletion


def drop_entries(apps, schema_editor):
    """Очистить производную таблицу перед добавлением обязательного поля."""
    apps.get_model("fantasy", "FantasyPointsEntry").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ("fantasy", "0006_alter_fantasyteam_free_transfers"),
        ("matches", "0003_match_is_free_entry_match_ticket_url"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="fantasypointsentry",
            name="fantasypointsentry_unique_award",
        ),
        migrations.RunPython(drop_entries, migrations.RunPython.noop),
        migrations.AddField(
            model_name="fantasypointsentry",
            name="match",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="fantasy_points",
                to="matches.match",
            ),
            preserve_default=False,
        ),
        migrations.AddConstraint(
            model_name="fantasypointsentry",
            constraint=models.UniqueConstraint(
                fields=("team", "round", "player", "match", "event", "rule_code"),
                name="fantasypointsentry_unique_award",
                nulls_distinct=False,
            ),
        ),
    ]
