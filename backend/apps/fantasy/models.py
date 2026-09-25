"""Модели фэнтези (§6.2).

Коэффициентов начисления здесь нет ни одного: они живут в `ScoringRules.rules` и
правятся администратором без релиза (§4.2, §11). Модели знают только коды правил.
"""

from datetime import datetime
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.catalog.models import Player
from apps.fantasy.emblem import EmblemColor, EmblemSymbol, default_emblem
from apps.fantasy.errors import FantasyError
from apps.fantasy.rules import ScoringRulesError, validate_rules
from apps.models_base import LocalizedNameModel, TimestampedModel, localized_name


class RoundLockedError(FantasyError):
    """Тур заморожен: дедлайн прошёл, правки закрыты (§4.1)."""

    default_code = "round_locked"


class ForeignSeriesError(FantasyError):
    """Тур и команда принадлежат разным сериям."""

    default_code = "round_foreign_series"


class FantasySeries(LocalizedNameModel, TimestampedModel):
    """Серия — отрезок сезона, на котором идёт игра.

    `start_round` — поле данных, а не константа: туры идут примерно раз в неделю, и к
    моменту запуска первым незакрытым окажется не тот тур, что был им на момент
    планирования (решение заказчика 2026-08-28, `.claude/memory/series-scope.md`).
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        ACTIVE = "active", "Идёт"
        FINISHED = "finished", "Завершена"

    tournament = models.ForeignKey(
        "catalog.Tournament", on_delete=models.PROTECT, related_name="fantasy_series"
    )
    season = models.PositiveSmallIntegerField()
    start_round = models.PositiveSmallIntegerField()
    end_round = models.PositiveSmallIntegerField()
    budget = models.DecimalField(max_digits=6, decimal_places=1)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)

    # Окно формы игрока: сколько последних туров показывать в карточке и в шите выбора.
    # Поле серии, а не константа в коде и не ключ в `ScoringRules.rules`: это окно показа, а
    # не коэффициент начисления, и §11 держит в правилах начисления только вторые. Смешай их
    # в одном JSON — и «правила начисления меняются администратором без релиза» перестанет
    # означать что-то определённое (решение kickoff этапа 3 недели 8).
    form_rounds = models.PositiveSmallIntegerField(default=5)

    # Порог участия клуба в битве клубов: сколько болельщиков с итогом тура нужно клубу,
    # чтобы его встреча состоялась (неделя 12). У клуба с двумя болельщиками средний балл —
    # это личный результат одного человека, и показанный числом он выглядел бы игрой клуба.
    #
    # Поле серии по той же границе, что и `form_rounds`: §11 держит в `ScoringRules.rules`
    # коэффициенты НАЧИСЛЕНИЯ, а это условие участия — смешай их в одном JSON, и «правила
    # начисления меняются администратором без релиза» перестало бы означать что-то
    # определённое (решение kickoff этапа 3 недели 8, повторено на этапе 2 недели 12).
    #
    # Серии, а не турнира: число болельщиков зависит от того, сколько людей играет ИМЕННО в
    # этой серии, и порог, подобранный на бете, не обязан подойти боевому сезону.
    min_fans_per_club = models.PositiveSmallIntegerField(default=5)

    class Meta:
        verbose_name = "серия"
        verbose_name_plural = "серии"
        ordering = ["-season", "start_round"]
        constraints = [
            models.UniqueConstraint(
                fields=["tournament", "season", "start_round"],
                name="fantasyseries_unique_start",
            ),
            models.CheckConstraint(
                condition=models.Q(end_round__gte=models.F("start_round")),
                name="fantasyseries_rounds_ordered",
            ),
            # Нулевая глубина формы не ошибка ввода, а тихая пропажа: форма исчезла бы у
            # всех игроков серии, и выглядело бы это как «никто не играл». Констрейнт, а не
            # валидатор, — по образцу `playerprice_positive`: он переживает и код в обход формы.
            models.CheckConstraint(
                condition=models.Q(form_rounds__gte=1), name="fantasyseries_form_rounds_positive"
            ),
            # Нулевой порог не «пустить всех», а «пустить клуб, за который не болеет никто»:
            # встреча состоялась бы со средним из ниоткуда. Констрейнт по той же причине,
            # что у формы, — он переживает и код в обход админки.
            models.CheckConstraint(
                condition=models.Q(min_fans_per_club__gte=1),
                name="fantasyseries_min_fans_positive",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name_ru} ({self.start_round}–{self.end_round})"


class ScoringRules(TimestampedModel):
    """Коэффициенты начисления §4.2 — данные, а не код (§11).

    Связь односторонняя, хотя §6.2 рисует взаимные ссылки `FantasySeries.scoring_rules`
    и `ScoringRules.series`. Пара взаимных внешних ключей — это цикл, который Django
    выражает только нулевым полем с отложенным ограничением, и он допускает состояние
    «серия A ссылается на правила серии B». Одного направления достаточно: правила
    принадлежат серии, серия достаёт их через `series.scoring_rules`.

    Связь обязательная в обе стороны: у серии без правил обращение к
    `series.scoring_rules` бросает `DoesNotExist`, а не отдаёт `None`. Движок этапа 2
    обязан это учитывать — серия заводится в админке раньше, чем к ней применят команду
    заполнения.

    `rules` — `JSONField`, как в §6.2: набор версионируется целиком и копируется в
    следующую серию одним объектом (решение kickoff этапа 1). Цена — опечатку в админке
    ловит валидатор набора, а не форма.
    """

    series = models.OneToOneField(
        FantasySeries, on_delete=models.CASCADE, related_name="scoring_rules"
    )
    rules = models.JSONField(default=dict)

    class Meta:
        verbose_name = "правила начисления"
        verbose_name_plural = "правила начисления"

    def clean(self) -> None:
        """Проверяет набор при сохранении через форму — то есть в админке.

        Django не зовёт `clean()` на голом `save()`, и это осознанная граница: команда
        заполнения проверяет набор сама, а код, которому правила уже пришли из БД,
        доверяет им. Точка входа, где ошибается человек, — форма админки, и её мы
        закрываем.
        """
        try:
            validate_rules(self.rules)
        except ScoringRulesError as error:
            raise ValidationError({"rules": str(error)}) from error

    def __str__(self) -> str:
        return f"Правила серии {self.series_id}"


class FantasyRound(TimestampedModel):
    """Тур серии: дедлайн и жизненный цикл очков (§4.1, §4.3)."""

    class Status(models.TextChoices):
        UPCOMING = "upcoming", "Впереди"
        LOCKED = "locked", "Составы заморожены"
        LIVE = "live", "Идут матчи"
        PROVISIONAL = "provisional", "Очки предварительные"
        FINAL = "final", "Очки зафиксированы"

    series = models.ForeignKey(FantasySeries, on_delete=models.CASCADE, related_name="rounds")
    round = models.PositiveSmallIntegerField()
    deadline_at = models.DateTimeField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.UPCOMING)

    class Meta:
        verbose_name = "тур серии"
        verbose_name_plural = "туры серии"
        ordering = ["series", "round"]
        constraints = [
            models.UniqueConstraint(fields=["series", "round"], name="fantasyround_unique_round")
        ]

    def __str__(self) -> str:
        return f"Тур {self.round} серии {self.series_id}"

    def assert_open(self) -> None:
        """Бросить `RoundLockedError`, если состав тура уже заморожен (§4.1).

        Проверяются оба признака — статус и время. Статус ставит задача заморозки раз в
        минуту (§6.4), и между наступлением дедлайна и её запуском есть окно, в которое
        правка не должна пройти: пользователь, отправивший состав за секунду до первого
        матча, иначе менял бы его, уже зная стартовые протоколы.

        Живёт на модели, а не в сервисе, потому что спрашивают об этом из трёх мест —
        состав, фишки и всё, что неделя 5 подключит к эндпоинтам, — и ответ обязан быть
        один. Инвариант жизненного цикла строки принадлежит строке.
        """
        if self.status != FantasyRound.Status.UPCOMING:
            raise RoundLockedError(f"Тур {self.round}: состав заморожен, правки закрыты.")
        if self.deadline_at <= timezone.now():
            raise RoundLockedError(
                f"Тур {self.round}: дедлайн прошёл {self.deadline_at:%d.%m %H:%M}."
            )

    def assert_same_series(self, team: "FantasyTeam") -> None:
        """Бросить `ForeignSeriesError`, если тур не из той серии, где играет команда.

        Серия определяет всё, что делает состав осмысленным: свои цены, свои правила
        начисления, свой порядок туров и своё накопление трансферов. Тур чужой серии обошёл
        бы каждое из этих определений сразу — дешевле не пустить, чем потом объяснять очки.

        Живёт рядом с `assert_open` и по той же причине: спрашивают об этом из трёх мест —
        состав, включение фишки и её отмена, — и ответ обязан быть один.
        """
        if self.series_id != team.series_id:
            raise ForeignSeriesError(
                f"Тур {self.round} принадлежит другой серии, чем команда «{team.name}»."
            )

    def previous_in_series(self) -> "FantasyRound | None":
        """Тур, сыгранный перед этим, — по дедлайну, а не по номеру.

        Номера врут: в сезоне-2026 тур 23 играется 16 октября, между турами 28 и 29
        (решение kickoff этапа 4). «Предыдущий по номеру» вернул бы тур, который ещё не
        состоялся, и перенос состава взял бы несуществующий состав, а дифф трансферов
        насчитал бы пятнадцать приходов.
        """
        return (
            FantasyRound.objects.filter(series_id=self.series_id, deadline_at__lt=self.deadline_at)
            .order_by("-deadline_at")
            .first()
        )


class FantasyPhase(LocalizedNameModel, TimestampedModel):
    """Фаза рейтинга — отрезок серии, по которому таблица лиги считается отдельно.

    Зачем: серия из восьми туров идёт два месяца, и человек, начавший играть в середине,
    видит в общей таблице разрыв, который ему уже не отыграть. Фаза даёт ему таблицу, в
    которой все стартовали вместе (образец — `phases` в FPL, `PROPOSALS.md` §2).

    Границы — ДВЕ ССЫЛКИ НА ТУРЫ, а принадлежность тура фазе считается по окну их дедлайнов
    (решение kickoff этапа 4 недели 12). Предложение §2 повторяло FPL буквально — диапазон
    по номерам туров, — но у FPL туры идут по порядку, а у нас нет: тур 23 сезона-2026
    играется между 28-м и 29-м, и это уже трижды учтено в коде (`leagues.py`, `series.py`,
    `price_list.py`). Фаза «Қыркүйек = туры 23–26» по номерам затянула бы в сентябрь тур,
    сыгранный в ноябре, и месячное имя, ради которого фазы и заводятся, соврало бы.

    Ссылками, а не парой дат: администратор выбирает границы из списка туров, то есть из
    того, что существует, — дата же позволяет поставить границу в промежуток между турами,
    где её смысл зависит от того, с какой стороны на неё посмотреть. Правка границ действует
    сразу и без релиза: таблица считается запросом, ничего не материализуется.

    Фазы НЕ обязаны покрывать серию целиком, и их суммы не обязаны сходиться с суммой за всю
    серию (принято на том же kickoff). «За всю серию» — не строка этой таблицы, в отличие от
    Overall у FPL: такая строка дублировала бы `start_round`/`end_round` серии и разъезжалась
    бы с ними при первом же переносе календаря.

    `PROTECT` у обеих границ: снятый тур оставил бы фазу без края, то есть с окном, которое
    молча разъехалось бы на соседние туры.
    """

    series = models.ForeignKey(FantasySeries, on_delete=models.CASCADE, related_name="phases")
    first_round = models.ForeignKey(
        FantasyRound, on_delete=models.PROTECT, related_name="phases_started"
    )
    last_round = models.ForeignKey(
        FantasyRound, on_delete=models.PROTECT, related_name="phases_ended"
    )

    class Meta:
        verbose_name = "фаза рейтинга"
        verbose_name_plural = "фазы рейтинга"
        # По дедлайну первой границы — в том порядке, в каком фазы идут в жизни. Сортировка
        # по номеру тура показала бы их в порядке, которого не было (см. докстроку).
        ordering = ["series", "first_round__deadline_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["series", "first_round"], name="fantasyphase_unique_start"
            )
        ]

    def __str__(self) -> str:
        return f"{self.name_ru} ({self.first_round_id}–{self.last_round_id})"

    def clean(self) -> None:
        """Проверить границы: обе из своей серии и не переставлены местами.

        Не констрейнтом: все три проверки смотрят в ДРУГУЮ таблицу (серию, дедлайн тура,
        соседние фазы), а `CheckConstraint` живёт внутри строки. Проверка в `clean` ловит
        единственный путь, которым фазы правят, — админку; наполняющая команда строит
        границы сама и ни переставить их, ни наложить одну на другую не может.

        Пересечение — не «две таблицы вместо одной», а тур, посчитанный дважды: человек
        видит две фазы, суммы которых молча включают одни и те же очки, и ни `phases_of`,
        ни таблица лиги отличить это от задуманного не могут. Следствие названо явно:
        сдвигать границу приходится с той стороны, где место уже освободилось, — сначала
        подвинуть соседа, потом себя.
        """
        super().clean()
        borders = (("first_round", self.first_round), ("last_round", self.last_round))
        for field, fantasy_round in borders:
            if fantasy_round is not None and fantasy_round.series_id != self.series_id:
                raise ValidationError({field: "Тур из другой серии."})
        if self.first_round is None or self.last_round is None:
            return
        if self.last_round.deadline_at < self.first_round.deadline_at:
            raise ValidationError(
                {"last_round": "Последний тур фазы играется раньше первого — границы переставлены."}
            )
        self._assert_no_overlap()

    def _assert_no_overlap(self) -> None:
        """Бросить `ValidationError`, если окно фазы налезает на соседнее в той же серии.

        Два окна пересекаются, когда каждое начинается не позже, чем кончается другое, —
        одно сравнение вместо разбора взаимных положений.
        """
        neighbours = FantasyPhase.objects.filter(series_id=self.series_id)
        if self.pk is not None:
            neighbours = neighbours.exclude(pk=self.pk)
        overlapping = neighbours.filter(
            first_round__deadline_at__lte=self.last_round.deadline_at,
            last_round__deadline_at__gte=self.first_round.deadline_at,
        ).first()
        if overlapping is not None:
            raise ValidationError(
                {"first_round": f"Окно фазы пересекается с фазой «{overlapping.name_ru}»."}
            )

    @property
    def window(self) -> tuple[datetime, datetime]:
        """Окно дедлайнов фазы: тур принадлежит ей, если его дедлайн попал сюда.

        Включая оба конца — границы это туры самой фазы, а не то, между чем она лежит.
        """
        return (self.first_round.deadline_at, self.last_round.deadline_at)


class FantasyRoundMatch(TimestampedModel):
    """Какие матчи приносят очки в этом туре серии.

    Связь явная, а не «по номеру тура матча», и это решение по факту данных: четыре
    перенесённых матча туров 6, 14, 18 и 21 сыграны внутри окна серии (проверено на
    живом календаре 2026-08-30). По номеру тура они не принесли бы очков никому —
    игрок забивает 5 сентября, а владелец не получает ничего. По дате администратор не
    смог бы решить иначе, чем распорядилась лига. Дефолт проставляется по календарному
    номеру, дальше правится в админке — так же устроены double и blank gameweek в FPL.
    """

    round = models.ForeignKey(FantasyRound, on_delete=models.CASCADE, related_name="matches")
    match = models.ForeignKey(
        "matches.Match", on_delete=models.CASCADE, related_name="fantasy_rounds"
    )
    # Серия продублирована из тура ради ограничения ниже: матч, привязанный к двум турам
    # одной серии, принёс бы владельцу очки дважды, а уникальность пары «тур + матч» этого
    # не ловит. Поле не редактируется руками — оно всегда серия своего тура.
    series = models.ForeignKey(
        FantasySeries, on_delete=models.CASCADE, related_name="round_matches", editable=False
    )

    class Meta:
        verbose_name = "матч тура серии"
        verbose_name_plural = "матчи тура серии"
        constraints = [
            models.UniqueConstraint(
                fields=["series", "match"], name="fantasyroundmatch_unique_match"
            )
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Серия берётся у тура, а не у того, кто сохраняет строку."""
        self.series_id = FantasyRound.objects.values_list("series_id", flat=True).get(
            pk=self.round_id
        )
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"Матч {self.match_id} → тур {self.round_id}"


