"""Вьюхи фэнтези. Бизнес-логики здесь нет (§11) — выборка, сериализация и коды ответов.

Разрешения выписаны на каждом классе явно, включая те, где они совпадают с глобальным
дефолтом. Дефолт API — `AllowAny` (справочная часть обязана работать без аккаунта, §4.5), и
на путях фэнтези молчаливое наследование читалось бы как забытый `IsAuthenticated`: это
названо главным риском карты фичи (R8) — не падение, а тихая отдача чужого состава.
"""

from typing import Any

from django.db.models import QuerySet
from django.db.models.functions import Collate
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status, views
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.catalog.models import Player
from apps.fantasy import battle as battle_services
from apps.fantasy import leagues as league_services
from apps.fantasy import price_list
from apps.fantasy import rounds as round_services
from apps.fantasy import series as series_selectors
from apps.fantasy import teams as team_services
from apps.fantasy.lineup import set_squad
from apps.fantasy.models import (
    FantasyLeague,
    FantasyPhase,
    FantasyRound,
    FantasySeries,
    FantasyTeam,
    PlayerPrice,
    RoundLockedError,
)
from apps.fantasy.serializers import (
    ChipSerializer,
    ClubBattleRowSerializer,
    FantasySeriesSerializer,
    LeagueCreateSerializer,
    LeagueJoinSerializer,
    LeagueSerializer,
    LeagueStandingSerializer,
    MyTeamSerializer,
    PlayerPriceSerializer,
    RoundClubBattleSerializer,
    RoundPointsSerializer,
    RoundSummarySerializer,
    SquadUpdatedSerializer,
    SquadWriteSerializer,
    TeamNameSerializer,
    TeamProfileSerializer,
)
from apps.fantasy.transfers import cancel_chip, play_chip
from apps.models_base import NAME_COLLATIONS, localized_name_field
from config.exceptions import API_ERROR
from config.pagination import StandingsLimitOffsetPagination
from config.query_params import choice_param, decimal_param, int_param

# Порядки прайс-листа. Цена и фамилия сортируются в SQL (фамилия — коллацией по языку
# запроса), очки, форма и владение — в `price_list`: владение приходит словарём из `GROUP BY`
# по всей серии, а формы как числа в базе нет вовсе (решение kickoff этапа 5 недели 8).
# Перечисление собирается из обеих половин, чтобы добавленный порядок нельзя было завести в
# одной и забыть в другой.
PRICE_LIST_SORTS = ("price", "-price", "name", *price_list.SORTS)


def active_series() -> FantasySeries:
    """Серия, в которую играют сейчас, или отказ 404 для всего дерева `/fantasy/`.

    Один ответ на весь модуль: серию спрашивают витрина, прайс-лист и каждый путь команды,
    и разойдись формулировки — клиент разбирал бы «серии ещё нет» по-разному в зависимости
    от того, какой экран открыт первым.

    404, а не 200 с пустым телом: «серия ещё не началась» — состояние, которое клиент уже
    умеет отличать от «бэкенд не ответил» (`ApiNotFound` в
    `mobile/lib/core/api/api_exception.dart`), а пустой объект пришлось бы разбирать вручную
    на каждом экране.

    Исключением, а не собранным здесь телом ответа: форму конверта знает один
    `config/exceptions.py`, и вторая её копия во вьюхе разъехалась бы с первой при первой же
    правке контракта.
    """
    series = series_selectors.current_series()
    if series is None:
        raise NotFound("Активной серии сейчас нет.", code="series_not_started")
    return series


def own_team(request: Request) -> FantasyTeam:
    """Команда пользователя в текущей серии.

    Единственный способ добраться до команды на путях `/my-team/`: владение выводится из
    токена, а не из тела или пути (инвариант входа 1). Идентификатора команды в этих путях
    нет вовсе, поэтому подставить чужой нечем.
    """
    team = team_services.team_of(request.user, active_series())  # type: ignore[arg-type]
    if team is None:
        raise NotFound(
            "У вас ещё нет команды в этой серии.",
            code="team_not_found",
        )
    return team


