# Настройка автоматического сбора реальных данных (24/7 бесплатно)

## Как устроен сбор

Система собирает **только реальные цены** без случайной генерации и разделена на два бесплатных уровня:

1. **Tier 1 — Travelpayouts Data API v3** (`mode=travelpayouts`):
   - Запрашивает по 2–3 календарных месяца вперёд для каждого из 12 маршрутов РК (`24–36` запросов за запуск, лимит API — 600 запросов/мин).
   - Сохраняет дневные минимальные цены из кэша поисков пользователей Aviasales.kz (окно свежести 48 часов) и отсеивает повторные дубликаты.
2. **Tier 2 — SerpApi Google Flights** (`mode=serpapi`, опционально):
   - Опрашивает прямые рейсы (ответ может быть кеширован) по 4 ключевым маршрутам (`ALA→NQZ`, `NQZ→ALA`, `ALA→CIT`, `ALA→SCO`) на 2 ближайшие фиксированные даты вылета (понедельники/пятницы).
   - Время наблюдения берётся из `search_metadata.created_at`, если указан UTC или явное смещение; при отсутствии корректного времени оно остаётся неизвестным. Признак `is_cached=true` обозначает возможность кеширования. Принудительный обход кеша не включается.
   - Расход при запуске 1 раз в сутки (`SERPAPI_MAX_REQUESTS_PER_RUN=8`): `8 × 30 = 240` запросов/мес (укладывается в бесплатный тариф 250/мес) или при 2 запусках в день уменьшите `SERPAPI_MAX_REQUESTS_PER_RUN=4`.

---

## Запуск 24/7 через GitHub Actions + облачный PostgreSQL (за 3 минуты)

1. **База данных (бесплатно):** создайте проект в **Neon.tech** или **Supabase** и скопируйте строку подключения PostgreSQL (`postgresql+psycopg2://...`).
2. **Ключи провайдеров (бесплатно):**
   - Получите API-токен в личном кабинете **Travelpayouts**.
   - *(Опционально)* Получите бесплатный ключ на **SerpApi** (250 поисков/мес).
3. **Секреты в GitHub:** откройте репозиторий → `Settings` → `Secrets and variables` → `Actions` и добавьте:
   - `DATABASE_URL` — строка подключения к Neon / Supabase (если не указывать, GitHub Actions сохранит файл `collected_airfares.sqlite3` в Artifacts на 90 дней).
   - `TRAVELPAYOUTS_TOKEN` — ваш токен Travelpayouts.
   - `SERPAPI_KEY` — ваш ключ SerpApi (опционально).
4. **Проверка:** во вкладке **Actions** выберите workflow **Collect KZ Airfare Prices** и нажмите **Run workflow**.

---

## Надёжный планировщик через Neon Cron Trigger + Neon Function

В публичных репозиториях GitHub Actions встроенный `on: schedule` может пропускать или сильно задерживать запуски, поэтому регулярное расписание вынесено в **Neon Functions + Function Triggers** (`neon.ts`, `functions/dispatch.ts`):

- **Как работает:** Neon Cron Trigger `collect-schedule` (`23 4,10,16,22 * * *` UTC → **09:23, 15:23, 21:23, 03:23 Asia/Almaty**) каждые 6 часов отправляет подписанный вызов на `/trigger` функции `airfarecron` (`functions/dispatch.ts`). Функция проверяет доставку через `parseTriggerDelivery` и вызывает GitHub REST API (`workflow_dispatch`) для `.github/workflows/collect_prices.yml` (`mode=hybrid`). Python-сборщик, квоты и публичная история запусков остаются едиными в GitHub Actions.
- **Секрет в локальном `.env.local` (не коммитится):** создайте GitHub Fine-Grained PAT с доступом только к репозиторию `Swoksaar0/airfare-monitoring-kz` и правом **Actions: Read and write**, добавьте в корневой `.env.local`:
  ```env
  GITHUB_DISPATCH_TOKEN=github_pat_...
  ```
- **Деплой и просмотр логов (из корня репозитория):**
  ```powershell
  neon deploy --env .env.local
  neon logs query --source function --since 1h
  ```

---

## Локальный запуск из терминала

```powershell
cd backend
copy .env.example .env
# Заполните TRAVELPAYOUTS_TOKEN, COLLECT_API_KEY и при необходимости SERPAPI_KEY

# Посмотреть расписание фиксированных дат и лимиты:
python -m app.cli plan

# Выполнить один цикл сбора:
python -m app.cli collect --mode hybrid

# Запустить фоновый демон раз в 12 часов:
python -m app.cli daemon --interval-hours 12 --mode hybrid

# Посмотреть статистику накопленных данных:
python -m app.cli status
```

CLI возвращает ненулевой код при статусе `failed` или исключении. Статус `partial` и явные пропуски остаются отдельными результатами с кодом 0; проверяйте сводку и счётчики ошибок.

При ручном вызове через HTTP API (`POST /api/v1/collect`) передавайте заголовок `X-Collect-Token: <ваш COLLECT_API_KEY>`.