class PlayerPrice(TimestampedModel):
    """Цена и фэнтези-позиция игрока в серии (§4.1).

    Цены выставляет администратор по статистике сезона. Динамическое изменение по
    популярности вне MVP, но `price_history` заведена заранее — так требует §4.1.

    `club` — **клуб, замороженный на всю серию** (решение kickoff этапа 2 недели 5), и по той же
    причине, что позиция ниже: на нём стоит лимит «не больше трёх игроков из одного клуба»
    (§4.1), а `Player.team` парсер вправе поправить посреди серии. Читай лимит из справочника —
    и состав, законный при выставлении, становился бы незаконным сам собой: следующая правка
    состава, вплоть до смены капитанской повязки, получала бы отказ за трансфер, которого
    пользователь не делал. Снимок берётся при заведении цены (`save` ниже) и дальше меняется
    только рукой администратора — как и позиция.

    `position` — **фэнтези-позиция, замороженная на всю серию** (решение kickoff этапа 2).
    Она живёт здесь, а не читается каждый раз из `Player` или из заявки на матч, по двум
    причинам. Заявка позицию не хранит, а сообщает: 193 игрока из 513 за сезон-2026
    появлялись в заявках больше чем с одной позицией, и начисление по ней считало бы очки
    одного игрока по разным правилам от тура к туру, а состав «1 ВР, 3–5 ЗАЩ» терял бы
    опору. Справочник же парсер вправе поправить посреди серии — и пересчёт выдал бы другие
    очки за уже сыгранный матч, чего §4.3 не допускает. Позиция меняется только рукой
    администратора: на ней стоят и цена игрока, и правила, по которым ему считают очки.
    """

    series = models.ForeignKey(FantasySeries, on_delete=models.CASCADE, related_name="prices")
    player = models.ForeignKey(
        "catalog.Player", on_delete=models.CASCADE, related_name="fantasy_prices"
    )
    price = models.DecimalField(max_digits=4, decimal_places=1)
    position = models.CharField(max_length=3, choices=Player.Position.choices)
    # `PROTECT`, а не `SET_NULL` как у `Player.team`: снятый клуб обнулил бы снимок, и лимит
    # по клубам молча ослаб бы на всю серию. `null=True` — не для удобства, а для игрока,
    # которого справочник оставил без клуба: такой лимит не наполняет (см. `lineup`).
    club = models.ForeignKey(
        "catalog.Team",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="fantasy_prices",
    )
    price_history = models.JSONField(default=list, blank=True)

    class Meta:
        verbose_name = "цена игрока"
        verbose_name_plural = "цены игроков"
        ordering = ["series", "-price"]
        constraints = [
            models.UniqueConstraint(fields=["series", "player"], name="playerprice_unique_player"),
            models.CheckConstraint(condition=models.Q(price__gt=0), name="playerprice_positive"),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Клуб берётся из справочника в момент заведения цены — и больше не следит за ним.

        Тем же приёмом заполняется серия у `FantasyRoundMatch` выше: значение выводимо, и
        спрашивать его у того, кто сохраняет строку, значило бы получить пустое поле от
        админки.

        Условие — **только вставка**, а не «клуб ещё не заполнен». Разница видна у игрока,
        которого справочник оставил без клуба: снимок у него пустой законно (лимит §4.1 он не
        наполняет), и загляни это условие в справочник при каждом сохранении — правка цены в
        админке молча подтянула бы клуб, появившийся там позже. Лимит по клубам проверяется
        при каждой записи состава, так что уже собранный состав получил бы `club_limit` без
        единого действия пользователя — ровно то, от чего снимок и заводился.
        """
        if self._state.adding and self.club_id is None:
            self.club_id = Player.objects.values_list("team_id", flat=True).get(pk=self.player_id)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.player_id}: {self.price}"


class FantasyTeam(TimestampedModel):
    """Команда пользователя в серии.

    Владелец заводится сразу на `AUTH_USER_MODEL` (решение kickoff этапа 1): свою модель
    пользователя неделя 5 подставит через ту же константу, и схему фэнтези править не
    придётся.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="fantasy_teams",
    )
    series = models.ForeignKey(FantasySeries, on_delete=models.CASCADE, related_name="teams")
    name = models.CharField(max_length=64)
    budget_left = models.DecimalField(max_digits=6, decimal_places=1, default=0)
    # Снимок расчёта `transfers.free_transfers_for`, а не счётчик: остаток выводится
    # проходом по турам серии. Ноль по умолчанию, потому что в первом туре серии команда
    # собирается, а не делает трансферы, — единица обещала бы бесплатный трансфер, которого
    # в этом туре не существует.
    free_transfers = models.PositiveSmallIntegerField(default=0)
    chips_used = models.JSONField(default=dict, blank=True)
    # Эмблема — два слота набора, а не картинка: почему так, разобрано в `emblem.py`.
    # Пустых значений у заведённой команды не бывает, их проставляет `save()` ниже.
    emblem_symbol = models.CharField(max_length=16, choices=EmblemSymbol.choices, blank=True)
    emblem_color = models.CharField(max_length=16, choices=EmblemColor.choices, blank=True)

    class Meta:
        verbose_name = "команда пользователя"
        verbose_name_plural = "команды пользователей"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "series"], name="fantasyteam_unique_user_series"
            ),
            models.CheckConstraint(
                condition=models.Q(budget_left__gte=0), name="fantasyteam_budget_not_negative"
            ),
        ]

    def save(self, *args: Any, **kwargs: Any) -> None:
        """Заводя команду, проставить эмблему по умолчанию.

        Здесь, а не в `teams.create_team`: команду создаёт не только API — её заводят
        `seed_fantasy_rivals`, стенд демо и тесты, — и поле, заполняемое одним лишь
        сервисом, оставляло бы часть команд без эмблемы, то есть ровно с тем пустым
        местом, от которого этап уходит. Тем же приёмом заполняется клуб цены
        (`PlayerPrice.save` выше).

        Проверяется только символ: пара пишется целиком и порознь не встречается.
        `bulk_create` этот путь минует — Django на нём `save()` не зовёт; единственное
        такое место в репозитории (тест лимита мини-лиги) эмблему не показывает.
        """
        if self._state.adding and not self.emblem_symbol:
            self.emblem_symbol, self.emblem_color = default_emblem(self.user_id, self.series_id)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class FantasySquad(TimestampedModel):
    """Состав команды на конкретный тур (§4.1).

    Полнота состава — 15 игроков, лимиты по позициям и клубам — проверяется сервисом:
    это правила о наборе строк, а не об одной, и `CheckConstraint` их выразить не может.
    В БД остаётся то, что проверяемо построчно, и уникальность игрока в составе.
    """

    team = models.ForeignKey(FantasyTeam, on_delete=models.CASCADE, related_name="squads")
    round = models.ForeignKey(FantasyRound, on_delete=models.CASCADE, related_name="squads")
    player = models.ForeignKey(
        "catalog.Player", on_delete=models.PROTECT, related_name="fantasy_squads"
    )
    is_starter = models.BooleanField()
    # Порядок автозамены со скамейки задаёт пользователь (§4.1). У стартовых игроков
    # порядка нет — поле пустое, а не нулевое: ноль читался бы как «первый на замену».
    bench_order = models.PositiveSmallIntegerField(null=True, blank=True)
    is_captain = models.BooleanField(default=False)
    is_vice_captain = models.BooleanField(default=False)

    class Meta:
        verbose_name = "состав на тур"
        verbose_name_plural = "составы на тур"
        ordering = ["team", "round", "-is_starter", "bench_order"]
        constraints = [
            models.UniqueConstraint(
                fields=["team", "round", "player"], name="fantasysquad_unique_player"
            ),
            models.CheckConstraint(
                condition=models.Q(is_starter=True, bench_order__isnull=True)
                | models.Q(is_starter=False, bench_order__isnull=False),
                name="fantasysquad_bench_order_for_bench_only",
            ),
            models.CheckConstraint(
                condition=~models.Q(is_captain=True, is_vice_captain=True),
                name="fantasysquad_captain_is_not_vice",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.player_id} в туре {self.round_id}"


class FantasyTransfer(TimestampedModel):
    """Трансфер: один бесплатный в тур, каждый сверх лимита стоит очков (§4.1).

    Строки тура переписываются целиком при каждой правке состава (`transfers.record_transfers`),
    а не дописываются — трансфер выводится диффом, а не накапливается событиями. Уникальность
    ниже это охраняет: без неё повторная отправка того же состава дописала бы вторую копию
    тех же трансферов и удвоила штраф, а пользователь потерял бы очки за действие, которого
    не совершал. Игрок за тур уходит один раз и приходит один раз — двух смыслов у этого нет.
    """

    team = models.ForeignKey(FantasyTeam, on_delete=models.CASCADE, related_name="transfers")
    round = models.ForeignKey(FantasyRound, on_delete=models.CASCADE, related_name="transfers")
    player_in = models.ForeignKey(
        "catalog.Player", on_delete=models.PROTECT, related_name="fantasy_transfers_in"
    )
    player_out = models.ForeignKey(
        "catalog.Player", on_delete=models.PROTECT, related_name="fantasy_transfers_out"
    )
    cost = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "трансфер"
        verbose_name_plural = "трансферы"
        ordering = ["team", "round", "created_at"]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(player_in=models.F("player_out")),
                name="fantasytransfer_players_differ",
            ),
            models.UniqueConstraint(
                fields=["team", "round", "player_out"], name="fantasytransfer_unique_out"
            ),
            models.UniqueConstraint(
                fields=["team", "round", "player_in"], name="fantasytransfer_unique_in"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.player_out_id} → {self.player_in_id}"


