"""Сериализаторы фэнтези.

Правила те же, что у справочной части (`apps/catalog/serializers.py`): все три языка в
каждом ответе — иначе смена языка в офлайне покажет старые названия (§3.4), — и никаких
`get_*_display()`, только коды перечислений: подпись собирает клиент из ARB (§6.1).
"""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.serializers import PlayerShortSerializer, TeamShortSerializer
from apps.fantasy import series as series_selectors
from apps.fantasy.adjustments import ADJUSTMENT_CODE
from apps.fantasy.leagues import LeagueCard
from apps.fantasy.models import (
    FantasyLeague,
    FantasyPointsEntry,
    FantasyRound,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    PlayerPrice,
)
from apps.fantasy.teams import MyTeam, RoundPoints, RoundSquad
from apps.fantasy.transfers import Chip, TransferOutcome, wildcard_available
from apps.matches.serializers import MatchListSerializer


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
    rounds = serializers.SerializerMethodField()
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
            "rounds",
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

    @extend_schema_field(FantasyRoundShortSerializer(many=True))
    def get_rounds(self, obj: FantasySeries) -> list[dict[str, object]]:
        """Все туры серии в порядке проведения — то, между чем переключается экран очков.

        Едет вместе с серией, а не своим эндпоинтом: туров в серии единицы, они не меняются
        внутри неё, и серия уже кешируется клиентом целиком. Вывести список на клиенте
        нельзя — между `start_round` и `end_round` есть номера, у которых тура серии нет, и
        лента строила бы чипы, ведущие на 404 (решение kickoff этапа 6 недели 6).
        """
        return [
            dict(FantasyRoundShortSerializer(item).data) for item in series_selectors.rounds_of(obj)
        ]

    def get_wildcard_available(self, obj: FantasySeries) -> bool:
        """Даёт ли серия Wildcard (§4.1: длиннее восьми туров) — по числу созданных туров."""
        return wildcard_available(obj)


class PlayerPriceSerializer(serializers.ModelSerializer[PlayerPrice]):
    """Строка прайс-листа серии (§6.3): кого можно купить, за сколько и на какую линию.

    Позиция и клуб берутся из самой строки, а не из справочника игрока: серия замораживает
    оба (решение kickoff этапа 2), и именно по ним считаются схема состава и лимит «три из
    одного клуба». Покажи здесь `Player.position` — и клиент дублировал бы валидацию (§11)
    по одним правилам, а сервер отклонял бы состав по другим.

    Очков в строке нет намеренно (решение kickoff этапа 4): они хранятся построчно НА
    КОМАНДУ, и у игрока, которого не держит никто, начислений нет вовсе — пустое поле
    читалось бы как честный ноль.
    """

    player = PlayerShortSerializer(read_only=True)
    club = TeamShortSerializer(read_only=True, allow_null=True)

    class Meta:
        model = PlayerPrice
        fields = ("id", "player", "club", "price", "position")


class SquadPlayerSerializer(serializers.ModelSerializer[FantasySquad]):
    """Игрок в составе на тур: место, порядок автозамены, повязка."""

    player = PlayerShortSerializer(read_only=True)

    class Meta:
        model = FantasySquad
        fields = ("player", "is_starter", "bench_order", "is_captain", "is_vice_captain")


class SquadSerializer(serializers.Serializer[RoundSquad]):
    """Состав тура вместе с признаком «на этот тур состав ещё не выставляли»."""

    rows = SquadPlayerSerializer(many=True, read_only=True)
    is_inherited = serializers.BooleanField(
        read_only=True,
        help_text="Состав показан из прошлого тура: этот тур его унаследует, если не править.",
    )


class SquadWriteSerializer(serializers.Serializer[dict[str, Any]]):
    """Тело правки состава (§6.3).

    Длины закреплены здесь, хотя те же числа проверяет `lineup.set_squad`. Дублирование
    осознанное и разное по смыслу: сериализатор описывает ФОРМУ запроса в контракте, из
    которой генерируется Dart-клиент, а движок держит ПРАВИЛО игры — его зовут и админка, и
    задачи, и команды управления. Совпадение чисел охраняется тестом, а не договорённостью.

    Идентификатора команды в теле нет и быть не может: команда берётся от токена (инвариант
    входа 1). Лишний ключ DRF отбрасывает молча — это и есть критерий приёмки «чужой
    `team_id` не действует».
    """

    starters = serializers.ListField(child=serializers.IntegerField(), min_length=11, max_length=11)
    bench = serializers.ListField(child=serializers.IntegerField(), min_length=4, max_length=4)
    captain = serializers.IntegerField()
    vice_captain = serializers.IntegerField()