def open_round(team: FantasyTeam) -> FantasyRound:
    """Тур, который сейчас принимает правки, или отказ с кодом заморозки.

    `round_locked` — тот же код, которым отвечает движок на правку закрытого тура: для
    клиента «дедлайн прошёл» и «открытых туров не осталось» — одно состояние экрана, и
    второй код заставил бы его держать вторую ветку ради той же подписи.
    """
    fantasy_round = series_selectors.current_round(team.series)
    if fantasy_round is None:
        raise RoundLockedError("В серии не осталось туров, принимающих правки.")
    return fantasy_round


class SeriesCurrentView(views.APIView):
    """Серия, в которую играют сейчас (§6.3)."""

    # Докстрока класса уезжает в описание пути контракта целиком, поэтому обоснование —
    # комментарием: публичным эндпоинт сделан по §4.5 (аккаунт спрашивается на входе в
    # фэнтези, а правила серии, бюджет и дедлайн — витрина, которую смотрят до регистрации).
    permission_classes = (AllowAny,)

    @extend_schema(
        responses={
            200: FantasySeriesSerializer,
            404: API_ERROR,
        }
    )
    def get(self, request: Request) -> Response:
        return Response(FantasySeriesSerializer(active_series()).data)


@extend_schema(
    parameters=[
        OpenApiParameter(
            "position", str, description="Позиция в серии", enum=Player.Position.values
        ),
        OpenApiParameter("team", int, description="Клуб, замороженный серией"),
        OpenApiParameter("max_price", float, description="Цена не выше указанной"),
        OpenApiParameter(
            "sort",
            str,
            description=(
                "Порядок: по цене, по фамилии на языке запроса, по очкам за серию, по форме "
                "или по владению. Игроки, у которых поля порядка нет, идут в хвост в обе "
                "стороны: пустое поле — не «худшее» значение, а отсутствие сведений."
            ),
            enum=list(PRICE_LIST_SORTS),
        ),
    ],
    responses={200: PlayerPriceSerializer(many=True), 400: API_ERROR, 404: API_ERROR},
)
class PlayerPriceListView(views.APIView):
    """Прайс-лист серии: кого можно купить и за сколько (§6.3)."""

    # Докстрока класса уезжает в описание пути контракта целиком, поэтому обоснования —
    # комментарием. Публичный эндпоинт по §4.5, по той же причине, что и витрина серии:
    # цены — часть правил, которые смотрят до регистрации.
    #
    # Строка витрины — не строка таблицы: `price_list.PriceRow` собирает цену с сезонной
    # статистикой, очками, формой, владением и готовностью, поэтому вьюха не наследует
    # `ListAPIView` — модельного списка здесь больше нет.
    #
    # Прайс-лист отдаётся целиком, вопреки общему правилу курсорной пагинации (§6.3). Курсор
    # требует ОДНОГО устойчивого порядка, а здесь порядок выбирает клиент: выданный по цене
    # курсор в сортировке по имени не значит ничего, а сортировка по имени вообще идёт
    # выражением с коллацией, по которому курсор не строится. Список ограничен прайс-листом
    # серии — сотни строк, заведённых администратором вручную, — и экран выбора игрока (§8)
    # фильтрует по нему на клиенте. Тот же приём и по той же причине применён к списку
    # клубов (`catalog/views.py`).
    permission_classes = (AllowAny,)

    def get(self, request: Request) -> Response:
        # Без докстроки намеренно: она уехала бы в описание пути контракта вместо докстроки
        # класса. Строки собирает сервис (§11) — вьюхе остаются параметры и сериализация.
        series = active_series()
        sort = choice_param(request.query_params, "sort", PRICE_LIST_SORTS)
        rows = price_list.rows(series, list(self._prices(series, sort)), sort=sort)
        # `many=True` подменяет класс на `ListSerializer` в рантайме, но заглушки типов DRF
        # этого не описывают.
        return Response(PlayerPriceSerializer(rows, many=True).data)  # type: ignore[arg-type]

    def _prices(self, series: FantasySeries, sort: str | None) -> QuerySet[PlayerPrice]:
        params = self.request.query_params
        queryset = PlayerPrice.objects.filter(series=series).select_related(
            "player", "player__team", "club"
        )
        if position := choice_param(params, "position", Player.Position.values):
            queryset = queryset.filter(position=position)
        if (club := int_param(params, "team")) is not None:
            queryset = queryset.filter(club_id=club)
        if (max_price := decimal_param(params, "max_price")) is not None:
            queryset = queryset.filter(price__lte=max_price)
        return queryset.order_by(*self._ordering(sort))

    @staticmethod
    def _ordering(sort: str | None) -> tuple[Any, ...]:
        """Порядок выборки. `pk` в хвосте всегда: без него равные цены идут как попало.

        Имя сортируется по ФАМИЛИИ, хотя подписан игрок полным именем: `name_kk` пуст у
        большинства (docs/data-audit.md §6), и сортировка по нему сложила бы список в один
        безымянный ком. Коллация берётся по языку запроса — иначе Қ, Ө, Ұ уезжают в конец
        алфавита (миграция `catalog/0003`).

        Порядки очков, формы и владения сюда не доходят: их `price_list` пересобирает уже по
        готовым строкам, и здесь они получают умолчание — базу оно всё равно обязано оставить
        в определённом порядке, иначе выборка отдавала бы строки как попало ещё до сортировки.
        """
        if sort == "name":
            collation = NAME_COLLATIONS[localized_name_field()]
            return (
                Collate("player__last_name", collation),
                Collate("player__first_name", collation),
                "pk",
            )
        # По убыванию цены — умолчание: экран выбора игрока открывают, чтобы увидеть, кто
        # сколько стоит, а самый дорогой в списке задаёт масштаб остальным.
        return ("price", "pk") if sort == "price" else ("-price", "pk")


