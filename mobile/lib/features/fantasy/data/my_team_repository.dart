import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/api/api_exception.dart';

/// Моя команда в текущей серии: чтение и заведение.
///
/// Кеша у репозитория нет, и это решение kickoff этапа 4, а не упущение.
/// `CacheFirstLoad` показывает сохранённое с плашкой «данные от HH:MM» и
/// догоняет сеть в фоне — для матчей это §3.4, для состава прямой вред:
/// человек правил бы устаревший состав и отправлял его `PUT`, затирая то, что
/// на сервере новее, и чья правка победила, не увидел бы никто. Состав в
/// открытом туре — состояние, которое пользователь сам меняет, а не
/// справочные данные, ради которых правило §3.4 писалось.
class MyTeamRepository {
  /// Создаёт репозиторий.
  MyTeamRepository({required this._api});

  final QflApi _api;

  /// Команда пользователя или `null`, если в этой серии её ещё нет.
  ///
  /// Отсутствие команды — не ошибка загрузки, а первое состояние экрана у
  /// каждого нового пользователя: бэкенд отвечает на него 404 с кодом
  /// `team_not_found` (`views.py:88-92`). Остальные отказы поднимаются
  /// дальше — «серия ещё не началась» и «нет сети» экран показывает
  /// по-разному.
  Future<MyTeam?> fetchMyTeam() async {
    try {
      return await callApi(() => _api.v1.v1FantasyMyTeamRetrieve());
    } on ApiDomainError catch (error) {
      if (error.code == 'team_not_found') return null;
      rethrow;
    }
  }

  /// Заводит команду с именем [name] и возвращает её.
  Future<MyTeam> createTeam(String name) => callApi(
    () => _api.v1.v1FantasyMyTeamCreate(body: TeamName(name: name)),
  );

  /// Меняет эмблему команды и возвращает команду целиком.
  ///
  /// Частичной правкой (`PATCH`), а не записью всей команды: тело на все поля
  /// заставило бы приложение отправлять имя, которого оно в этот момент не
  /// правит, — и правка эмблемы затирала бы переименование, сделанное с
  /// другого устройства.
  ///
  /// Символ и цвет пишутся парой: они выбираются в одном листе, и раздельная
  /// запись означала бы промежуточное состояние «новый символ на старом
  /// цвете», которого пользователь не выбирал.
  Future<MyTeam> setEmblem(EmblemSymbolEnum symbol, EmblemColorEnum color) =>
      callApi(
        () => _api.v1.v1FantasyMyTeamPartialUpdate(
          body: PatchedTeamProfile(emblemSymbol: symbol, emblemColor: color),
        ),
      );

  /// Записывает состав [squad] на открытый тур.
  ///
  /// Тур в теле не называется и назван быть не может: сервер пишет состав в
  /// свой открытый тур (`views.py:257`), и передать другой значило бы дать
  /// клиенту право выбрать, за какой тур он играет.
  Future<SquadUpdated> setSquad(SquadWrite squad) =>
      callApi(() => _api.v1.v1FantasyMyTeamSquadUpdate(body: squad));

  /// Включает фишку [chip] в открытом туре (§4.1).
  ///
  /// Возвращает команду целиком, а не признак успеха: включённая фишка меняет
  /// и `chip`, и `chips_used`, и остаток бесплатных трансферов (Wildcard их не
  /// тратит), — то есть после неё экран всё равно перечитывал бы команду.
  Future<MyTeam> playChip(ChipEnum chip) =>
      callApi(() => _api.v1.v1FantasyMyTeamChipCreate(body: Chip(chip: chip)));

  /// Снимает фишку открытого тура, пока он открыт.
  ///
  /// Отдельным методом, а не `chip: null` в теле: снятие — это `DELETE` того
  /// же пути (`v1_client.dart:158`), и второго способа выразить его в
  /// контракте нет.
  Future<MyTeam> cancelChip() =>
      callApi(() => _api.v1.v1FantasyMyTeamChipDestroy());
}
