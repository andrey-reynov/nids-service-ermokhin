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