class MyTeamView(views.APIView):
    """Моя команда в текущей серии: чтение, создание, правка имени и эмблемы (§6.3).

    Создание отдельным методом, а не побочным эффектом первой записи состава (решение
    kickoff этапа 4): §6.3 такого пути не называет, но без него команду не заводит никто —
    `GET` отдавал бы 404 всем живым пользователям.
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(responses={200: MyTeamSerializer, 401: API_ERROR, 404: API_ERROR})
    def get(self, request: Request) -> Response:
        return Response(MyTeamSerializer(team_services.my_team(own_team(request))).data)

    @extend_schema(
        request=TeamNameSerializer,
        responses={201: MyTeamSerializer, 400: API_ERROR, 401: API_ERROR, 404: API_ERROR},
    )
    def post(self, request: Request) -> Response:
        payload = TeamNameSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        team = team_services.create_team(
            request.user,  # type: ignore[arg-type]
            active_series(),
            payload.validated_data["name"],
        )
        return Response(
            MyTeamSerializer(team_services.my_team(team)).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(
        request=TeamProfileSerializer,
        responses={200: MyTeamSerializer, 400: API_ERROR, 401: API_ERROR, 404: API_ERROR},
    )
    def patch(self, request: Request) -> Response:
        team = own_team(request)
        payload = TeamProfileSerializer(team, data=request.data, partial=True)
        payload.is_valid(raise_exception=True)
        payload.save()
        return Response(MyTeamSerializer(team_services.my_team(team)).data)


class MyTeamSquadView(views.APIView):
    """Запись состава на открытый тур (§6.3).

    `PUT`, а не `POST`: состав тура — одна сущность, которую правка заменяет целиком, и
    повторная отправка того же тела обязана не менять ничего (`record_transfers` на это
    и рассчитан).
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(
        request=SquadWriteSerializer,
        responses={200: SquadUpdatedSerializer, 400: API_ERROR, 401: API_ERROR, 404: API_ERROR},
    )
    def put(self, request: Request) -> Response:
        team = own_team(request)
        payload = SquadWriteSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        outcome = set_squad(
            team,
            open_round(team),
            starters=payload.validated_data["starters"],
            bench=payload.validated_data["bench"],
            captain_id=payload.validated_data["captain"],
            vice_captain_id=payload.validated_data["vice_captain"],
        )
        # Остаток бюджета — в ответе правки, а не отдельным запросом: он меняется ровно
        # здесь, и экран §8 держит его на виду.
        return Response(
            SquadUpdatedSerializer({"transfers": outcome, "budget_left": team.budget_left}).data
        )


