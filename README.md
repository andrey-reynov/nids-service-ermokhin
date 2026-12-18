# nids-service-ermokhin

[![CI](https://github.com/andrey-reynov/nids-service-ermokhin/actions/workflows/ci.yml/badge.svg)](https://github.com/andrey-reynov/nids-service-ermokhin/actions/workflows/ci.yml)

Сервис оценивает вероятность атаки по параметрам соединения. Модель и генератор взяты из шаблона курса. API доступен через FastAPI, предсказания сохраняются в PostgreSQL.

## Старт в три команды

Понадобятся Git, Docker и Compose 2.24.4 или новее. В Bash выполните:

```bash
git clone https://github.com/andrey-reynov/nids-service-ermokhin.git && cd nids-service-ermokhin
(umask 077 && echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)" > .env)
docker compose up -d --build --wait
```

Откройте [Swagger UI](http://localhost:8000/docs) или проверьте `curl -fsS localhost:8000/health`. В /predict можно отправить пример из формы. API ждёт готовности db и применяет SQL-миграции. Порт базы с хоста недоступен. Переменные POSTGRES_DB и POSTGRES_USER по умолчанию равны nids. Пароль задаётся только при первом запуске базы. Compose формирует DATABASE_URL и задаёт MODEL_DIR и MIGRATIONS_DIR в контейнере.

Команда `docker compose down` остановит стек с сохранением данных. Для трёх экземпляров API используйте `docker compose -f compose.yaml -f compose.scale.yaml up -d --scale api=3 --wait`. Назначенные порты покажет `docker compose ps`.

Далее приведены независимые способы запуска. Перед сменой варианта освободите порт 8000.

## Как запустить

Из папки проекта в Ubuntu/WSL:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python data/make_dataset.py
python -m nids.train
uvicorn nids.api:app --app-dir src --reload
```

После запуска откроем `http://localhost:8000/docs`. Там можно посмотреть
доступные запросы и попробовать отправить данные.

В Windows PowerShell окружение создаём командой `python -m venv .venv`,
а активируем через `.\.venv\Scripts\Activate.ps1`. Остальные команды
после активации остаются такими же.

## Как проверить, что сервис отвечает

После запуска сервера откроем второй терминал:

```bash
curl http://localhost:8000/health
```

В Windows PowerShell используем `curl.exe http://localhost:8000/health`.
В ответе смотрим поля `status` и `model_loaded`. После обучения и загрузки
модели ожидаем `status: "ok"` и `model_loaded: true`. Если получили
`status: "degraded"`, сервер работает, но модель ещё не загружена.
В таком состоянии `/predict` вернёт 503: нужно обучить модель и перезапустить сервер.

## Структура

```
data/make_dataset.py    генератор учебного набора соединений
src/nids/features.py    описание признаков и препроцессор
src/nids/train.py       обучение, сохранение модели и паспорта
src/nids/api.py         HTTP-сервис
src/nids/schemas.py     контракт API
tests/                  контрактные тесты и тесты признаков
artifacts/              сюда попадают model.joblib и metadata.json
```

## Тесты

Из корня проекта с активным окружением:

```bash
python -m pytest
```

Тесты проверяют обработку признаков и контракт API. Модель для них обучается
во временном каталоге, поэтому отдельно запускать `train` перед тестами не нужно.
Итог запуска смотрим в терминале: при успешной проверке нет failed или errors.

## Качество модели

На сгенерированных данных (20 000 записей, seed 42):

| Метрика | Значение |
|---|---|
| accuracy | 0,92 |
| precision | 0,98 |
| recall | 0,85 |

Recall заметно ниже precision, и это не дефект. В наборе есть класс
медленных скрытных атак, которые по имеющимся признакам неотличимы от
обычного трафика — примерно их модель и пропускает. Для детектора вторжений
такое соотношение — предмет отдельного инженерного разговора, а не повод
крутить гиперпараметры.

## Переменные окружения

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `MODEL_DIR` | `artifacts` | где искать `model.joblib` |

Понадобится в цикле 4, когда артефакты переедут в том контейнера.

## Статистика CSV

После генерации данных выполните `scripts/stats.sh data/connections.csv`. Скрипт находит колонку label и выводит число строк и распределение классов. Для повторения окружения используйте `python -m pip install -c requirements.lock -e ".[dev]"`.

## Запуск в контейнере

```bash
docker build -t nids-service:v2 .
docker run --rm -p 127.0.0.1:8000:8000 nids-service:v2
```

В другом терминале выполните `curl -fsS http://localhost:8000/health`. Модель обучается при сборке. Для замены модели можно подключить каталог с model.joblib и metadata.json через `-v "$PWD/models:/models:ro" -e MODEL_DIR=/models` перед именем образа.

## Журнал PostgreSQL

Создайте локальную базу и задайте DATABASE_URL в окружении API. Без этой переменной журнал отключён. Для примера в Bash с PostgreSQL 16 и активным окружением Python:

```bash
export POSTGRES_PASSWORD=$(openssl rand -hex 24)
docker run -d --name nids-pg -p 127.0.0.1:5432:5432 -e POSTGRES_PASSWORD -e POSTGRES_USER=nids -e POSTGRES_DB=nids postgres:16-alpine
export DATABASE_URL="postgresql://nids:$POSTGRES_PASSWORD@127.0.0.1:5432/nids"
until docker exec nids-pg pg_isready -U nids; do sleep 1; done
python -m nids.migrate
uvicorn nids.api:app --app-dir src
```

В другом терминале после генерации CSV выполните `python scripts/load.py --count 500`, затем `docker exec -i nids-pg psql -U nids -d nids < scripts/analytics.sql`. При недоступной базе API возвращает результат и пишет предупреждение без строки подключения.

## Проверка и выпуск

В каждом PR выполняются Ruff и pytest, включая порог F1 ≥ 0,85. После слияния в main Docker-образ проходит проверку API, сканирование Trivy и интеграционный тест с PostgreSQL. При HIGH или CRITICAL публикация прерывается. Тег образа совпадает с полным SHA коммита в main.

```bash
docker run --rm -p 127.0.0.1:8000:8000 ghcr.io/andrey-reynov/nids-service-ermokhin-api:$(git rev-parse HEAD)
```

Команда рассчитана на успешно опубликованную версию. В другом терминале выполните `python scripts/smoke_api.py`.
