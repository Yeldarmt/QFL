"""Сериализаторы фэнтези.

Правила те же, что у справочной части (`apps/catalog/serializers.py`): все три языка в
каждом ответе — иначе смена языка в офлайне покажет старые названия (§3.4), — и никаких
`get_*_display()`, только коды перечислений: подпись собирает клиент из ARB (§6.1).
"""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.models import Player, PlayerAvailability
from apps.catalog.serializers import PlayerShortSerializer, TeamShortSerializer
from apps.fantasy import series as series_selectors
from apps.fantasy.adjustments import ADJUSTMENT_CODE
from apps.fantasy.availability import Availability, Origin, injuries_supported
from apps.fantasy.battle import BattleRow, ClubMeeting, ClubSide, Outcome, RoundBattle
from apps.fantasy.emblem import EmblemColor, EmblemSymbol
from apps.fantasy.leagues import LeagueCard, phases_of
from apps.fantasy.models import (
    FantasyLeague,
    FantasyPhase,
    FantasyPointsEntry,
    FantasyRound,
    FantasySeries,
    FantasyTeam,
)
from apps.fantasy.price_list import PriceRow
from apps.fantasy.rounds import RoundSummary
from apps.fantasy.teams import MyTeam, RoundPoints, RoundSquad, SquadRow
from apps.fantasy.transfers import Chip, TransferOutcome, wildcard_available
from apps.matches.models import Match
from apps.matches.serializers import MatchListSerializer
from apps.standings.difficulty import DifficultyScale, scale_for
from apps.standings.serializers import PlayerSeasonStatsSerializer


class RoundFixtureSerializer(serializers.ModelSerializer[Match]):
    """Пара клубов в туре серии: кто дома, кто в гостях.

    Клубы — идентификаторами, а не вложенными объектами, и это решение о весе ответа
    (kickoff этапа 1 недели 10): справочник клубов клиент держит целиком и кеширует
    (`/api/v1/teams/`), а вложенный `TeamShortSerializer` весит в разы больше самой пары —
    в нём три языка, логотип и четыре цвета.
    """

    home = serializers.IntegerField(source="home_team_id", read_only=True)
    away = serializers.IntegerField(source="away_team_id", read_only=True)
    home_difficulty = serializers.SerializerMethodField()
    away_difficulty = serializers.SerializerMethodField()

    class Meta:
        model = Match
        # Идентификатор матча нужен не паре, а экрану матча: из карточки состава человек
        # идёт смотреть игру, и без него клиенту пришлось бы искать матч по двум клубам.
        fields = ("id", "home", "away", "home_difficulty", "away_difficulty")

    def get_home_difficulty(self, obj: Match) -> int | None:
        """Насколько тяжёл этот матч для ХОЗЯЕВ — то есть уровень гостя (FDR, §4.4).

        Поле у каждой стороны своё, потому что сложность — свойство не пары, а взгляда на
        неё: лидер, приехавший к аутсайдеру, видит лёгкий матч, аутсайдер в той же паре —
        тяжёлый. Сдвоенный тур своего признака не требует и здесь: клуб встречается в списке
        пар дважды, и у каждой пары своё число.
        """
        return self._scale().of(obj.away_team_id)

    def get_away_difficulty(self, obj: Match) -> int | None:
        """Насколько тяжёл этот матч для ГОСТЕЙ — то есть уровень хозяина."""
        return self._scale().of(obj.home_team_id)

    def _scale(self) -> DifficultyScale:
        """Шкала сезона, посчитанная туром-родителем.

        Пустая шкала — законное состояние, а не сбой настройки: пару сериализуют и там, где
        сложность никого не интересует, и платить за неё запросом в базу такой вызов не
        должен.
        """
        scale = self.context.get("difficulty")
        return scale if isinstance(scale, DifficultyScale) else DifficultyScale()