class TransferOutcomeSerializer(serializers.Serializer[TransferOutcome]):
    """Что вышло из правки состава: сколько трансферов, чего они стоили, что осталось.

    Готовым числом из движка (`transfers.price_transfers`), а не пересчётом на клиенте:
    цена трансфера зависит от накопления по всей серии и от сыгранного Wildcard, и вторая
    формула разошлась бы с первой в первом же спорном туре.
    """

    transfers = serializers.IntegerField(read_only=True)
    cost = serializers.IntegerField(read_only=True)
    free_left = serializers.IntegerField(read_only=True)


class TeamRefSerializer(serializers.ModelSerializer[FantasyTeam]):
    """Ссылка на команду: идентификатор и имя. Тур смотрят и у соперника по лиге."""

    class Meta:
        model = FantasyTeam
        fields = ("id", "name")


class TeamNameSerializer(serializers.ModelSerializer[FantasyTeam]):
    """Тело создания и переименования команды: только имя.

    Серия телом не спрашивается: команда заводится в той, в которую играют сейчас
    (`series.current_series`). Позволь выбирать серию запросом — и клиент получил бы право
    завести команду в черновой или уже завершённой.
    """

    class Meta:
        model = FantasyTeam
        fields = ("name",)


class MyTeamSerializer(serializers.Serializer[MyTeam]):
    """Моя команда: всё, из чего собирается экран «Моя команда» (§8), одним ответом.

    Бюджет, остаток бесплатных трансферов и обратный отсчёт §8 требует держать на виду
    всегда — то есть каждый из них иначе стал бы отдельным запросом на слабой сети (§3.2).

    Тур здесь — открытый тур серии, тот же, что отдаёт витрина: правится всегда он.
    Завершённые туры смотрят расшифровкой очков, которая спрашивает свой тур явным номером.
    """

    id = serializers.IntegerField(source="team.pk", read_only=True)
    name = serializers.CharField(source="team.name", read_only=True)
    series = serializers.IntegerField(source="team.series_id", read_only=True)
    # Из `MyTeam`, а не из `team.budget_left`: у команды без состава хранимый остаток —
    # ноль «ещё не считали», и показать его значило бы объявить новому игроку, что денег
    # у него нет. Разбор — в докстроке `teams.MyTeam`.
    budget_left = serializers.DecimalField(max_digits=6, decimal_places=1, read_only=True)
    chips_used = serializers.DictField(
        source="team.chips_used",
        child=serializers.IntegerField(),
        read_only=True,
        help_text="Фишка серии → тур, в котором она сыграна.",
    )
    round = FantasyRoundShortSerializer(source="fantasy_round", read_only=True, allow_null=True)
    squad = SquadSerializer(read_only=True, allow_null=True)
    free_transfers = serializers.IntegerField(
        read_only=True,
        allow_null=True,
        help_text="Бесплатных трансферов на входе в открытый тур; null — открытых туров нет.",
    )
    transfer_baseline = serializers.ListField(
        child=serializers.IntegerField(),
        read_only=True,
        allow_null=True,
        help_text=(
            "Набор игроков, против которого считается дифф трансферов открытого тура. "
            "Пустой список — сравнивать не с чем, состав собирается впервые; "
            "null — открытых туров нет. Разбор — в докстроке `teams.MyTeam`."
        ),
    )
    chip = serializers.ChoiceField(
        choices=Chip.choices, read_only=True, allow_null=True, help_text="Фишка открытого тура."
    )


class SquadUpdatedSerializer(serializers.Serializer[dict[str, Any]]):
    """Ответ на правку состава: цена трансферов и остаток бюджета."""

    transfers = TransferOutcomeSerializer(read_only=True)
    budget_left = serializers.DecimalField(max_digits=6, decimal_places=1, read_only=True)


class ChipSerializer(serializers.Serializer[dict[str, str]]):
    """Тело включения фишки (§4.1). Снятие — `DELETE` того же пути, без тела."""

    chip = serializers.ChoiceField(choices=Chip.choices)


class PointsEntrySerializer(serializers.ModelSerializer[FantasyPointsEntry]):
    """Одно начисление: правило, игрок, матч, отменённость (§4.3).

    `rule_code` — машинный код, а не подпись: текст правила клиент берёт из ARB (§6.1), и
    русская строка в ответе означала бы русский интерфейс в казахском приложении.

    Матч — идентификатором: сами матчи едут списком рядом, каждый по разу.
    """

    player = PlayerShortSerializer(read_only=True)

    class Meta:
        model = FantasyPointsEntry
        fields = ("id", "player", "match", "event", "rule_code", "points", "is_voided")