class MyTeamChipView(views.APIView):
    """Фишка открытого тура: включить (`POST`) и снять (`DELETE`) до дедлайна (§4.1).

    Снятие — своим методом, а не `chip: null` в теле: необязательное поле в теле запроса
    дало бы в Dart-клиенте nullable-тип там, где значение обязательно.
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(
        request=ChipSerializer,
        responses={200: MyTeamSerializer, 400: API_ERROR, 401: API_ERROR, 404: API_ERROR},
    )
    def post(self, request: Request) -> Response:
        team = own_team(request)
        payload = ChipSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        play_chip(team, open_round(team), payload.validated_data["chip"])
        return Response(MyTeamSerializer(team_services.my_team(team)).data)

    @extend_schema(
        responses={200: MyTeamSerializer, 400: API_ERROR, 401: API_ERROR, 404: API_ERROR}
    )
    def delete(self, request: Request) -> Response:
        team = own_team(request)
        cancel_chip(team, open_round(team))
        # 200 с состоянием команды, а не 204: фишка возвращается в набор серии, и экран
        # обязан перерисовать `chips_used` — иначе он показывал бы её потраченной.
        return Response(MyTeamSerializer(team_services.my_team(team)).data)


@extend_schema(
    parameters=[
        OpenApiParameter(
            "team",
            int,
            description="Чужая команда; по умолчанию своя. Чужая доступна только после дедлайна.",
        )
    ],
    responses={200: RoundPointsSerializer, 401: API_ERROR, 403: API_ERROR, 404: API_ERROR},
)
class RoundPointsView(views.APIView):
    """Расшифровка очков команды за тур (§4.3, §6.3).

    Тур спрашивается номером в серии команды, а не идентификатором строки: номер — то, что
    видит пользователь, и он однозначен внутри серии (`FantasyRound` уникален по паре).

    Чужая расшифровка отдаётся только после дедлайна тура (инвариант входа 9): до него
    чужой состав — это подсказка, которой §4.1 не предполагает, и получить её чтением было
    бы так же выгодно, как правкой.
    """

    permission_classes = (IsAuthenticated,)

    def get(self, request: Request, round: int) -> Response:
        own = own_team(request)
        fantasy_round = _round_by_number(own.series, round)
        team = self._requested_team(request, own, fantasy_round)
        return Response(RoundPointsSerializer(team_services.round_points(team, fantasy_round)).data)

    @staticmethod
    def _requested_team(
        request: Request, own: FantasyTeam, fantasy_round: FantasyRound
    ) -> FantasyTeam:
        """Чью расшифровку показываем: свою или чужую, если тур уже закрыт."""
        requested = int_param(request.query_params, "team")
        if requested is None or requested == own.pk:
            return own

        try:
            fantasy_round.assert_open()
        except RoundLockedError:
            # Тур закрыт — чужой состав уже не подсказка, а результат (§4.4: таблицы лиг).
            team = FantasyTeam.objects.filter(pk=requested, series=own.series).first()
            if team is None:
                raise NotFound("Такой команды в этой серии нет.", code="team_not_found") from None
            return team
        raise PermissionDenied(
            "Состав чужой команды виден только после дедлайна тура.",
            code="squad_hidden",
        )


def _round_by_number(series: FantasySeries, number: int) -> FantasyRound:
    fantasy_round = FantasyRound.objects.filter(series=series, round=number).first()
    if fantasy_round is None:
        raise NotFound(f"В серии нет тура {number}.", code="round_not_found")
    return fantasy_round


class RoundSummaryView(views.APIView):
    """Сводка тура: среднее и максимум очков по серии рядом со своим итогом (§6.3).

    Отдельным путём, а не полями в расшифровке: дом фэнтези спрашивает три числа, а
    расшифровка везёт состав, все начисления тура и его матчи — на слабой сети (§3.2) это
    был бы ответ в десятки раз тяжелее показанного.

    Своя команда здесь не требуется: сводка серии — то же публичное знание, что и таблица
    общей лиги, и человеку, открывшему дом до сбора состава, она отвечает числами серии и
    пустым `my_total`. Поэтому команда ищется, а не спрашивается через `own_team`, который
    её отсутствие считает отказом.
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(responses={200: RoundSummarySerializer, 401: API_ERROR, 404: API_ERROR})
    def get(self, request: Request, round: int) -> Response:
        series = active_series()
        fantasy_round = _round_by_number(series, round)
        team = team_services.team_of(request.user, series)  # type: ignore[arg-type]
        return Response(RoundSummarySerializer(round_services.summary_of(fantasy_round, team)).data)