class FantasyRoundShortSerializer(serializers.ModelSerializer[FantasyRound]):
    """Тур серии там, где он вложен: номер, дедлайн, статус очков и пары клубов."""

    fixtures = serializers.SerializerMethodField()

    class Meta:
        model = FantasyRound
        fields = ("id", "round", "deadline_at", "status", "fixtures")

    @extend_schema_field(RoundFixtureSerializer(many=True))
    def get_fixtures(self, obj: FantasyRound) -> list[dict[str, Any]]:
        """Матчи тура парами клубов — то, из чего клиент собирает соперника игрока.

        Соперник — факт ТУРА, а не игрока (решение kickoff этапа 1 недели 10): в туре восемь
        матчей на шестнадцать клубов, а строк прайс-листа сотни, и поле на строке
        продублировало бы одни и те же восемь пар несколько сотен раз. Клиент соединяет пару
        с клубом, замороженным ценой серии (`SquadPlayer.club`, `PlayerPrice.club`).

        Сдвоенный тур отдаёт клуб дважды, пустой — не отдаёт вовсе: оба случая выражаются
        самим списком, и отдельного признака под них не заводится. `FantasyRoundMatch`
        заводился ровно под это.

        Порядок — по началу матча, и считается он здесь, а не выборкой: матчи приезжают
        предвыбранными (`series.with_fixtures`), а `obj.matches.order_by(...)` собрал бы
        НОВЫЙ запрос и прошёл мимо предвыборки — по одному походу в базу на тур. Порядок
        внутри предвыборки задавать тоже нечем: он принадлежит `Prefetch.queryset`, то есть
        селектору, а не этому месту. Матч без назначенного времени встаёт в конец — у
        источника такие есть (`Match.kickoff_at` допускает пустоту).
        """
        matches = sorted(
            (link.match for link in obj.matches.all()),
            key=lambda match: (match.kickoff_at is None, match.kickoff_at, match.pk),
        )
        context = {**self.context, "difficulty": self._difficulty_scale(obj)}
        return [dict(RoundFixtureSerializer(match, context=context).data) for match in matches]

    def _difficulty_scale(self, obj: FantasyRound) -> DifficultyScale:
        """Шкала сложности сезона — одна на весь ответ, а не на каждый тур.

        Кеш лежит в контексте, то есть живёт ровно один запрос: пороги правятся из админки, и
        переживи он запрос — администратор двигал бы границы, а приложение показывало бы
        старые цвета до перезапуска. Серия у туров ответа одна, поэтому ключ — её
        идентификатор: туров в серии восемь, и без кеша каждый сходил бы в базу за одной и
        той же таблицей.
        """
        cache: dict[int, DifficultyScale] = self.context.setdefault("difficulty_scales", {})
        scale = cache.get(obj.series_id)
        if scale is None:
            series = obj.series
            scale = scale_for(series.tournament_id, series.season)
            cache[obj.series_id] = scale
        return scale


class FantasyPhaseSerializer(serializers.ModelSerializer[FantasyPhase]):
    """Фаза рейтинга: имя и её края номерами туров.

    Номера, а не идентификаторы туров: подпись фазы в переключателе — это имя месяца, а
    подсказка под ним — «туры 23–26», то есть ровно те числа, которыми тур зовут везде.
    Идентификаторы клиенту не нужны ни для чего: фильтр таблицы берёт `id` самой фазы.
    """

    name = serializers.CharField(read_only=True)
    first_round = serializers.IntegerField(source="first_round.round", read_only=True)
    last_round = serializers.IntegerField(source="last_round.round", read_only=True)

    class Meta:
        model = FantasyPhase
        fields = ("id", "name", "name_kk", "name_ru", "name_en", "first_round", "last_round")


