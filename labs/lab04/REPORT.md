# ЛР 4. PostgreSQL и журнал предсказаний

Ермохин Андрей Алексеевич, ИСТм-23. Дата выполнения: 16.12.2026.

## Цель

Сохранить историю предсказаний, исследовать её SQL-запросами и проверить
поведение сервиса при отказе БД и добавлении индекса.

## Ход работы

Окружение: выделенная Ubuntu Server VM, Docker 29.1.3, PostgreSQL 16.16.

```bash
docker run -d --name nids-lab04-db --network nids-lab04 --network-alias db --env-file "$HOME/.nids-lab04.env" -v nids-lab04-data:/var/lib/postgresql/data postgres:16-alpine
docker exec -i nids-lab04-db psql -v ON_ERROR_STOP=1 -U nids -d nids < migrations/001_create_predictions.sql
python scripts/load.py --count 500
# Successful predictions: 500
```

DATABASE_URL передаётся закрытым env-файлом; реальный пароль не попадает в Git.
БД доступна API по сети Docker, порт 5432 на хост не публикуется.
Схема содержит identity id, timestamptz, версию модели, основные признаки,
полный JSONB, класс, вероятность и response_ms. Последнее — время вычисления
предсказания перед записью в БД, без HTTP и самой вставки.

### Шесть SQL-запросов

Исходный файл [analytics.sql](../../scripts/analytics.sql).

```sql
-- 1. Общее число предсказаний и доля атак.
SELECT count(*) AS total,
       round(avg((prediction = 'attack')::int), 4) AS attack_share
FROM predictions;

-- 2. Распределение классов по протоколам.
SELECT protocol_type,
       count(*) FILTER (WHERE prediction = 'attack') AS attacks,
       count(*) FILTER (WHERE prediction = 'normal') AS normal
FROM predictions GROUP BY protocol_type ORDER BY protocol_type;

-- 3. Запросы по часам за последние сутки.
SELECT date_trunc('hour', created_at) AS hour, count(*) AS requests
FROM predictions WHERE created_at >= now() - interval '24 hours'
GROUP BY hour ORDER BY hour;

-- 4. Вероятности отдельно по классам.
SELECT prediction, avg(probability) AS mean, min(probability), max(probability)
FROM predictions GROUP BY prediction ORDER BY prediction;

-- 5. Пять сервисов с максимальной долей атак, минимум 10 запросов.
SELECT service, count(*) AS requests,
       avg((prediction = 'attack')::int) AS attack_share
FROM predictions GROUP BY service HAVING count(*) >= 10
ORDER BY attack_share DESC, service LIMIT 5;

-- 6. Перцентили времени в миллисекундах.
SELECT percentile_cont(ARRAY[0.50, 0.95, 0.99])
       WITHIN GROUP (ORDER BY response_ms) AS percentiles_ms FROM predictions;
```

```text
 total | attack_share
-------+--------------
   500 |       0.4220
(1 row)

 protocol_type | attacks | normal
---------------+---------+--------
 icmp          |      29 |      8
 tcp           |     162 |    233
 udp           |      20 |     48
(3 rows)

          hour          | requests
------------------------+----------
 2026-12-16 07:00:00+00 |      500
(1 row)

 prediction |        mean         |  min   |  max
------------+---------------------+--------+--------
 attack     |  0.9614308056872038 | 0.5008 |      1
 normal     | 0.12753667820069203 | 0.0498 | 0.4995
(2 rows)

 service | requests |      attack_share
---------+----------+------------------------
 telnet  |       43 | 0.88372093023255813953
 ssh     |       51 | 0.60784313725490196078
 ftp     |       58 | 0.56896551724137931034
 other   |       64 | 0.53125000000000000000
 smtp    |       52 | 0.28846153846153846154
(5 rows)

                      percentiles_ms
-----------------------------------------------------------
 {15.510603999700834,35.117134799884276,40.81277812976153}
(1 row)

```

1. Всего 500, доля атак 0,4220: модель отнесла 211 запросов к attack.
2. По протоколам attack/normal: icmp 29/8, tcp 162/233, udp 20/48.
   В абсолютном числе атак больше всего tcp, но доля выше у icmp.
3. Все 500 запросов попали в час 2026-12-16 07:00 UTC; это короткий нагрузочный
   опыт, а не история суток наблюдения.
4. attack: среднее 0,96143, min0,5008, max1; normal: среднее 0,12754,
   min0,0498, max0,4995. probability — вероятность attack, поэтому низкое
   значение для normal ожидаемо.