class FantasyPointsEntry(TimestampedModel):
    """Атомарное начисление: одна строка — одно правило по одному событию (§4.3).

    Ссылка на конкретный `MatchEvent` — не украшение: без неё пользователь не увидит, за
    что начислено, и при первом же спорном случае теряется доверие ко всему продукту
    (§4.3). Правила, не привязанные к событию (минуты на поле, сухой матч, пропущенные),
    хранят `event = NULL` — событие там и не существует.

    Уникальность из §6.2 — защита от двойного начисления при повторном пересчёте — взята
    с двумя поправками. Первая: `nulls_distinct=False`. Без неё ограничение не работает там,
    где нужнее всего — в Postgres `NULL != NULL`, и две одинаковые строки с `event = NULL`
    прошли бы обе. А без события живут именно минуты на поле, сухой матч и пропущенные мячи,
    то есть правила, которые пересчёт начисляет каждому игроку состава. Ту же ловушку
    репозиторий уже проходил на `MatchEvent.player` (см. его докстроку).

    Вторая: в ключ входит **матч**. §6.2 его не называет, потому что молча считает, что клуб
    играет в туре один раз, — а решение этапа 1 разрешает обратное: перенесённый матч
    привязывается к туру серии явно, и в двойном туре (§4.1, как в FPL) игрок выходит на
    поле дважды за один тур. Без матча в ключе второе «вышел на поле» упиралось бы в
    ограничение, и пересчёт падал бы `IntegrityError` — на живых данных воспроизведено.
    Роняло это не один тур: `recalculate_active_rounds` идёт по турам циклом, и первый же
    сломанный останавливал начисление всем остальным.
    """

    team = models.ForeignKey(FantasyTeam, on_delete=models.CASCADE, related_name="points_entries")
    round = models.ForeignKey(FantasyRound, on_delete=models.CASCADE, related_name="points_entries")
    player = models.ForeignKey(
        "catalog.Player", on_delete=models.PROTECT, related_name="fantasy_points"
    )
    # Матч известен у любого начисления, включая те, у которых нет события: в двойном туре
    # он единственное, чем «вышел на поле» за первый матч отличается от такого же за второй.
    match = models.ForeignKey(
        "matches.Match", on_delete=models.CASCADE, related_name="fantasy_points"
    )
    event = models.ForeignKey(
        "matches.MatchEvent",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="fantasy_points",
    )
    rule_code = models.CharField(max_length=32)
    points = models.SmallIntegerField()

    # Начисление за отменённое после VAR событие. Строка не удаляется и очки в ней
    # остаются прежними — в итог тура она просто не входит (§4.3). Пользователь, у
    # которого очки упали, должен увидеть зачёркнутый гол и причину, а не необъяснимо
    # уменьшившееся число: расшифровка и есть то, на чём держится доверие к продукту.
    is_voided = models.BooleanField(default=False)

    class Meta:
        verbose_name = "начисление очков"
        verbose_name_plural = "начисления очков"
        ordering = ["team", "round", "player"]
        indexes = [models.Index(fields=["round", "team"])]
        constraints = [
            models.UniqueConstraint(
                fields=["team", "round", "player", "match", "event", "rule_code"],
                name="fantasypointsentry_unique_award",
                nulls_distinct=False,
            )
        ]

    def __str__(self) -> str:
        return f"{self.rule_code}: {self.points}"


