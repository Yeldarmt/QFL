"""Свежесть календаря стенда: сдвиг фикстур к «сейчас».

Фикстуры хранят даты сезона-2026 абсолютными — и это правильно для тестов, где
воспроизводимость важнее свежести. Стенду нужно обратное: дедлайн ближайшего тура обязан
быть впереди, иначе дом фэнтези показывает пустые состояния, трансферы закрыты, а обратный
отсчёт стоит на нуле. До этой недели дедлайн двигали руками — дважды за задачу (этапы 1 и 3
недели 11), и оба раза это съедало время проверки.

Сдвигается ВЕСЬ календарь одной дельтой, а не отдельные туры: расстояния между матчами —
это и есть календарь, и раздвинь их по одному, стенд перестал бы походить на сезон. Прошлое
остаётся прошлым по построению: дельта считается по ближайшему несыгранному матчу, а
сыгранные стоят раньше него.
"""

from dataclasses import replace
from datetime import datetime, timedelta

from apps.providers.dto import MatchDetailsDTO, MatchDTO

# На сколько вперёд отодвигается ближайший несыгранный матч. Три дня, а не час: стенд живёт
# дольше одного прогона, и за сутки-двое он не должен протухнуть. Больше тоже плохо —
# обратный отсчёт на доме превращается в «через неделю» и перестаёт что-либо показывать.
DEFAULT_LEAD = timedelta(days=3)


def shift_delta(
    matches: list[MatchDTO], now: datetime, lead: timedelta = DEFAULT_LEAD
) -> timedelta:
    """На сколько сдвинуть календарь, чтобы ближайший несыгранный матч был через [lead].

    Нулевая дельта — законный ответ: несыгранных матчей нет вовсе (сезон в фикстуре кончился)
    или ни у одного из них нет времени начала. Двигать в этом случае нечего, и придумывать
    дату матчу, которому её не назначила лига, стенд не должен.
    """
    upcoming = [
        match.kickoff_at
        for match in matches
        if match.kickoff_at is not None and match.status != "finished"
    ]
    if not upcoming:
        return timedelta()
    return (now + lead) - min(upcoming)


def shift_matches(matches: list[MatchDTO], delta: timedelta) -> list[MatchDTO]:
    """Тот же календарь, сдвинутый на [delta]. Матч без времени начала остаётся без него."""
    if not delta:
        return matches
    return [
        match if match.kickoff_at is None else replace(match, kickoff_at=match.kickoff_at + delta)
        for match in matches
    ]


def shift_details(
    details: dict[str, MatchDetailsDTO], delta: timedelta
) -> dict[str, MatchDetailsDTO]:
    """Протоколы с тем же сдвигом, что и матчи.

    Отдельной функцией, потому что протокол несёт СВОЮ копию матча, и загрузка сыгранного
    тура идёт именно через неё (`apply_match_details`). Сдвинь только список матчей — и
    сыгранные туры остались бы на исходных датах, то есть стенд показывал бы сезон, в котором
    прошлое отстоит от настоящего не на ту величину, что задумано.
    """
    if not delta:
        return details
    return {
        match_id: replace(detail, match=shift_matches([detail.match], delta)[0])
        for match_id, detail in details.items()
    }
