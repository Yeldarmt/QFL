"""Отмена события матча по VAR — ручным решением администратора (§4.3).

Источник флаг отмены не отдаёт: `docs/ingest-verification.md` называет его поведение при
VAR слепой зоной («правит события молча»), поэтому отмену ставит человек. Всё ниже флага —
очки, счёт по событиям, пуши о голах, статистика — уже уважает `is_voided`; здесь только
выставляется флаг и сразу пересчитываются туры, куда матч приносит очки.

Ingest флаг не перетирает: `apply_match_details` пишет событие через `update_or_create`
без `is_voided` в `defaults` (`ingest/mappers.py`), поэтому повторный проход по тому же
событию отмену сохраняет.

Табло матча (`home_score`/`away_score`) не трогается (решение kickoff этапа 3 закрытого
теста): счёт — сведения источника, и в сезоне источник поправит его сам. Вычти мы гол у
себя, правка источника вычла бы его второй раз.

Пересчёт — сразу, а не на следующем тике расписания: администратор, отменивший гол,
должен видеть итог в ответе формы, как и после ручной корректировки. Пуш о поправке
уходит после коммита и тем же путём, что у регулярного прохода, — значит только тем,
кому итог тура уже рассылался (`fantasy.notifications.notify_round_points`).
"""

from dataclasses import dataclass, field

from django.db import transaction

from apps.fantasy.models import FantasyRound
from apps.fantasy.notifications import notify_recalculated_rounds
from apps.fantasy.recalculation import RoundRecalculation, recalculate_round
from apps.matches.models import MatchEvent


class VarReasonRequiredError(ValueError):
    """Отмена без причины: в расшифровке очков пользователю нечего было бы показать."""


@dataclass(frozen=True)
class VarOutcome:
    """Что изменила отмена (или её снятие): пересчитанные туры и запертые фиксацией.

    `frozen` — туры в статусе `final`: их пересчёт не трогает (`recalculate_round`), и
    очки там правятся только корректировкой. Отмена при этом всё равно записывается —
    событие в ленте матча должно быть показано отменённым независимо от очков.
    """

    changed: bool
    recalculated: dict[int, RoundRecalculation] = field(default_factory=dict)
    frozen: tuple[FantasyRound, ...] = ()

    @property
    def teams_changed(self) -> int:
        return sum(len(result.changed) for result in self.recalculated.values())


def void_event(event: MatchEvent, reason: str) -> VarOutcome:
    """Отменить событие по VAR с причиной и пересчитать туры его матча."""
    reason = reason.strip()
    if not reason:
        raise VarReasonRequiredError("Укажите причину отмены")
    return _set_voided(event, voided=True, reason=reason)


def restore_event(event: MatchEvent) -> VarOutcome:
    """Снять отмену: событие снова считается, причина стирается."""
    return _set_voided(event, voided=False, reason="")


@transaction.atomic
def _set_voided(event: MatchEvent, *, voided: bool, reason: str) -> VarOutcome:
    locked = MatchEvent.objects.select_for_update().get(pk=event.pk)
    if locked.is_voided == voided and locked.voided_reason == reason:
        return VarOutcome(changed=False)

    locked.is_voided = voided
    locked.voided_reason = reason
    locked.save(update_fields=["is_voided", "voided_reason"])
    event.is_voided, event.voided_reason = voided, reason

    rounds = list(FantasyRound.objects.filter(matches__match_id=locked.match_id))
    frozen = tuple(r for r in rounds if r.status == FantasyRound.Status.FINAL)
    results = {r.pk: recalculate_round(r) for r in rounds if r not in frozen}
    transaction.on_commit(lambda: notify_recalculated_rounds(results))
    return VarOutcome(changed=True, recalculated=results, frozen=frozen)