class PlayerRoundPoints(TimestampedModel):
    """Очки игрока за тур — независимо от того, держит ли его хоть одна команда (§4.1).

    Отдельная сущность, а не выборка по `FantasyPointsEntry`, потому что та висит на
    фэнтези-команде: в `award_round_points` награды разворачиваются по владельцам, и у
    игрока, которого не держит никто, строк не появляется вовсе (решение недели 5 — пустое
    поле в прайс-листе честнее нуля). Шиту выбора и карточке нужно обратное: очки за тур
    есть у каждого, кто выходил на поле, и именно по ним игрока сравнивают перед покупкой.

    Считается ровно из того же `round_awards`, что и командные начисления, в том же
    пересчёте: числа по всем игрокам там уже есть и до этой сущности просто выбрасывались.
    Второй источник правды поэтому не заводится — заводится второй приёмник одного и того же.

    Хранится итог за тур, а не построчная расшифровка по правилам (решение kickoff этапа 3):
    для своей команды расшифровку даёт `FantasyPointsEntry`, а чужому игроку в шите достаточно
    числа. Отсюда же двойной тур: два матча игрока в одном туре складываются в одно число —
    форму и сортировку интересует тур целиком, а не его половины.

    Отменённые после VAR награды в итог не входят, ровно как в итоге команды
    (`recalculation._write_scores` фильтрует `is_voided=False`). Иначе очки игрока и очки
    держащей его команды разошлись бы по построению, а §4.3 ставит метрикой доверия ноль
    расхождений.

    Строки нет вовсе у того, кто в туре на поле не выходил: ноль означает «сыграл и ничего не
    заработал», и подменять им «не играл» значит врать в форме. У сыгравшего вничью с нулём
    строка есть и равна нулю.
    """

    round = models.ForeignKey(FantasyRound, on_delete=models.CASCADE, related_name="player_points")
    player = models.ForeignKey(
        "catalog.Player", on_delete=models.PROTECT, related_name="round_points"
    )
    points = models.SmallIntegerField()

    class Meta:
        verbose_name = "очки игрока за тур"
        verbose_name_plural = "очки игроков за тур"
        ordering = ["round", "-points"]
        # Форма читается по игроку через последние туры — это и есть порядок полей индекса.
        indexes = [models.Index(fields=["player", "round"])]
        constraints = [
            models.UniqueConstraint(
                fields=["round", "player"], name="playerroundpoints_unique_player"
            )
        ]

    def __str__(self) -> str:
        return f"{self.player_id} в туре {self.round_id}: {self.points}"