class FantasySeriesSerializer(serializers.ModelSerializer[FantasySeries]):
    """Серия целиком: витрина, обратный отсчёт и доступность Wildcard в одном ответе.

    Текущий тур вложен, а не вынесен отдельным запросом: обратный отсчёт до дедлайна нужен
    каждому экрану фэнтези (§8), и второй поход в сеть ради двух полей на слабой сети (§3.2)
    заметен.
    """

    name = serializers.CharField(read_only=True)
    current_round = serializers.SerializerMethodField()
    rounds = serializers.SerializerMethodField()
    phases = serializers.SerializerMethodField()
    wildcard_available = serializers.SerializerMethodField()
    injuries_supported = serializers.SerializerMethodField()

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
            "injuries_supported",
            "current_round",
            "rounds",
            "phases",
        )

    # Тип вычисляемого поля схема сама не выводит: без подсказки `current_round` попал бы в
    # контракт нетипизированным объектом, и Dart получил бы `dynamic` вместо модели тура.
    @extend_schema_field(FantasyRoundShortSerializer(allow_null=True))
    def get_current_round(self, obj: FantasySeries) -> dict[str, object] | None:
        """Ближайший тур, принимающий правки; `null`, если открытых туров не осталось."""
        fantasy_round = series_selectors.current_round(obj)
        if fantasy_round is None:
            return None
        return dict(FantasyRoundShortSerializer(fantasy_round, context=self.context).data)

    @extend_schema_field(FantasyRoundShortSerializer(many=True))
    def get_rounds(self, obj: FantasySeries) -> list[dict[str, object]]:
        """Все туры серии в порядке проведения — то, между чем переключается экран очков.

        Едет вместе с серией, а не своим эндпоинтом: туров в серии единицы, они не меняются
        внутри неё, и серия уже кешируется клиентом целиком. Вывести список на клиенте
        нельзя — между `start_round` и `end_round` есть номера, у которых тура серии нет, и
        лента строила бы чипы, ведущие на 404 (решение kickoff этапа 6 недели 6).
        """
        # Контекст передаётся детям явно: без него у каждого тура свой пустой контекст, а
        # вместе с ним — свой поход в базу за одной и той же шкалой сложности.
        return [
            dict(FantasyRoundShortSerializer(item, context=self.context).data)
            for item in series_selectors.rounds_of(obj)
        ]

    @extend_schema_field(FantasyPhaseSerializer(many=True))
    def get_phases(self, obj: FantasySeries) -> list[dict[str, object]]:
        """Начавшиеся фазы рейтинга — то, между чем переключается таблица лиги.

        Едет вместе с серией по той же причине, что и список туров: фаз единицы, внутри
        серии они почти не меняются, а серию клиент тянет всегда. Своей точкой это стоило бы
        второго запроса на каждом открытии таблицы.

        Не начавшиеся фазы сюда не попадают (`leagues.phases_of`): предложенная фаза без
        единого сыгранного тура открывалась бы таблицей из нулей.
        """
        return [
            dict(FantasyPhaseSerializer(item, context=self.context).data) for item in phases_of(obj)
        ]

    def get_wildcard_available(self, obj: FantasySeries) -> bool:
        """Даёт ли серия Wildcard (§4.1: длиннее восьми туров) — по числу созданных туров."""
        return wildcard_available(obj)

    def get_injuries_supported(self, obj: FantasySeries) -> bool:
        """Отдаёт ли активный источник травмы (§5.1) — этим читается пустая готовность игрока.

        Флаг живёт в серии, а не в строке прайс-листа, и это решение о форме контракта
        (kickoff этапа 5 недели 8): свойство это источника, а не игрока, а конверт вокруг
        голого массива прайс-листа был бы ломающим изменением, то есть `/api/v2` (§11) ради
        одного булева. Серию клиент тянет всегда — на ней уже висит `wildcard_available`.

        При `false` пустая `availability` означает «мы не знаем», при `true` — «сведений о
        травме нет». Разница стоит пользователю очков тура: источник КФФ травм не отдаёт
        вовсе, и его молчание, показанное как здоровье, поставило бы в состав игрока, о
        котором система не знает ничего.
        """
        return injuries_supported()


class AvailabilitySerializer(serializers.Serializer[Availability]):
    """Готовность игрока к ближайшему туру — и на чём она стоит.

    `origin` едет рядом со статусом, потому что «источник сообщил о травме», «система вывела
    дисквалификацию из протокола» и «администратор отметил вручную» — утверждения разной
    надёжности, и §4.3 требует показывать, на чём стоит то, что система говорит об игроке.

    `source_status` — значение источника, перекрытое ручной отметкой: оно хранится рядом с
    ручным, а не вместо него (решение kickoff этапа 4 недели 8), иначе разбор не мог бы
    показать, что именно администратор перекрыл.

    `status` и `origin` — перечисления контракта, а не строки: подпись каждому коду клиент
    берёт из ARB исчерпывающим `switch` по сгенерированному типу, и незнакомое значение
    обязано ломать сборку приложения, а не показываться пользователю прочерком. `source_status`
    остаётся строкой намеренно: он едет для разбора, витрина по нему не ветвится, а пустое
    значение («источник молчал») в набор не входит и завело бы в схеме третий набор из тех же
    статусов плюс пустая строка.

    Заметки (`manual_note` / `source_note`) в контракт НЕ идут. Это свободный текст
    администратора о здоровье названного человека, а прайс-лист открыт `AllowAny` — поле
    отдавало бы такие сведения любому анонимному клиенту. Витрина заметку и так не
    показывает (решение kickoff этапа 6 недели 8: текст одноязычен и в казахском интерфейсе
    приехал бы на языке ввода), так что публичным его делала только забытая строка
    сериализатора. Понадобится разбор с заметкой — ему нужен свой эндпоинт под правами
    администратора, а не поле в открытом прайс-листе.
    """

    status = serializers.ChoiceField(choices=PlayerAvailability.Status.choices, read_only=True)
    origin = serializers.ChoiceField(choices=Origin.choices, read_only=True)
    source_status = serializers.CharField(read_only=True)