class PointsAdjustmentSerializer(serializers.Serializer[dict[str, Any]]):
    """Ручная корректировка очков в расшифровке тура (§4.3).

    Показывается пользователю, а не прячется в итоге, по той же причине, по которой §4.3
    вообще требует расшифровки: сумма видимых строк обязана сходиться с итогом. Молчаливая
    разница выглядела бы багом движка ровно в тот момент, когда движок как раз поправили.

    `code`, а не `rule_code`: правилом начисления корректировка не является, в `ScoringRules`
    её нет, и искать её там не нужно. Подпись клиент берёт из ARB по этому коду.

    Комментария администратора здесь нет намеренно — он написан по-русски и остаётся
    внутренним (решение kickoff этапа 6).
    """

    code = serializers.CharField(read_only=True)
    points = serializers.IntegerField(read_only=True)


class SubstitutionSerializer(serializers.Serializer[dict[str, int]]):
    """Одна автозамена тура (§4.1): кто не вышел на поле и кто занял его место.

    Поля названы `player_out`/`player_in`, а не `out`/`in`: из контракта генерируется
    Dart-клиент, а `in` в Dart — зарезервированное слово.
    """

    player_out = serializers.IntegerField(read_only=True)
    player_in = serializers.IntegerField(read_only=True)


class ReckoningSerializer(serializers.Serializer[dict[str, Any]]):
    """Расклад зачёта тура: как из начислений получился итог (§4.3).

    Отдаётся потому, что вывести его на клиенте нельзя. Начисления приходят всем пятнадцати
    игрокам, а в итог идут очки одиннадцати, и какие это одиннадцать — решают автозамены по
    схеме, подмена капитана вице-капитаном и фишка тура. Это правила игры, и §11 держит их
    на сервере: клиент, повторивший `lineup.effective_squad` на Dart, стал бы вторым
    источником истины и разошёлся бы с первым на ближайшей правке (решение kickoff этапа 6).

    Без него расшифровка недостижима в главном своём критерии — сумма показанных строк
    обязана сходиться с итогом тура до очка (§10, метрика доверия).
    """

    counted = serializers.ListField(child=serializers.IntegerField(), read_only=True)
    captain = serializers.IntegerField(
        read_only=True,
        allow_null=True,
        help_text="Чьи очки удвоились по факту: им мог оказаться вице-капитан. "
        "Пусто, если на поле не вышел ни один из двоих.",
    )
    captain_multiplier = serializers.IntegerField(
        read_only=True,
        help_text="×2 обычно, ×3 с тройным капитаном, ×1 если удваивать было некого.",
    )
    substitutions = SubstitutionSerializer(many=True, read_only=True)


class RoundPointsSerializer(serializers.Serializer[RoundPoints]):
    """Расшифровка очков команды за тур (§6.3).

    Итог тура (`points`, `transfer_cost`, `adjustment`, `total`, `rank`) приходит из
    `FantasyRoundScore` и может отсутствовать: строки нет, пока тур не пересчитывали ни разу.
    `null` здесь честнее нуля — «ещё не считали» и «набрал ноль» для пользователя разные вещи.
    """

    round = FantasyRoundShortSerializer(source="fantasy_round", read_only=True)
    team = TeamRefSerializer(read_only=True)
    squad = SquadSerializer(read_only=True)
    entries = PointsEntrySerializer(many=True, read_only=True)
    matches = MatchListSerializer(many=True, read_only=True)
    chip = serializers.ChoiceField(choices=Chip.choices, read_only=True, allow_null=True)
    points = serializers.SerializerMethodField()
    transfer_cost = serializers.SerializerMethodField()
    adjustment = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()
    rank = serializers.SerializerMethodField()
    reckoning = serializers.SerializerMethodField()

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_points(self, obj: RoundPoints) -> int | None:
        return obj.score.points if obj.score else None

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_transfer_cost(self, obj: RoundPoints) -> int | None:
        return obj.score.transfer_cost if obj.score else None

    @extend_schema_field(PointsAdjustmentSerializer(allow_null=True))
    def get_adjustment(self, obj: RoundPoints) -> dict[str, Any] | None:
        """Строка ручной корректировки — или `null`, если очки никто не правил.

        Корректировок за тур может быть несколько (спор разбирают по частям); пользователю
        едет их сумма, история правок остаётся администратору. Отменённые сюда не попадают
        вовсе — иначе строка спорила бы с итогом, который к ним уже вернулся.
        """
        if obj.score is None or obj.score.adjustment == 0:
            return None
        return {"code": ADJUSTMENT_CODE, "points": obj.score.adjustment}

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_total(self, obj: RoundPoints) -> int | None:
        return obj.score.total if obj.score else None

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_rank(self, obj: RoundPoints) -> int | None:
        """Место команды за этот тур в общей таблице серии (пишет его пересчёт)."""
        return obj.score.rank if obj.score else None

    @extend_schema_field(ReckoningSerializer(allow_null=True))
    def get_reckoning(self, obj: RoundPoints) -> dict[str, Any] | None:
        """Расклад зачёта — или `null`, если тур не считали ни разу.

        `null` здесь по той же причине, что и у `points`: пустой расклад означал бы «в зачёт
        не пошёл никто», а это другое утверждение, чем «зачёт ещё не считали».
        """
        if obj.score is None:
            return None
        return {
            "counted": obj.score.counted_ids,
            "captain": obj.score.captain_id,
            "captain_multiplier": obj.score.captain_multiplier,
            "substitutions": obj.score.substitutions,
        }