class FantasyRoundScore(TimestampedModel):
    """Итог команды за тур: очки, штраф за трансферы, место (§4.4).

    `rank` — место команды за ЭТОТ тур в ОБЩЕЙ таблице серии, и ни в какой другой. Место в
    мини-лиге считается среди её участников, из этого поля не выводится и здесь не хранится
    (решение kickoff этапа 5 недели 5): поле висит на паре «команда + тур» и про лиги не
    знает ничего. Пишет его пересчёт (`recalculation._write_scores`) — там итоги всех команд
    тура уже собраны в памяти, поэтому место стоит ноль дополнительных запросов.

    Пусто у команды, которая в туре не играла: строки итога у неё нет вовсе. Исключений два:
    штраф за трансферы и ручная корректировка — они списаны решением человека, а не игрой, и
    существуют до первого начисления.

    `total` — единственное число, которое читают все витрины: таблица лиги, сумма за серию и
    расшифровка (`leagues.py`, `teams.py`). Поэтому ручная корректировка складывается именно
    сюда: иначе её пришлось бы прибавлять в трёх местах, и первое забытое место означало бы
    разные очки одной команды на разных экранах.
    """

    team = models.ForeignKey(FantasyTeam, on_delete=models.CASCADE, related_name="round_scores")
    round = models.ForeignKey(FantasyRound, on_delete=models.CASCADE, related_name="scores")
    points = models.SmallIntegerField(default=0)
    transfer_cost = models.PositiveSmallIntegerField(default=0)

    # Сумма неотменённых ручных корректировок тура (§4.3). Хранится отдельно от `total`, а не
    # растворяется в нём, по двум причинам. Во-первых, узкий путь применения корректировки
    # (`recalculation.apply_adjustments`) обязан работать и на зафиксированном туре, где
    # начислений заново не считают: без прежней суммы под рукой он не смог бы заменить её на
    # новую, не пересчитывая всё. Во-вторых, расшифровка обязана показать пользователю, откуда
    # взялась разница между суммой видимых строк и итогом (§4.3).
    adjustment = models.SmallIntegerField(default=0)

    total = models.SmallIntegerField(default=0)
    rank = models.PositiveIntegerField(null=True, blank=True)

    # Расклад зачёта: КАК из начислений получился `total` (решение kickoff этапа 6 недели 6).
    # Начисления пишутся всем пятнадцати игрокам, а в итог идут очки одиннадцати — и какие
    # это одиннадцать, решают автозамены, подмена капитана вице-капитаном и фишка тура
    # (`lineup.effective_squad`). Расшифровка §4.3 обязана показать сумму, сходящуюся с
    # итогом, а вывести её из состава и начислений клиент не может: это правила игры, и
    # §11 держит их на сервере.
    #
    # Снимок не нарушает инвариант `lineup`: «эффективный состав вычисляется каждый раз
    # заново» — про ВХОД пересчёта, а эти поля его ВЫХОД, переписываемый на каждом тике
    # ровно так же, как `points` и `total`. Читать их обратно во входные данные пересчёта
    # нельзя: тогда поздняя правка заявки у источника перестала бы менять зачёт.
    counted_ids = models.JSONField(default=list)

    # Капитан, чьи очки удвоились ПО ФАКТУ: им мог оказаться вице-капитан, если капитан на
    # поле не вышел. Пусто, когда не вышел ни один из двоих, — удваивать было нечего, и это
    # не то же самое, что «капитана не назначали»: состав без капитана не сохраняется вовсе.
    captain = models.ForeignKey(
        "catalog.Player",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="captained_round_scores",
    )
    # ×2 обычно, ×3 с тройным капитаном (§4.1). Хранится числом, а не выводится из фишки:
    # фишка живёт в другой таблице и может быть снята администратором, а очки этого тура
    # уже посчитаны с тем множителем, который был применён.
    captain_multiplier = models.PositiveSmallIntegerField(default=1)
    # Автозамены тура парами `{"out": id, "in": id}` (§4.1) — вышедший со скамейки виден в
    # расшифровке как вышедший, а не как игрок, чьи очки взялись ниоткуда.
    substitutions = models.JSONField(default=list)

    class Meta:
        verbose_name = "очки за тур"
        verbose_name_plural = "очки за тур"
        ordering = ["round", "rank"]
        constraints = [
            models.UniqueConstraint(fields=["team", "round"], name="fantasyroundscore_unique_round")
        ]

    def __str__(self) -> str:
        return f"Команда {self.team_id}, тур {self.round_id}: {self.total}"


