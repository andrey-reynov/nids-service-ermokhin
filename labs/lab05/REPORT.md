# ЛР 5. Docker Compose

Ермохин Андрей Алексеевич, ИСТм-23. 16.12.2026.

## Цель

Разворачивать API и PostgreSQL совместно, управлять готовностью, миграциями,
томами и несколькими экземплярами API.

## Ход работы

Docker Compose 2.40.3 в выделенной Ubuntu VM. compose.yaml описывает db/api,
именованный pgdata, db:5432, pg_isready и condition:service_healthy.
API до uvicorn запускает nids.migrate; runner учитывает schema_migrations
и защищает применение файлов транзакционной advisory-блокировкой.
Поэтому новые 003_*.sql применятся и к существующей базе, тогда как простое
docker-entrypoint-initdb.d работает лишь при первом создании пустого PGDATA.


### Гонка и пять запусков

Для воспроизводимости в отдельном override выключен healthcheck и добавлена
задержка старта db8 с. Это управляемое воспроизведение медленного старта,
не утверждение о случайном сбое на обычной машине.

```text
nids-lab05-api-1 Exited (1)
psycopg.OperationalError: connection failed: connection to server at "172.18.0.2", port 5432 failed: Connection refused
```

После возврата базового compose:

```bash
for attempt in {1..5}; do
  docker compose up -d --no-build --wait --wait-timeout 120
  curl -fsS localhost:8000/health
  docker compose down
done
```

Все 5 запусков Healthy, все 5 health вернули model_loaded:true. Миграции 001/002
появились автоматически. Ручной SQL до запуска API не выполнялся.
В отдельном одноразовом api с заменой db на localhost получен Connection refused
к 127.0.0.1 и::1: localhost указывает на сам API-контейнер, не на БД.

### Тома

```text
Successful predictions: 3
before_down: 3
after_down: 3
after_down_v: 0
```

down удаляет контейнеры/сеть, но сохраняет именованный том. down-v удалил его,
после нового up схема создана автоматически, журнал пуст. На рабочем сервере
down-v опаснее: может уничтожить единственный экземпляр данных.

### Масштабирование

```bash
docker compose -f compose.yaml -f compose.scale.yaml up -d --no-build --scale api=3 --wait
docker compose -f compose.yaml -f compose.scale.yaml ps
```

api-1/api-2/api-3 — healthy, динамические порты 32768/32769/32770.
Все три health проверены отдельно, model_loaded:true. БД одна, порт 5432 доступен
только внутри Docker.

```text
NAME               IMAGE                COMMAND                  SERVICE   CREATED          STATUS                    PORTS
nids-lab05-api-1   nids-service:v2      "/bin/sh -c 'python …"   api       11 seconds ago   Up 6 seconds (healthy)    0.0.0.0:32768->8000/tcp, [::]:32768->8000/tcp
nids-lab05-api-2   nids-service:v2      "/bin/sh -c 'python …"   api       11 seconds ago   Up 5 seconds (healthy)    0.0.0.0:32769->8000/tcp, [::]:32769->8000/tcp
nids-lab05-api-3   nids-service:v2      "/bin/sh -c 'python …"   api       11 seconds ago   Up 5 seconds (healthy)    0.0.0.0:32770->8000/tcp, [::]:32770->8000/tcp
nids-lab05-db-1    postgres:16-alpine   "docker-entrypoint.s…"   db        11 seconds ago   Up 11 seconds (healthy)   5432/tcp

```

### Проверка с чистого клона

16 декабря проверил сборку в Ubuntu без готовой модели, CSV и локального окружения. При повторном запуске без образов NIDS и кэша сборки оставался базовый образ PostgreSQL. После docker compose up -d --build --wait обе миграции применились. В пустом журнале после одного POST /predict появилась одна запись. Модель вернула normal с вероятностью атаки 0,0827.

Проверка у однокурсника пока не проведена. Для неё нужно повторить три команды из README на другой машине и зафиксировать результат /health и /predict.

## Контрольные вопросы

1. Compose хранит желаемую структуру системы версионируемым файлом; порядок
   ручных docker run не остаётся устной инструкцией на одной машине.
2. Сервисы находятся по DNS-именам в общей сети, здесь api обращается к db:5432.
3. Обычный depends_on ждёт запуска контейнера, service_healthy — успешной
   проверки готовности; запущенный процесс PostgreSQL может ещё не принимать SQL.
4. Плавающий сбой зависит от нагрузки, прогрева и скорости диска, его труднее
   повторить и сопоставить с причиной. Поэтому в опыте задержка сделана явной.
5. down сохраняет том; down-v его удаляет. Оба опыта выше измерены счётчиком.
6. .env.example описывает обязательные имена без выдачи личных секретов.
7. У API нет собственного постоянного состояния, его копии независимы.
   Несколько несогласованных PostgreSQL не могут писать один PGDATA:
   нужны отдельные механизмы репликации, выбора лидера и согласованности.
8. Внешний порт БД увеличивает поверхность атаки; API достаточно внутренней
   сети, а административный доступ настраивают отдельно.

## Затруднения

Старый fail-open API не падал бы из-за БД при старте: добавлена обязательная
миграция до uvicorn. Это не отменяет fail-open при потере БД уже работающим API.
Для трёх реплик использован !override, требующий Compose>=2.24.4.
