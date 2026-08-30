from django.apps.registry import Apps
from django.db import migrations, models
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
import django.db.models.deletion


def fill_series_from_round(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    """Проставить серию уже привязанным матчам — из их тура.

    Привязки заводятся в админке с этапа 1, и до этой миграции серия у строки не хранилась.
    Разового default здесь быть не может: чужая серия в строке означала бы матч, посчитанный
    не тому туру, — ровно та ошибка, от которой ограничение ниже и защищает.
    """
    FantasyRoundMatch = apps.get_model("fantasy", "FantasyRoundMatch")
    for link in FantasyRoundMatch.objects.select_related("round"):
        link.series_id = link.round.series_id
        link.save(update_fields=["series"])


class Migration(migrations.Migration):
    dependencies = [
        ("fantasy", "0003_fantasypointsentry_is_voided"),
    ]

    operations = [
        # Старое ограничение снимается первым: новое носит то же имя, потому что защищает
        # то же самое — матч не должен приносить очки дважды в одной серии. Пара
        # «тур + матч» этого не ловила: один матч в двух турах серии проходил её насквозь.
        migrations.RemoveConstraint(
            model_name="fantasyroundmatch",
            name="fantasyroundmatch_unique_match",
        ),
        migrations.AddField(
            model_name="fantasyroundmatch",
            name="series",
            field=models.ForeignKey(
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="round_matches",
                to="fantasy.fantasyseries",
            ),
        ),
        migrations.RunPython(fill_series_from_round, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="fantasyroundmatch",
            name="series",
            field=models.ForeignKey(
                editable=False,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="round_matches",
                to="fantasy.fantasyseries",
            ),
        ),
        migrations.AddConstraint(
            model_name="fantasyroundmatch",
            constraint=models.UniqueConstraint(
                fields=("series", "match"), name="fantasyroundmatch_unique_match"
            ),
        ),
    ]