class FantasyRoundFan(TimestampedModel):
    """За какой клуб болел владелец команды В ЭТОМ туре — снимок на дедлайне (§ неделя 12).

    Основание битвы клубов: средний балл клуба за тур считается по этой таблице, а не по
    живому `User.favorite_team`. Читай битва справочник живьём — и сыгранный тур
    переписывался бы задним числом каждый раз, когда кто-то меняет любимый клуб, а сменить
    его можно и после того, как очки набраны.

    **Почему снимок, а не поле в `FantasyRoundScore`** (решение stage-check этапа 1 недели
    12; сначала было полем). Строка итога появляется у команды от начислений, то есть после
    стартового свистка первого матча, а дедлайн стоит за 60 минут до него (§4.1). Клуб,
    записанный вместе с итогом, замерзал бы не на дедлайне, а к первому матчу — и час между
    ними оставался бы окном, в котором состав уже закрыт, а клуб ещё меняется. Здесь снимок
    берётся ровно на дедлайне, одним моментом для всех команд серии.

    Заводится в `_lock_round` рядом с переносом составов — тем же приёмом, каким тур
    замораживает всё остальное, и в той же транзакции: между переносом составов и снимком
    болельщиков тур не должен существовать наполовину замороженным.

    Строки нет вовсе — команда завелась после дедлайна: в туре она не играет, и в битве её
    нет. Строка есть, а клуб пуст — человек болельщиком себя не объявил; это законный исход,
    а не пропуск записи, и от первого он отличается именно наличием строки.

    `PROTECT` у клуба по той же причине, что у `PlayerPrice.club`: снятый справочником клуб
    обнулил бы снимок, и прошлые встречи битвы молча остались бы без одной из сторон.
    """

    round = models.ForeignKey(FantasyRound, on_delete=models.CASCADE, related_name="fans")
    team = models.ForeignKey(FantasyTeam, on_delete=models.CASCADE, related_name="round_fans")
    club = models.ForeignKey(
        "catalog.Team",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="round_fans",
    )

    class Meta:
        verbose_name = "болельщик в туре"
        verbose_name_plural = "болельщики в турах"
        ordering = ["round", "club"]
        constraints = [
            models.UniqueConstraint(fields=["round", "team"], name="fantasyroundfan_unique_team")
        ]
        indexes = [
            # Запрос битвы клубов: болельщики всех клубов одного тура одним проходом.
            models.Index(fields=["round", "club"], name="roundfan_round_club_idx"),
        ]

    def __str__(self) -> str:
        return f"Команда {self.team_id}, тур {self.round_id}: клуб {self.club_id}"