class LeagueSerializer(serializers.Serializer[LeagueCard]):
    """Лига в списке «Мои лиги» (§6.3).

    Имя приходит ТОЛЬКО у мини-лиги, и это не экономия полей. Подпись общей и клубной лиги —
    строка интерфейса, а строки интерфейса живут в ARB и переводятся (§3.1: казахский по
    умолчанию); отдай их сервер — в казахском интерфейсе появилось бы русское «Общая лига»,
    которое неоткуда перевести. Клиент собирает подпись сам: по `kind` — из локалей, по
    `club` — из названий клуба, которые в ответе уже на трёх языках.

    Код приглашения виден каждому участнику, а не только владельцу: приглашать друзей в
    мини-лигу — то, ради чего она заведена (§2.1, главный механизм роста), и право звать
    только у создателя означало бы, что лига перестаёт расти, как только он закрыл экран.
    """

    id = serializers.IntegerField(source="league.pk", read_only=True)
    kind = serializers.ChoiceField(
        choices=FantasyLeague.Kind.choices, source="league.kind", read_only=True
    )
    name = serializers.SerializerMethodField()
    club = TeamShortSerializer(source="league.team", read_only=True, allow_null=True)
    invite_code = serializers.SerializerMethodField()
    members_count = serializers.IntegerField(source="members", read_only=True)
    my_place = serializers.IntegerField(
        source="place",
        read_only=True,
        help_text="Место команды в этой лиге по сумме очков за серию.",
    )

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_name(self, obj: LeagueCard) -> str | None:
        """Имя, данное человеком. У общей и клубной лиги его нет — подпись собирает клиент.

        Пусто здесь ровно тогда, когда пусто в базе: имя есть только у мини-лиги, и за этим
        следит констрейнт `fantasyleague_mini_fields_only`. Проверка вида лиги в этом месте
        была бы вторым, независимым от базы, ответом на тот же вопрос.
        """
        return obj.league.name or None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_invite_code(self, obj: LeagueCard) -> str | None:
        """Код приглашения мини-лиги; у общей и клубной вступать по коду не во что."""
        if obj.league.kind != FantasyLeague.Kind.MINI:
            return None
        return obj.league.invite_code


class LeagueCreateSerializer(serializers.Serializer[dict[str, str]]):
    """Тело создания мини-лиги: только имя.

    Серия телом не спрашивается по той же причине, что и при создании команды: лига
    заводится в той серии, в которую играют сейчас, иначе клиент получил бы право завести
    её в черновой или завершённой.
    """

    name = serializers.CharField(max_length=64, trim_whitespace=True)


class LeagueJoinSerializer(serializers.Serializer[dict[str, str]]):
    """Тело вступления: код приглашения.

    Длина не проверяется полем: код набирают руками, и «не тот код» и «код не той длины» —
    для человека одно и то же состояние, а разные ответы на них подсказывали бы перебору,
    какой длины код искать.
    """

    code = serializers.CharField(max_length=32, trim_whitespace=True)


class LeagueStandingSerializer(serializers.Serializer[FantasyTeam]):
    """Строка таблицы лиги (§4.4): место, изменение за тур, очки за тур, всего.

    Строка — это команда с посчитанными в запросе полями, поэтому `source="*"`: ссылка на
    команду собирается из той же строки, а не отдельным объектом.
    """

    team = TeamRefSerializer(source="*", read_only=True)
    place = serializers.IntegerField(read_only=True)
    place_change = serializers.SerializerMethodField()
    round_points = serializers.IntegerField(
        read_only=True, help_text="Очки за последний тур серии, по которому есть итоги."
    )
    total = serializers.IntegerField(read_only=True, help_text="Очки за всю серию.")

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_place_change(self, obj: FantasyTeam) -> int | None:
        """На сколько мест поднялась команда за тур; `null` — предыдущего тура ещё не было.

        Положительное число означает подъём: место с меньшим номером лучше, поэтому
        разность берётся от прошлого места к нынешнему, а не наоборот. Ноль здесь пришлось
        бы читать как «не менялось», а это не то же самое, что «менять было не с чем».
        """
        # Оба поля посчитаны запросом (`leagues.standings`), поэтому статически модели не
        # принадлежат: `previous_place` намеренно приходит как `NULL`, когда предыдущего
        # тура с итогами нет.
        previous: int | None = obj.previous_place  # type: ignore[attr-defined]
        if previous is None:
            return None
        return previous - int(obj.place)  # type: ignore[attr-defined]