class PlayerPriceSerializer(serializers.Serializer[PriceRow]):
    """Строка прайс-листа серии (§6.3): кого можно купить, за сколько и чего он стоит на поле.

    Позиция и клуб берутся из самой строки, а не из справочника игрока: серия замораживает
    оба (решение kickoff этапа 2), и именно по ним считаются схема состава и лимит «три из
    одного клуба». Покажи здесь `Player.position` — и клиент дублировал бы валидацию (§11)
    по одним правилам, а сервер отклонял бы состав по другим.

    **Пустое поле и ноль здесь значат разное.** `points`, `form`, `season_stats` и
    `availability` пусты, когда сказать нечего: игрок не выходил на поле, сезон ещё не
    сыгран, сведений о готовности не поступало. Ноль в очках означает «сыграл и ничего не
    заработал», а `availability: null` — «мы не знаем», а не «здоров»: отдаёт ли активный
    источник травмы вообще, видно по `injuries_supported` серии.
    """

    id = serializers.IntegerField(source="entry.id", read_only=True)
    player = PlayerShortSerializer(source="entry.player", read_only=True)
    club = TeamShortSerializer(source="entry.club", read_only=True, allow_null=True)
    price = serializers.DecimalField(
        source="entry.price", max_digits=4, decimal_places=1, read_only=True
    )
    # `ChoiceField`, а не `CharField`: позиция обязана остаться перечислением в схеме, иначе
    # сгенерированный Dart-клиент получил бы вместо `PositionEnum` голую строку.
    position = serializers.ChoiceField(
        source="entry.position", choices=Player.Position.choices, read_only=True
    )
    season_stats = PlayerSeasonStatsSerializer(read_only=True, allow_null=True)
    points = serializers.IntegerField(
        read_only=True,
        allow_null=True,
        help_text="Сумма очков за серию; null — на поле в серии не выходил.",
    )
    form = serializers.ListField(
        child=serializers.IntegerField(allow_null=True),
        read_only=True,
        help_text=(
            "Очки по последним турам серии, от раннего к позднему. Длина одинакова у всех "
            "игроков, иначе спарклайны не сравнить; null в позиции тура — не играл."
        ),
    )
    form_round_numbers = serializers.ListField(
        child=serializers.IntegerField(),
        read_only=True,
        help_text=(
            "Номера туров, к которым относятся числа `form`: индексы совпадают. Едут в "
            "строке, а не в серии, чтобы очки и их туры нельзя было склеить из разных "
            "снимков — клиент кеширует серию и прайс-лист порознь."
        ),
    )
    form_average = serializers.FloatField(
        read_only=True,
        allow_null=True,
        help_text=(
            "Среднее по сыгранным турам формы — число, по которому идёт сортировка `form`. "
            "Отдаётся готовым, чтобы клиентский порядок не разошёлся с серверным на округлении."
        ),
    )
    ownership = serializers.FloatField(
        read_only=True,
        allow_null=True,
        help_text=(
            "Доля команд серии, держащих игрока, в процентах; null — состав не собрал никто, "
            "и доля не определена."
        ),
    )
    availability = AvailabilitySerializer(read_only=True, allow_null=True)