class RoundClubBattleView(views.APIView):
    """Встречи клубов в туре: кто с кем и с каким средним баллом.

    Механики нет в ТЗ — она спроектирована и утверждена заказчиком на неделе 12
    (`PROPOSALS.md` §1), поэтому пункта спецификации у этой точки нет.

    Тур спрашивается номером, как и всюду в фэнтези: номер — то, что видит пользователь, и
    внутри серии он однозначен.

    Своя команда не требуется, как и в сводке тура: битва клубов — публичное знание серии, и
    человеку, открывшему экран до сбора состава, она отвечает встречами и пустым `my_club`.
    Поэтому команда ищется, а не спрашивается через `own_team`, который её отсутствие считает
    отказом.
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(responses={200: RoundClubBattleSerializer, 401: API_ERROR, 404: API_ERROR})
    def get(self, request: Request, round: int) -> Response:
        series = active_series()
        fantasy_round = _round_by_number(series, round)
        team = team_services.team_of(request.user, series)  # type: ignore[arg-type]
        return Response(
            RoundClubBattleSerializer(battle_services.round_battle(fantasy_round, team)).data
        )


class ClubBattleStandingsView(views.APIView):
    """Таблица битвы клубов за серию — очки 3-1-0 (неделя 12, `PROPOSALS.md` §1).

    Не листается, в отличие от таблицы лиги: строк здесь столько, сколько клубов в сезоне —
    шестнадцать, — и курсорная пагинация стоила бы клиенту второй ветки разбора ответа ради
    страниц, которых не бывает (тот же приём, что у прайс-листа серии и списка лиг).
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(
        responses={200: ClubBattleRowSerializer(many=True), 401: API_ERROR, 404: API_ERROR}
    )
    def get(self, request: Request) -> Response:
        rows = battle_services.standings(active_series())
        # `many=True` подменяет класс на `ListSerializer` в рантайме, но заглушки типов DRF
        # этого не выражают и продолжают ждать один объект.
        return Response(ClubBattleRowSerializer(rows, many=True).data)  # type: ignore[arg-type]


