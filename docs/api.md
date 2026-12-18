# Интерфейс сервиса

## HTTP

При старте `lifespan` вызывает `load_model`. Функция читает model.joblib и metadata.json из MODEL_DIR. Версию берёт `_model_version` из паспорта модели.

- `GET /health` вызывает `health()`. Проверяйте поле model_loaded. При отсутствии модели HTTP 200 сопровождается статусом degraded.
- `POST /predict` вызывает `predict(connection)`. Формат входного объекта Connection показан в /docs. Неверные значения возвращают 422, отсутствие модели даёт 503. В ответе probability означает вероятность атаки даже при prediction=normal. Порог attack равен 0,5.
- `log_prediction(features, result, elapsed_ms)` сохраняет результат и время вычисления в PostgreSQL. Если DATABASE_URL отсутствует или запись не удалась, функция возвращает False, а клиент получает предсказание.

## Обучение и хранение

`split_xy` отделяет label, `build_preprocessor` задаёт кодирование категорий и масштабирование чисел. `to_frame` преобразует один запрос в строку с тем же порядком полей. `build_model` объединяет преобразования и классификатор. `train` сохраняет модель и метрики, `file_digest` вычисляет контрольную сумму. Команда `python -m nids.train` запускает обучение через main.

В `python -m nids.migrate` функция main читает переменные окружения и вызывает `migrate(directory, url)`. SQL-файлы применяются в порядке номеров под транзакционной блокировкой. Список применённых имён хранится в schema_migrations. При ошибке транзакция откатывается.

## Командные проверки

- `scripts/stats.sh` считает классы по столбцу label в CSV генератора.
- `scripts/load.py --count 500` отправляет воспроизводимую выборку, `--url` задаёт адрес API.
- `scripts/smoke_api.py --url http://localhost:8000` проверяет статус, класс, вероятность и версию на одном запросе.
- `scripts/check_vulnerabilities.py trivy-results.json` проверяет структуру отчёта и прерывает выпуск при HIGH или CRITICAL.