class SquadPlayerSerializer(serializers.Serializer[SquadRow]):
    """Игрок в составе на тур: место, порядок автозамены, повязка и клуб серии.

    Клуб здесь не для подписи, а для формы: по нему карточка на поле красится в цвета клуба
    (§4.1, раскладка FPL). Он замороженный, серии — тот же, по которому проверен лимит «три из
    одного клуба», а не текущий из справочника (разбор — в докстроке `teams.SquadRow`).
    `null` законен: игрок, которого справочник оставил без клуба, выходит на поле нейтральным.
    """

    player = PlayerShortSerializer(source="entry.player", read_only=True)
    club = TeamShortSerializer(read_only=True, allow_null=True)
    is_starter = serializers.BooleanField(source="entry.is_starter", read_only=True)
    bench_order = serializers.IntegerField(
        source="entry.bench_order", read_only=True, allow_null=True
    )
    is_captain = serializers.BooleanField(source="entry.is_captain", read_only=True)
    is_vice_captain = serializers.BooleanField(source="entry.is_vice_captain", read_only=True)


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
    """Ссылка на команду: идентификатор, имя и эмблема. Тур смотрят и у соперника по лиге.

    Эмблема едет вместе с именем, потому что вместе с именем она и показывается: холст
    шеринга подписывает картинку командой, и у карточки состава эмблема была бы, а у
    карточки итога тура — нет, хотя рамка у них общая ровно ради узнаваемости
    (`share_card.dart`). Таблица лиги эти поля пока не рисует.
    """

    # Полями, а не автоматикой: выведенные из модели, они несли бы в схему ещё и пустую
    # строку (`blank=True`), и клиент получил бы вариант «эмблемы нет», которого у
    # заведённой команды не существует.
    emblem_symbol = serializers.ChoiceField(choices=EmblemSymbol.choices, read_only=True)
    emblem_color = serializers.ChoiceField(choices=EmblemColor.choices, read_only=True)

    class Meta:
        model = FantasyTeam
        fields = ("id", "name", "emblem_symbol", "emblem_color")


class TeamNameSerializer(serializers.ModelSerializer[FantasyTeam]):
    """Тело создания и переименования команды: только имя.

    Серия телом не спрашивается: команда заводится в той, в которую играют сейчас
    (`series.current_series`). Позволь выбирать серию запросом — и клиент получил бы право
    завести команду в черновой или уже завершённой.
    """

    class Meta:
        model = FantasyTeam
        fields = ("name",)


