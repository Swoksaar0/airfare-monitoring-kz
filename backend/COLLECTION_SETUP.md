# Настройка автоматического сбора реальных данных (24/7 бесплатно)

## Как устроен сбор

Система собирает **только реальные цены** без случайной генерации и разделена на два бесплатных уровня:

1. **Tier 1 — Travelpayouts Data API v3** (`mode=travelpayouts`):
   - Запрашивает по 2–3 календарных месяца вперёд для каждого из 12 маршрутов РК (`24–36` запросов за запуск, лимит API — 600 запросов/мин).
   - Сохраняет дневные минимальные цены из кэша поисков пользователей Aviasales.kz (окно свежести 48 часов) и отсеивает повторные дубликаты.
2. **Tier 2 — SerpApi Google Flights** (`mode=serpapi`, опционально):
   - Опрашивает **живые (некэшированные)** прямые рейсы по 4 ключевым маршрутам (`ALA→NQZ`, `NQZ→ALA`, `ALA→CIT`, `ALA→SCO`) на 2 ближайшие фиксированные даты вылета (понедельники/пятницы).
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
4. **Проверка:** во вкладке **Actions** выберите workflow **Collect KZ Airfare Prices** и нажмите **Run workflow**. После этого он будет автоматически запускаться сам в **09:00 и 21:00 по времени Астаны**.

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

При ручном вызове через HTTP API (`POST /api/v1/collect`) передавайте заголовок `X-Collect-Token: <ваш COLLECT_API_KEY>`.
