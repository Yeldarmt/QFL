# QFL-W10 — стенд недели и план проверок

Неделя добавляет к стенду **формы клубов картинкой**. Всё остальное — база, вход без SMS, сдвиг
тура, сброс лимитов, запуск прогона — как на неделях 8 и 9 (`../QFL-W8/TEST-PLAN.md`,
`../QFL-W9/TEST-PLAN.md`); здесь только то, что добавила или изменила неделя 10.
Обновлено: 2026-09-22. Файл пополняется по мере закрытия этапов.

## Формы клубов на стенде

Рендеры формы у нас есть у всех шестнадцати клубов, но в виде, **непригодном для газона**:
JPEG 665×800 на белом фоне. На карточке состава футболка стоит на плитке поверх поля (снимок
FPL `17.14.40.jpg`), и файл без альфа-канала дал бы там белый прямоугольник вместо формы.

Раскладка идёт в два шага: конвертация — **вне репозитория**, копирование и ссылки — командой.
Так решено на kickoff этапа 2: ради шестнадцати файлов в репозиторий не заводятся ни
зависимость на обработку картинок, ни свой декодер (CLAUDE.md, «не добавлять зависимость, если
задача решается двадцатью строками»).

### Шаг 1. Конвертация JPEG → PNG с прозрачностью (разовая, вне репозитория)

Исходники — у заказчика (`~/Desktop/clubs-home-kit/kit-<клуб>.jpg`), **удалению не подлежат**:
собраны вручную и повторно ниоткуда не берутся.

```bash
# Каталог-источник должен лежать ВНУТРИ backend/ — только он виден контейнеру.
mkdir -p backend/media/kits-jpg && cp ~/Desktop/clubs-home-kit/*.jpg backend/media/kits-jpg/
# Скрипт и таблица — ниже в этом файле; выпишите их в эти два файла.
$EDITOR backend/media/kits_to_png.py backend/media/kits_map.txt
# Pillow ставится разово в живой контейнер и в requirements НЕ добавляется.
docker compose exec -T web pip install pillow
docker compose exec -T web python /app/media/kits_to_png.py \
    /app/media/kits-jpg /app/media/kits-source /app/media/kits_map.txt
rm -rf backend/media/kits-jpg backend/media/kits_to_png.py backend/media/kits_map.txt
```

Что делает скрипт и почему именно так:

- **Фон снимается заливкой ОТ КРАЁВ, а не по цвету.** Белое есть и внутри футболок — воротник
  и полосы «Кызылжара», надписи «Астаны», — и глобальный key-out пробил бы в них дыры.
- **Второй проход снимает мягкую тень** под футболкой: она светлее рубашки, но темнее порога
  фона, и на зелёном газоне осталась бы серым пятном. Условие двойное — светлая И бесцветная;
  насыщенная ткань под него не попадает, а тёмный контур футболки заливку внутрь не пускает.
- **Ширина 256 px.** Карточка показывает футболку примерно в 64 логических точки, это
  четырёхкратная плотность. Исходные 665×800 стоили бы 300 КБ на клуб — четыре с половиной
  мегабайта на один экран состава.

Результат замера 2026-09-22: 16 файлов, 50–95 КБ каждый, 1,1 МБ суммарно.

<details>
<summary><code>kits_to_png.py</code> — сам скрипт (в репозиторий не кладётся, живёт здесь)</summary>

```python
"""Разовая конвертация рендеров формы: JPEG на белом → PNG с прозрачностью.

Живёт ВНЕ репозитория (решение 4 kickoff этапа 2 недели 10). Фон убирается заливкой ОТ КРАЁВ,
а не по цвету: белое есть и внутри футболок (воротник «Кызылжара», надписи «Астаны»), и
глобальный key-out пробил бы в них дыры.
"""

import sys
from collections import deque
from pathlib import Path

from PIL import Image

# Порог «это фон»: у рендеров фон чистый 255, но JPEG оставляет вокруг контура ореол.
BACKGROUND_MIN = 236
# Мягкий край: пиксель на границе с фоном тем прозрачнее, чем он светлее.
EDGE_MIN = 200
# Ширина готовой картинки в пикселях.
CARD_WIDTH = 256
# Второй проход — мягкая тень под футболкой: она светлее рубашки, но темнее порога фона, и
# на зелёном газоне осталась бы серым пятном. Снимается по двум признакам сразу: светлая И
# бесцветная (каналы почти совпадают). Насыщенная ткань под условие не попадает, а тёмный
# контур футболки заливку внутрь не пускает.
SHADOW_MIN = 176
SHADOW_CHROMA_MAX = 16

src_dir, dst_dir, mapping_file = (Path(a) for a in sys.argv[1:4])
dst_dir.mkdir(parents=True, exist_ok=True)
mapping = dict(
    line.split() for line in mapping_file.read_text().splitlines() if line and not line.startswith("#")
)

for slug, external_id in sorted(mapping.items()):
    image = Image.open(src_dir / f"{slug}.jpg").convert("RGBA")
    width, height = image.size
    pixels = image.load()

    background = bytearray(width * height)
    queue = deque()
    for x in range(width):
        for y in (0, height - 1):
            queue.append((x, y))
    for y in range(height):
        for x in (0, width - 1):
            queue.append((x, y))

    def flood(seeds, fits):
        queue = deque(seeds)
        while queue:
            x, y = queue.popleft()
            if not (0 <= x < width and 0 <= y < height) or background[y * width + x]:
                continue
            r, g, b, _ = pixels[x, y]
            if not fits(r, g, b):
                continue
            background[y * width + x] = 1
            queue.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))

    flood(queue, lambda r, g, b: min(r, g, b) >= BACKGROUND_MIN)
    # Затравка второго прохода — соседи уже снятого фона: сами пиксели фона заливка
    # пропускает как пройденные, и seed из них не сдвинул бы её ни на шаг.
    flood(
        [
            (x + dx, y + dy)
            for y in range(height)
            for x in range(width)
            if background[y * width + x]
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
        ],
        lambda r, g, b: min(r, g, b) >= SHADOW_MIN
        and max(r, g, b) - min(r, g, b) <= SHADOW_CHROMA_MAX,
    )

    for y in range(height):
        for x in range(width):
            r, g, b, _ = pixels[x, y]
            if background[y * width + x]:
                pixels[x, y] = (r, g, b, 0)
                continue
            touches_background = any(
                0 <= x + dx < width
                and 0 <= y + dy < height
                and background[(y + dy) * width + x + dx]
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
            )
            light = min(r, g, b)
            if touches_background and light > EDGE_MIN:
                # Ореол JPEG вокруг контура: чем светлее пиксель, тем меньше в нём футболки.
                pixels[x, y] = (r, g, b, int(255 * (BACKGROUND_MIN - light) / (BACKGROUND_MIN - EDGE_MIN)))

    # Карточка состава показывает футболку в 64 логических точки (снимок FPL): 256 px —
    # четырёхкратная плотность. Исходные 665×800 стоили бы 300 КБ на клуб, то есть
    # четыре с половиной мегабайта на один экран состава.
    image = image.resize((CARD_WIDTH, round(height * CARD_WIDTH / width)), Image.LANCZOS)

    out = dst_dir / f"{external_id}.png"
    image.save(out, optimize=True)
    print(f"{slug}.jpg -> {out.name} ({out.stat().st_size // 1024} КБ)")
```