class TeamProfileSerializer(serializers.ModelSerializer[FantasyTeam]):
    """Тело правки команды: имя и эмблема, любое поле по отдельности.

    Отдельно от `TeamNameSerializer`, а не вместо него: создание команды остаётся именем
    (форма создания эмблемой не удлиняется, решение kickoff этапа 6 недели 9), и общее тело
    на два действия обещало бы выбор эмблемы там, где его нет.

    Набор значений приходит клиенту перечислением схемы — отсюда, из `choices` полей модели.
    """

    # Полями, а не автоматикой `ModelSerializer`: поле модели объявлено `blank=True` (пару
    # проставляет `FantasyTeam.save`), и выведенный из него сериализатор принимал бы пустую
    # строку — то есть давал бы клиенту стереть эмблему в никуда.
    emblem_symbol = serializers.ChoiceField(choices=EmblemSymbol.choices, required=False)
    emblem_color = serializers.ChoiceField(choices=EmblemColor.choices, required=False)

    class Meta:
        model = FantasyTeam
        fields = ("name", "emblem_symbol", "emblem_color")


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
    # Эмблема — двумя кодами, а не картинкой и не цветом: рисует её клиент, и слот цвета
    # он разрешает своей палитрой (разбор — `fantasy/emblem.py`).
    emblem_symbol = serializers.ChoiceField(
        source="team.emblem_symbol",
        choices=EmblemSymbol.choices,
        read_only=True,
        help_text="Символ эмблемы команды.",
    )
    emblem_color = serializers.ChoiceField(
        source="team.emblem_color",
        choices=EmblemColor.choices,
        read_only=True,
        help_text="Цвет эмблемы команды — слот палитры приложения, а не значение цвета.",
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


class RoundSummarySerializer(serializers.Serializer[RoundSummary]):
    """Сводка тура: среднее и максимум по серии рядом со своим итогом (§6.3).

    Тур здесь — номером, а не вложенным объектом, в отличие от расшифровки и «Моей команды».
    Вложенный тур везёт с собой дедлайн, статус и пары клубов всех восьми матчей, а сводку
    спрашивают ради трёх чисел на доме — и тур, о котором спросили, клиент к этому моменту
    уже знает: он назвал его номером в самом запросе.

    Пустые `average` и `highest` означают «итогов за тур не записано ни у кого», а не ноль:
    ноль на доме читался бы как «все сыграли и не набрали».
    """

    round = serializers.IntegerField(source="fantasy_round.round", read_only=True)
    average = serializers.IntegerField(
        read_only=True,
        allow_null=True,
        help_text="Среднее очков за тур, округлённое до целого.",
    )
    highest = serializers.IntegerField(read_only=True, allow_null=True)
    highest_team = TeamRefSerializer(read_only=True, allow_null=True)
    my_total = serializers.IntegerField(
        read_only=True,
        allow_null=True,
        help_text="Итог спрашивающего за этот тур. Пусто, если команды в серии нет.",
    )
    teams = serializers.IntegerField(
        read_only=True,
        help_text="Сколько команд вошло в выборку — тех, у кого за тур есть итог.",
    )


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


class ClubSideSerializer(serializers.Serializer[ClubSide]):
    """Сторона встречи клубов: клуб, его средний балл за тур и сколько человек его дали.

    Клуб — идентификатором, а не вложенным объектом, по тому же решению, что и в паре тура
    (`RoundFixtureSerializer`, kickoff этапа 1 недели 10): справочник клубов клиент держит
    целиком и кеширует, а вложенный `TeamShortSerializer` везёт три языка, логотип и четыре
    цвета — в таблице за серию это шестнадцать лишних копий одного и того же.
    """

    club = serializers.IntegerField(source="club.pk", read_only=True)
    average = serializers.IntegerField(
        read_only=True,
        allow_null=True,
        help_text="Средний балл болельщиков клуба за тур, округлённый до целого. "
        "Пусто — за клуб в туре не играл никто.",
    )
    fans = serializers.IntegerField(
        read_only=True, help_text="Сколько болельщиков клуба сыграли в туре."
    )


class ClubMeetingSerializer(serializers.Serializer[ClubMeeting]):
    """Встреча двух клубов в туре.

    `match` едет с парой, потому что с экрана битвы человек идёт смотреть саму игру: это тот
    же матч календаря, и искать его клиенту по двум клубам не из чего.
    """

    match = serializers.IntegerField(source="match.pk", read_only=True)
    home = ClubSideSerializer(read_only=True)
    away = ClubSideSerializer(read_only=True)
    outcome = serializers.ChoiceField(choices=Outcome.choices, read_only=True)


class RoundClubBattleSerializer(serializers.Serializer[RoundBattle]):
    """Встречи клубов в туре — верх экрана битвы (неделя 12).

    Тур номером, а не вложенным объектом: его пары клиент уже получил вместе с серией, и
    второй их копии экран не просил (та же граница, что у `RoundSummarySerializer`).
    """

    round = serializers.IntegerField(source="fantasy_round.round", read_only=True)
    my_club = serializers.SerializerMethodField()
    threshold = serializers.IntegerField(
        read_only=True,
        help_text="Сколько сыгравших болельщиков нужно клубу, чтобы встреча состоялась.",
    )
    meetings = ClubMeetingSerializer(many=True, read_only=True)

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_my_club(self, obj: RoundBattle) -> int | None:
        """Клуб спрашивающего в ЭТОМ туре; `null` — болельщиком себя не объявил.

        Идентификатором, как и клубы встреч: экран находит по нему свою пару в списке.
        """
        return obj.my_club.pk if obj.my_club is not None else None


class ClubBattleRowSerializer(serializers.Serializer[BattleRow]):
    """Строка таблицы битвы за серию: место, сыграно, В/Н/П, очки.

    Очки — 3-1-0, как в настоящей таблице КПЛ, и подписи к столбцам клиент берёт из ARB:
    сервер отдаёт числа, а не заголовки (§3.1 — интерфейс переводится, данные нет).
    """

    club = serializers.IntegerField(source="club.pk", read_only=True)
    place = serializers.IntegerField(read_only=True)
    played = serializers.IntegerField(
        read_only=True, help_text="Состоявшихся встреч; несостоявшиеся по порогу не в счёт."
    )
    won = serializers.IntegerField(read_only=True)
    drawn = serializers.IntegerField(read_only=True)
    lost = serializers.IntegerField(read_only=True)
    points = serializers.IntegerField(read_only=True)
    average_total = serializers.IntegerField(
        read_only=True,
        help_text="Сумма средних баллов клуба по состоявшимся встречам — разряд после очков.",
    )