class LeagueListCreateView(views.APIView):
    """Мои лиги и создание мини-лиги (§6.3).

    Список не листается: лиг у человека единицы — общая, клубная и те мини-лиги, коды
    которых ему прислали. Курсорная пагинация здесь стоила бы клиенту второй ветки разбора
    ответа ради страниц, которых не бывает (тот же приём, что у прайс-листа серии).
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(responses={200: LeagueSerializer(many=True), 401: API_ERROR, 404: API_ERROR})
    def get(self, request: Request) -> Response:
        cards = league_services.leagues_of(own_team(request))
        # `many=True` подменяет класс на `ListSerializer` в рантайме, но заглушки типов DRF
        # этого не выражают и продолжают ждать один объект.
        return Response(LeagueSerializer(cards, many=True).data)  # type: ignore[arg-type]

    @extend_schema(
        request=LeagueCreateSerializer,
        responses={201: LeagueSerializer, 400: API_ERROR, 401: API_ERROR, 404: API_ERROR},
    )
    def post(self, request: Request) -> Response:
        team = own_team(request)
        payload = LeagueCreateSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        league = league_services.create_mini_league(team, payload.validated_data["name"])
        return Response(
            LeagueSerializer(league_services.card_of(team, league)).data,
            status=status.HTTP_201_CREATED,
        )


class LeagueJoinView(views.APIView):
    """Вступление в мини-лигу по коду приглашения (§6.3)."""

    permission_classes = (IsAuthenticated,)

    @extend_schema(
        request=LeagueJoinSerializer,
        responses={200: LeagueSerializer, 400: API_ERROR, 401: API_ERROR, 404: API_ERROR},
    )
    def post(self, request: Request) -> Response:
        team = own_team(request)
        payload = LeagueJoinSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        league = league_services.join_by_code(team, payload.validated_data["code"])
        # 200, а не 201: повторное вступление обязано быть безразличным (§4.4 — диплинк
        # приглашения открывает приложение с подставленным кодом, и нажать ссылку дважды
        # нормально), а 201 на втором вызове сообщал бы о созданной строке, которой нет.
        return Response(LeagueSerializer(league_services.card_of(team, league)).data)


@extend_schema(
    parameters=[
        OpenApiParameter(
            "phase",
            int,
            description="Фаза рейтинга; без параметра — за всю серию",
        )
    ],
    responses={200: LeagueStandingSerializer(many=True), 401: API_ERROR, 404: API_ERROR},
)
class LeagueStandingsView(generics.ListAPIView[FantasyTeam]):
    """Таблица лиги (§4.4, §6.3): место, изменение за тур, очки за тур, всего."""

    serializer_class = LeagueStandingSerializer
    permission_classes = (IsAuthenticated,)
    pagination_class = StandingsLimitOffsetPagination
    # Модель атрибутом: генерация схемы не должна зависеть от доступной БД.
    queryset = FantasyTeam.objects.none()

    def get_queryset(self) -> QuerySet[FantasyTeam]:
        league = self._league()
        return league_services.standings(league, self._phase(league))

    def _phase(self, league: FantasyLeague) -> FantasyPhase | None:
        """Фаза из параметра запроса; `None` — таблица за всю серию.

        Фаза чужой серии и фаза, которая ещё не началась, отбиваются как несуществующие:
        переключатель предлагает только начавшиеся (`series/current/`), и прямой запрос не
        должен отдавать того, чего переключатель не показывает.
        """
        phase_id = int_param(self.request.query_params, "phase")
        if phase_id is None:
            return None
        phase = league_services.phase_of(league.series, phase_id)
        if phase is None:
            raise NotFound("Такой фазы нет.", code="phase_not_found")
        return phase

    def _league(self) -> FantasyLeague:
        """Лига из пути — и только та, которую этому пользователю позволено видеть.

        Мини-лига видна лишь её участникам, и отказ ей — тот же `league_not_found`, что и
        несуществующей: идентификаторы идут подряд, и отличимый отказ превратил бы перебор
        чисел в список приватных лиг вместе с именами команд их участников.

        Лига чужой серии тоже не находится: выборка ограничена серией команды.
        """
        team = own_team(self.request)
        league = (
            FantasyLeague.objects.filter(pk=self.kwargs["league"], series=team.series)
            .select_related("team", "series")
            .first()
        )
        if league is None or (
            league.kind == FantasyLeague.Kind.MINI and not league_services.is_member(league, team)
        ):
            raise NotFound("Такой лиги нет.", code="league_not_found")
        return league