</details>

### Таблица соответствия (`kits_map.txt`)

Имя рендера у заказчика — латиница клуба, а команда раскладки ждёт **идентификаторы
источника**. У пяти клубов из шестнадцати эти написания расходятся, поэтому таблица ведётся
руками и проверяется глазами — сопоставление по имени однажды надело бы форму «Жетысу» на
«Женис».

```
# рендер заказчика -> идентификатор клуба у источника (mock/kff)
kit-kairat 13
kit-zhetysu 45
kit-caspiy 47
kit-atyrau 49
kit-aktobe 51
kit-ordabasy 81
kit-kyzylzhar 87
kit-tobol 90
kit-astana 91
kit-zhenis 92
kit-elimai 93
kit-kaysar 94
kit-ulytau 293
kit-altay 295
kit-okzhetpes 318
kit-irtysh 595
```

### Шаг 2. Раскладка под стенд (повторяемая)

```bash
docker compose exec -T web python manage.py seed_team_kit_images --source media/kits-source
# или: make seed-kit-images
```

Команда копирует файлы в `backend/media/mock/kits/` и проставляет `Team.kit_image_url`; она
идемпотентна. После `seed_mock` повторять её НЕ нужно: поле заведено мимо ingest и переживает
синхронизацию (тест `test_sync_does_not_wipe_the_kit_image`). Повторять раскладку нужно после
**пересоздания базы** и после смены `QFL_MOCK_MEDIA_BASE_URL` — сменили платформу прогона,
значит ссылки в базе указывают на чужой хост.

`seed_mock_media` формы **не трогает**: заглушки рисуются в `mock/players/` и `mock/teams/`,
формы лежат третьей папкой. Грабля недели 9 — перерисовка заглушек поверх настоящих файлов —
здесь закрыта раскладкой в отдельный каталог и проверяется тестом.

### Проверка на стенде

```bash
curl -s localhost:8000/api/v1/teams/ | python3 -m json.tool | grep -m2 kit_
curl -s localhost:8000/api/v1/config/ | python3 -m json.tool | grep kit_images
curl -s -o /dev/null -w "%{http_code} %{size_download}\n" localhost:8000/media/mock/kits/13.png
```

Ожидается: непустые `kit_primary_color`/`kit_secondary_color` у каждого клуба, непустой
`kit_image_url` у шестнадцати, `club_kit_images_enabled: true`, файл отдаётся с кодом 200.

### Рубильник

`QFL_CLUB_KIT_IMAGES_ENABLED=false` в `.env` + перезапуск `web` (переменные читаются при
старте) — ссылка обязана **исчезнуть из ответа API**, а не спрятаться на клиенте. Цвета формы
при этом остаются непустыми: карточка красится ими, и это не запасной путь, а основа.

Флаг выключается перед публикацией в сторах (§5.2): права на рендеры со спонсорами — включая
букмекера на форме «Кайрата» — не получены.

## Критерии приёмки этапов недели

### Этап 2 — форма клуба картинкой

- [x] рубильник выключен → ссылка пуста в ответе API, а не скрыта на клиенте
- [x] у клуба нет картинки → отдаются цвета, карточка остаётся собой
- [x] администратор поменял форму в админке → изменение видно без релиза (поле правится в
      `TeamAdmin`, синхронизация его не затирает)
- [x] картинка разложена под стенд → PNG с прозрачным фоном, на зелёном поле видна футболка
- [x] рецепт повторной раскладки описан здесь (грабля недели 9)
- [x] сериализатор изменён → схема и Dart-клиент перегенерированы в том же коммите (§11)
