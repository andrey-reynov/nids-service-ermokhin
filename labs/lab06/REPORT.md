# ЛР6. Непрерывная интеграция и доставка

Ермохин Андрей, ИСТм-23. 18.12.2026.

## Цель

Проверять изменения до слияния, отслеживать качество классификации и выпускать образ, который можно скачать и запустить по SHA коммита.

## Проверки и кэш

В [PR №7](https://github.com/andrey-reynov/nids-service-ermokhin/pull/7) добавил workflow с Python 3.12. Команды `ruff check .` и `pytest -q` выполняются при каждом pull_request и push в main. Замеры приведены для job test без ожидания runner.

| Условия | Время test | Установка пакетов |
|---|---:|---:|
| [Без кэша](https://github.com/andrey-reynov/nids-service-ermokhin/actions/runs/50268584238) | 32 с | 23 с |
| [Первое заполнение](https://github.com/andrey-reynov/nids-service-ermokhin/actions/runs/50268762899/attempts/1) | 40 с | 19 с |
| [Повтор того же SHA](https://github.com/andrey-reynov/nids-service-ermokhin/actions/runs/50268762899/attempts/2) | 44 с | 25 с |

При повторе setup-python вывел `Cache restored successfully`. Ускорения серии не наблюдалось. pip повторно устанавливает зависимости, а тест обучает модель с нуля. Один прогон на разных runner не позволяет оценить среднее время.

![Проверка PR 7](pr7.png)

## Качество модели

Тест читает metadata.json после обучения на 20 000 строках. В отдельной копии оставил в ColumnTransformer только duration. Запустил `python -m pytest -q`.

```text
E   AssertionError: Model quality regression: F1=0.7633, required >= 0.85
FAILED tests/test_model_quality.py::test_f1_at_least_085
1 failed, 19 passed, 1 warning in 4.01s
```

Контракт API и работа с БД сохранились. Их проверкам достаточно допустимой формы ответа и поведения на отдельных примерах. После восстановления признаков F1 составила 0,9106, все 20 тестов прошли.

## Защита main

Включил обязательный PR, актуальность ветки и успешный test, в том числе для администраторов. В [PR №8](https://github.com/andrey-reynov/nids-service-ermokhin/pull/8) временно потребовал F1 больше единицы. В первом запуске Ruff остановился на слишком длинной строке. После сокращения текста ошибки [pytest](https://github.com/andrey-reynov/nids-service-ermokhin/actions/runs/50269430171) показал:

```text
AssertionError: Model quality regression: F1=0.9106, expected > 1.0
1 failed, 19 passed, 1 warning in 2.16s
```

![Падение теста](pr8-real.png)

Состояние слияния проверил через `gh pr view 8 --json mergeStateStatus,statusCheckRollup,headRefOid,url`. Ниже снимок сохранённого вывода GitHub CLI с полями проверки. При FAILURE слияние имело статус BLOCKED.

![Ответ GitHub CLI для коммита 83494f9](pr8-status.png)

Вернул MIN_F1 = 0.85. [Исправленная версия](https://github.com/andrey-reynov/nids-service-ermokhin/actions/runs/50269746751) прошла проверки за 43 секунды, после чего PR удалось слить.

![Успешная проверка](pr8-ok.png)

## Сборка и доставка

Job build запускается после test. Для публикации используется GITHUB_TOKEN с packages: write. В ходе сборки проверяются запуск без root, F1, /health и /predict. Trivy сохраняет JSON. Скрипт проверки останавливает выпуск при HIGH, CRITICAL или некорректном формате отчёта. Далее Compose проверяет миграции и запись предсказания. После push workflow удаляет локальный тег, скачивает образ и повторяет проверку HTTP.

На Ubuntu повторная сборка Alpine заняла 6 мин 53 с. Отдельный стек применил обе миграции, обработал 500 запросов и распознал 211 атак. В режиме масштабирования три контейнера API и PostgreSQL получили статус healthy.

В первом запуске запись в прежний пакет завершилась ошибкой `permission_denied: write_package`. После [изменения имени пакета](https://github.com/andrey-reynov/nids-service-ermokhin/pull/9) [запуск 50270702421](https://github.com/andrey-reynov/nids-service-ermokhin/actions/runs/50270702421) прошёл полностью. В Trivy получено LOW 2, MEDIUM 10, HIGH 0, CRITICAL 0. Проблемы зависимостей нужно отслеживать и исправлять обновлением пакетов и базового образа с повторным сканированием.

[Пакет API](https://github.com/andrey-reynov/nids-service-ermokhin/pkgs/container/nids-service-ermokhin-api)

![Образ в GitHub Packages](package.png)

```bash
image=ghcr.io/andrey-reynov/nids-service-ermokhin-api:586938166a9cf6042a024e0061e740061c03bcc3
docker pull "$image"
docker run -d --name nids-check -p 127.0.0.1:8000:8000 "$image"
curl -fsS --retry 20 --retry-connrefused localhost:8000/health
python scripts/smoke_api.py
docker stop nids-check
```

Контрольная сумма манифеста совпала при отправке и повторном скачивании. После старта скачанного образа проверка подтвердила model_loaded=true, запрос /predict вернул:

```text
Digest: sha256:38bb82d2b76f0a4cee0de054af3d5e9d3b18e10855d50c4de851715d53da56d0
{"prediction": "normal", "probability": 0.0827, "model_version": "0.1.0"}
```


## Затруднения

В Alpine scikit-learn собирался из исходников, поэтому в сборочную стадию добавлен build-base. На машине с двумя ядрами компиляция заняла большую часть сборки. После открытия порта uvicorn может ещё не отвечать, поэтому проверка готовности повторяет запрос с ограничением времени.

## Контрольные вопросы

1. Чистый runner не имеет локальных неотслеживаемых пакетов/модели разработчика;
   успешная сборка проверяет полноту описанного окружения. Она не доказывает
   отсутствие всех ошибок и не заменяет эксплуатационную проверку.
2. needs задаёт зависимость: build стартует после успешного test. Без неё можно
   опубликовать образ раньше, чем тесты обнаружат ошибку.
3. Предсказание зависит от обучения; контракт проверяет поля, типы и диапазоны,
   сохраняя смысл при допустимом переобучении. Правильность статистики — иной тест.
4. Порог ловит ухудшение полезности модели при формально исправном API.
   Оставление одного duration фактически прошло 19 тестов и провалило F1.
5. Порог берётся из требований и измерений на независимой выборке с учётом
   вариации. Слишком высокий делает CI нестабильным, низкий пропускает деградацию.
   Здесь0,85 задан методичкой, базовый результат 0,9106 оставляет запас.
6. GITHUB_TOKEN ограничен временем job и permissions. PAT — долго живущий секрет,
   который нужно хранить, отзывать и менять; он не нужен для этого workflow.
7. SHA связывает тег с исходной версией; latest перезаписывается и теряет эту
   связь. Сам тег SHA технически тоже можно перезаписать, digest фиксирует байты
   ещё надёжнее; для воспроизводимости полезны оба.
8. Без защиты CI показывает проблему, но человек может проигнорировать её и
   слить код. Поэтому польза есть как обратная связь, но обязательного барьера нет.
