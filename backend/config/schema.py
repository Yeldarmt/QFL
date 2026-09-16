"""Имена перечислений в контракте.

`drf-spectacular` выводит имя перечисления из имени поля, и до недели 5 поле `status` было
в схеме одно — матча. С появлением статуса тура серии и статуса самой серии генератор
перестал различать три набора по имени и развёл их хешем: `StatusEnum` матча стал
`Status6ddEnum`. Для контракта это переименование класса `Status`, уже сгенерированного в
Dart-клиенте недели 3, — то есть правка, которую заметит только сборка приложения.

Наборы вынесены сюда переменными, а не указаны в настройках путями вида
`apps.matches.models.Match.Status.choices`: `ENUM_NAME_OVERRIDES` резолвит строку через
`import_string`, который делит путь на модуль и один атрибут и во вложенный класс зайти не
может. Импорт здесь ленивый — модуль читается на генерации схемы, когда приложения уже
загружены.
"""

from apps.catalog.models import PlayerAvailability
from apps.fantasy.availability import Origin
from apps.fantasy.models import FantasyRound, FantasySeries
from apps.matches.models import Match

MATCH_STATUS = Match.Status.choices
FANTASY_ROUND_STATUS = FantasyRound.Status.choices
FANTASY_SERIES_STATUS = FantasySeries.Status.choices
# Четвёртый набор с полем `status` — без имени здесь генератор снова развёл бы их хешем.
AVAILABILITY_STATUS = PlayerAvailability.Status.choices
AVAILABILITY_ORIGIN = Origin.choices