class FantasyPointsAdjustment(TimestampedModel):
    """Ручная корректировка очков команды за тур — с обязательным комментарием и логом (§4.3).

    **Почему отдельная таблица, а не правка начисления или итога.** Пересчёт есть функция от
    данных: он удаляет начисления тура и считает их заново каждые пять минут, поэтому правка
    строки `FantasyPointsEntry` исчезла бы молча — то есть сломала бы ровно ту метрику (§1.3,
    ноль расхождений с ручным расчётом), ради которой экран и заводится. Здесь корректировка
    становится **входными данными** пересчёта, а не его результатом: сколько раз его ни
    запусти, он сложит ту же сумму поверх тех же начислений, и свойство §4.3 остаётся целым.

    **Строка неизменяема после создания.** Править её нельзя (`has_change_permission = False`
    в админке), отменять — можно, и отмена не удаляет запись, а проставляет `cancelled_at`.
    Благодаря этому сама таблица и есть требуемый §4.3 лог: автор, время, тур, команда, дельта
    и комментарий видны в ней, а не собираются по журналу админки. Вторая сущность для лога
    не нужна.

    Автор и отменивший держатся `PROTECT`: удаление сотрудника не имеет права стирать след
    того, кто менял пользователю очки.
    """

    team = models.ForeignKey(
        FantasyTeam, on_delete=models.CASCADE, related_name="points_adjustments"
    )
    round = models.ForeignKey(
        FantasyRound, on_delete=models.CASCADE, related_name="points_adjustments"
    )

    # Со знаком: корректировка и добавляет, и снимает очки. Ноль запрещён констрейнтом —
    # запись, ничего не меняющая, означала бы либо опечатку, либо комментарий не по адресу.
    delta = models.SmallIntegerField()

    # Обязателен по §4.3 и по существу: корректировка без причины неотличима от произвола, а
    # разбирать спор через полгода будет не тот человек, который её внёс.
    comment = models.TextField()

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fantasy_adjustments_made",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="fantasy_adjustments_cancelled",
    )

    class Meta:
        verbose_name = "корректировка очков"
        verbose_name_plural = "корректировки очков"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["round", "team"])]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(delta=0), name="fantasypointsadjustment_delta_not_zero"
            ),
            models.CheckConstraint(
                condition=~models.Q(comment=""), name="fantasypointsadjustment_comment_required"
            ),
            # Отмена — это пара «когда и кто». Половина пары означала бы запись, по которой
            # нельзя ответить на главный вопрос лога: кто это сделал.
            models.CheckConstraint(
                condition=models.Q(cancelled_at__isnull=True, cancelled_by__isnull=True)
                | models.Q(cancelled_at__isnull=False, cancelled_by__isnull=False),
                name="fantasypointsadjustment_cancellation_complete",
            ),
        ]

    @property
    def is_cancelled(self) -> bool:
        return self.cancelled_at is not None

    def clean(self) -> None:
        """Проверки формы админки: непустой комментарий, ненулевая дельта, своя серия.

        Констрейнты выше ловят то же самое, но `IntegrityError` — это 500 и потерянная форма,
        а здесь человек должен увидеть, что именно он заполнил не так.
        """
        errors: dict[str, str] = {}
        if not self.comment.strip():
            errors["comment"] = "Комментарий обязателен: корректировка без причины неразбираема."
        if self.delta == 0:
            errors["delta"] = "Ноль ничего не меняет — либо укажите дельту, либо не сохраняйте."
        if self.team_id and self.round_id and self.team.series_id != self.round.series_id:
            errors["round"] = "Тур принадлежит другой серии, чем команда."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        sign = "+" if self.delta > 0 else ""
        return f"{sign}{self.delta} команде {self.team_id} за тур {self.round_id}"


class FantasyLeague(TimestampedModel):
    """Лига: общая, мини или клубная (§4.4).

    Строкой в БД лига существует ради одного — идентификатора, на который ссылается
    `/fantasy/leagues/{id}/standings/`. Кто в ней состоит, строками НЕ хранится, кроме
    мини-лиг: общая лига — это все команды серии, клубная — команды тех, у кого
    `User.favorite_team` равен клубу (решение kickoff этапа 5 недели 5). Материализованное
    участие пришлось бы переносить при каждой правке любимого клуба в `PATCH /me/`, а
    забытый перенос оставляет человека в лиге клуба, который он разлюбил, — не падение, а
    тихая ложь на экране.

    Общую и клубные лиги заводит `manage.py setup_fantasy_leagues`, мини-лиги — сами
    пользователи. Три вида различаются набором заполненных полей, и различие держат
    констрейнты ниже, а не соглашение: у мини-лиги есть владелец и код приглашения, у
    клубной — клуб, у общей — ни того, ни другого.

    Владелец мини-лиги удаляется вместе с ней (`CASCADE`, заведён на W4): удаления
    аккаунта в продукте пока нет, а когда появится — лигу на сотню человек придётся не
    ронять вместе с владельцем, а передавать. Отдельная задача, здесь только отметка.
    """

    class Kind(models.TextChoices):
        GLOBAL = "global", "Общая"
        MINI = "mini", "Мини-лига"
        CLUB = "club", "Клубная"

    name = models.CharField(max_length=64)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="fantasy_leagues",
    )
    series = models.ForeignKey(FantasySeries, on_delete=models.CASCADE, related_name="leagues")
    kind = models.CharField(max_length=8, choices=Kind.choices)
    invite_code = models.CharField(max_length=16, blank=True)
    # Клубная лига привязана к клубу, остальные — нет.
    team = models.ForeignKey(
        "catalog.Team",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="fantasy_leagues",
    )

    class Meta:
        verbose_name = "лига"
        verbose_name_plural = "лиги"
        ordering = ["series", "kind", "name"]
        # Значения `Kind` здесь литералами: имена из тела класса в тело `Meta` не видны
        # (вложенный класс не создаёт замыкания по внешнему), а держать ради этого
        # перечисление на уровне модуля значило бы разнести его с полем, которое им
        # ограничено. Литералы обязаны совпадать с `Kind` — за этим следит тест.
        constraints = [
            models.UniqueConstraint(
                fields=["invite_code"],
                condition=~models.Q(invite_code=""),
                name="fantasyleague_unique_invite_code",
            ),
            # Общая лига в серии одна, клубная — одна на клуб. Без этого повторный запуск
            # `setup_fantasy_leagues` заводил бы вторую общую лигу, и половина участников
            # видела бы одну таблицу, половина — другую.
            models.UniqueConstraint(
                fields=["series"],
                condition=models.Q(kind="global"),
                name="fantasyleague_one_global_per_series",
            ),
            models.UniqueConstraint(
                fields=["series", "team"],
                condition=models.Q(kind="club"),
                name="fantasyleague_one_club_per_series",
            ),
            # Клуб есть только у клубной лиги: по нему выводится состав участников, и
            # клубная лига без клуба означала бы таблицу, в которую не попадает никто.
            models.CheckConstraint(
                condition=(
                    models.Q(kind="club", team__isnull=False)
                    | (~models.Q(kind="club") & models.Q(team__isnull=True))
                ),
                name="fantasyleague_club_has_team",
            ),
            # Имя, владелец и код приглашения — только у мини-лиги. Код у общей или клубной
            # означал бы вступление по коду туда, куда состоят автоматически, а имя —
            # строку интерфейса, живущую в базе: подпись общей и клубной лиги собирает
            # клиент из локалей и названия клуба (§3.1), и заполненное здесь имя было бы
            # русским текстом, который некому перевести и незачем показывать.
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(kind="mini", owner__isnull=False)
                        & ~models.Q(invite_code="")
                        & ~models.Q(name="")
                    )
                    | (
                        ~models.Q(kind="mini")
                        & models.Q(owner__isnull=True, invite_code="", name="")
                    )
                ),
                name="fantasyleague_mini_fields_only",
            ),
        ]

    def __str__(self) -> str:
        """Подпись для админки и логов. У общей и клубной лиги имени нет — оно собирается.

        Собирается здесь, а не хранится в `name`: строка интерфейса, положенная в базу,
        уехала бы клиенту по-русски мимо локалей (§3.1) и устарела бы при переименовании
        клуба. Пользователь этой строки не видит никогда — он видит подпись из ARB.
        """
        if self.kind == self.Kind.CLUB:
            return f"Клубная лига: {self.team}"
        if self.kind == self.Kind.GLOBAL:
            return f"Общая лига: {self.series}"
        return self.name