5. Топ по доле атак: telnet 43 запроса/0,88372; ssh 51/0,60784;
   ftp 58/0,56897; other 64/0,53125; smtp 52/0,28846. Все прошли HAVING>=10.
6. p50/p95/p99: 15,511/35,117/40,813 мс. Это время инференса в данной VM.

### Индекс

```sql
EXPLAIN ANALYZE SELECT * FROM predictions
WHERE created_at > now() - interval '1 minute';
```

До 002: Seq Scan, actual 0,003..0,061, 500 строк, Execution 0,085 мс.
После 002: Seq Scan, actual 0,004..0,051, 500 строк, Execution 0,073 мс.

```text
                                                 QUERY PLAN
------------------------------------------------------------------------------------------------------------
 Seq Scan on predictions  (cost=0.00..46.28 rows=310 width=232) (actual time=0.003..0.061 rows=500 loops=1)
   Filter: (created_at > (now() - '00:01:00'::interval))
 Planning Time: 0.411 ms
 Execution Time: 0.085 ms
(4 rows)

```

```text
                                                 QUERY PLAN
------------------------------------------------------------------------------------------------------------
 Seq Scan on predictions  (cost=0.00..38.75 rows=167 width=232) (actual time=0.004..0.051 rows=500 loops=1)
   Filter: (created_at > (now() - '00:01:00'::interval))
 Planning Time: 0.498 ms
 Execution Time: 0.073 ms
(4 rows)

```
Индекс не выбран: таблица мала и диапазон выбирает всю её текущую историю.
Небольшое отличие времени объяснимо шумом и прогретым кэшем; приписывать его
работе индекса неправильно. enable_seqscan не отключался.

### Отказ и сохранность

```bash
docker stop nids-lab04-db
python scripts/load.py --count 1
# Successful predictions: 1
docker logs nids-lab04-api
# prediction_log_unavailable: OperationalError
```

API вернул HTTP 200; не удалось записать только журнал. При повторном создании
БД с тем же именованным томом сохранилось 500 строк. Отдельная lab_marker,
созданная без явного -v, исчезла после удаления контейнера с его анонимным томом
и создания нового. Mounts показал, что postgres 16 сам объявляет анонимный VOLUME.
Старый анонимный том автоматически новому контейнеру не назначается.

## Ответы на контрольные вопросы

1. WHERE отбирает строки до группировки, HAVING — группы после вычисления
   агрегатов. В запросе топа используется HAVING count(*)>=10; перенести этот
   агрегат прямо в WHERE того же SELECT нельзя, возможна переработка подзапросом.
2. Именованный том даёт устойчивое имя данным вне жизненного цикла контейнера.
   Без явного тома новый postgres 16 создаёт новый анонимный том, старые данные
   не подхватываются. Удаление тома действительно уничтожает данные опыта.
3. Разным средам нужны разные DSN, а секреты не должны храниться в истории Git.
4. Версия модели связывает поведение с конкретным артефактом; без неё нельзя
   отделить изменение входного трафика от последствий обновления модели.
5. EXPLAIN ANALYZE действительно выполняет запрос и показывает фактические
   времена/строки. Seq Scan читает таблицу последовательно, Index Scan находит
   подходящие адреса через индекс и читает нужные строки.
6. Индекс стоит места и вставок; на маленькой таблице или низкой селективности
   последовательное чтение может быть дешевле. В опыте выбраны все 500 строк.
7. Предсказание не является правильным ответом. Для accuracy/F1 нужен независимый
   истинный label, согласованный с записью предсказания и правилами оценки.
8. Миграция версионируется и повторяется в другой среде; ручной ALTER остаётся
   локальным изменением, которое легко забыть.

Предсказание приоритетнее журнала для сервиса обнаружения сетевых аномалий:
сбой наблюдаемости не должен лишать его основной функции. Обратный приоритет
у финансовой операции, где подтверждение без устойчивого аудита недопустимо.
TIMESTAMPTZ хранит момент времени независимо от отображаемого часового пояса;
timestamp без пояса не позволяет однозначно связать события разных машин.


## Затруднения

На 500 строках индекс не изменил план; это допустимый результат, объяснённый
селективностью, а не исправленный принуждением планировщика. Первые curl до
готовности API получали reset: добавлено ожидание health. Вывод терминала
сохранён текстом, а не снимками. Пароль генерировался локально без set-x.
