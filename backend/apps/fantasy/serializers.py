"""Сериализаторы фэнтези.

Правила те же, что у справочной части (`apps/catalog/serializers.py`): все три языка в
каждом ответе — иначе смена языка в офлайне покажет старые названия (§3.4), — и никаких
`get_*_display()`, только коды перечислений: подпись собирает клиент из ARB (§6.1).
"""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.fantasy import series as series_selectors
from apps.fantasy.models import FantasyRound, FantasySeries
from apps.fantasy.transfers import wildcard_available


class FantasyRoundShortSerializer(serializers.ModelSerializer[FantasyRound]):
    """Тур серии там, где он вложен: номер, дедлайн, статус очков."""

    class Meta:
        model = FantasyRound
        fields = ("id", "round", "deadline_at", "status")


class FantasySeriesSerializer(serializers.ModelSerializer[FantasySeries]):
    """Серия целиком: витрина, обратный отсчёт и доступность Wildcard в одном ответе.

    Текущий тур вложен, а не вынесен отдельным запросом: обратный отсчёт до дедлайна нужен
    каждому экрану фэнтези (§8), и второй поход в сеть ради двух полей на слабой сети (§3.2)
    заметен.
    """

    name = serializers.CharField(read_only=True)
    current_round = serializers.SerializerMethodField()
    wildcard_available = serializers.SerializerMethodField()

    class Meta:
        model = FantasySeries
        fields = (
            "id",
            "name",
            "name_kk",
            "name_ru",
            "name_en",
            "season",
            "start_round",
            "end_round",
            "budget",
            "status",
            "wildcard_available",
            "current_round",
        )

    # Тип вычисляемого поля схема сама не выводит: без подсказки `current_round` попал бы в
    # контракт нетипизированным объектом, и Dart получил бы `dynamic` вместо модели тура.
    @extend_schema_field(FantasyRoundShortSerializer(allow_null=True))
    def get_current_round(self, obj: FantasySeries) -> dict[str, object] | None:
        """Ближайший тур, принимающий правки; `null`, если открытых туров не осталось."""
        fantasy_round = series_selectors.current_round(obj)
        if fantasy_round is None:
            return None
        return dict(FantasyRoundShortSerializer(fantasy_round).data)

    def get_wildcard_available(self, obj: FantasySeries) -> bool:
        """Даёт ли серия Wildcard (§4.1: длиннее восьми туров) — по числу созданных туров."""
        return wildcard_available(obj)