class FantasyLeagueEntry(TimestampedModel):
    """Участие команды в МИНИ-лиге (§4.4).

    Только в мини-лиге: в общую и клубную состоят по факту, а не по строке (см.
    `FantasyLeague`). Строка здесь появляется единственным способом — вступлением по коду
    (`leagues.join_by_code`), и повторное вступление её не удваивает.

    Совпадение серий лиги и команды строкой не проверяется: это два внешних ключа в разные
    стороны, а `CheckConstraint` умеет говорить только о полях одной строки. Проверка живёт
    в сервисе и покрыта тестом — та же дыра и то же лечение, что у состава на тур.
    """

    league = models.ForeignKey(FantasyLeague, on_delete=models.CASCADE, related_name="entries")
    team = models.ForeignKey(FantasyTeam, on_delete=models.CASCADE, related_name="league_entries")
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "участие в лиге"
        verbose_name_plural = "участия в лигах"
        ordering = ["league", "joined_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["league", "team"], name="fantasyleagueentry_unique_team"
            )
        ]

    def __str__(self) -> str:
        return f"Команда {self.team_id} в лиге {self.league_id}"


class FantasyLevel(TimestampedModel):
    """Уровень аккаунта по сумме набранных очков (XP, решение заказчика 2026-09-24).

    Шкала живёт в БД по той же причине, что и шкала сложности соперника: пороги — данные, а
    не правило игры. Критерий приёмки этапа говорит буквально «администратор поменял пороги —
    уровни пересчитались без релиза», и выполнить его списком в коде нечем.

    **Уровень аккаунта нигде не хранится.** Он выводится из суммы `FantasyRoundScore.total`
    каждый раз заново (`levels.py`) — по тому же доводу, по которому встреча битвы клубов не
    получила своей модели на этапе 2: записанный в поле уровень пережил бы правку порогов и
    начал бы действовать только со следующего пересчёта. Новых начислений XP не появляется
    вовсе: это витрина поверх очков, которые уже посчитаны (`PROPOSALS.md` §3).

    Шкала **глобальная** — без турнира и сезона, в отличие от `FixtureDifficultyLevel`.
    Уровень считается по сумме за ВСЕ серии, и шкала, привязанная к сезону, этой сумме
    противоречила бы: одна сумма не может сравниваться с двумя наборами порогов.

    Поля цвета нет намеренно: плашку уровня красит тема приложения, а поле, которое сегодня
    никто не читает, — запас на будущее, от которого предостерегает §11. У шкалы сложности
    цвет есть потому, что там он сам по себе носитель смысла (красное — тяжёлый соперник).

    Наследовать `LocalizedNameModel` нельзя — Django не разрешает переопределять поля
    абстрактного родителя, а здесь названия обязательны, а не `blank=True`. Тот же приём и по
    той же причине у `StandingZone` и `FixtureDifficultyLevel`.
    """

    # Номер на плашке. Он же идентичность уровня для человека, поэтому второго кода у уровня
    # нет — ровно как у шкалы сложности.
    level = models.PositiveSmallIntegerField(unique=True)
    name_kk = models.CharField(max_length=120)
    name_ru = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120, blank=True)

    # Нижняя граница включительно; верхней нет — её задаёт следующий уровень. Порогов-пар
    # (`from`/`to`), как у мест в шкале сложности, здесь не заводится: между ними появилась бы
    # щель, в которую проваливается сумма, а у последнего уровня верхней границы не бывает.
    #
    # Порог неотрицателен, хотя сумма очков — нет: `FantasyRoundScore.total` знаковый из-за
    # штрафа за трансферы и ручных корректировок. Отрицательная сумма попадает на нижний
    # уровень фолбэком в `levels.py`, а не порогом ниже нуля, — иначе администратору пришлось
    # бы угадывать, насколько глубоко человек способен уйти в минус.
    points_from = models.PositiveIntegerField()

    class Meta:
        verbose_name = "уровень аккаунта"
        verbose_name_plural = "шкала уровней аккаунта"
        ordering = ["points_from"]
        constraints = [
            # Отложенное: два уровня с одним порогом — это выбор уровня наугад, но проверять
            # это построчно нельзя. Пересборка шкалы командой заполнения сдвигает пороги
            # соседних ступеней, и на середине прохода порог, который уже занят следующим
            # уровнем, — законное промежуточное состояние. Проверка на коммите видит только
            # итог.
            models.UniqueConstraint(
                fields=["points_from"],
                name="fantasylevel_unique_points_from",
                deferrable=models.Deferrable.DEFERRED,
            )
        ]

    def __str__(self) -> str:
        return f"{self.level}: от {self.points_from}"

    @property
    def name(self) -> str:
        """Название уровня на языке запроса."""
        return localized_name(self.name_kk, self.name_ru, self.name_en)

    def clean(self) -> None:
        """Номер уровня обязан расти вместе с порогом.

        Ограничением базы это не выражается: правило связывает РАЗНЫЕ строки, а
        `CheckConstraint` умеет говорить только о полях одной. Проверка стоит здесь по
        прецеденту `FantasyPhase._assert_no_overlap` (этап 4) и по той же причине: третий
        уровень с порогом ниже второго — это не «две шкалы», а лестница, по которой человек
        спускается, набирая очки, и отличить такую опечатку от замысла не может никто.
        """
        super().clean()
        if self.points_from is None or self.level is None:
            return

        others = FantasyLevel.objects.exclude(pk=self.pk)
        below = others.filter(level__lt=self.level).order_by("-level").first()
        above = others.filter(level__gt=self.level).order_by("level").first()
        if below is not None and below.points_from >= self.points_from:
            raise ValidationError(
                {
                    "points_from": (
                        f"Порог уровня {self.level} должен быть выше порога уровня "
                        f"{below.level} ({below.points_from})."
                    )
                }
            )
        if above is not None and above.points_from <= self.points_from:
            raise ValidationError(
                {
                    "points_from": (
                        f"Порог уровня {self.level} должен быть ниже порога уровня "
                        f"{above.level} ({above.points_from})."
                    )
                }
            )
