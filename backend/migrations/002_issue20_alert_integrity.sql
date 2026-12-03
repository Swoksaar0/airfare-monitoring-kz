BEGIN;

ALTER TABLE public.price_alerts
    DROP CONSTRAINT IF EXISTS ck_alert_threshold_kzt;

ALTER TABLE public.price_alerts
    ADD CONSTRAINT ck_alert_threshold_kzt
    CHECK (threshold_kzt BETWEEN 0.01 AND 9999999999.99);

ALTER TABLE public.price_alerts
    DROP CONSTRAINT IF EXISTS ck_alert_last_price_kzt;

ALTER TABLE public.price_alerts
    ADD CONSTRAINT ck_alert_last_price_kzt
    CHECK (
        last_notified_price_kzt IS NULL
        OR last_notified_price_kzt BETWEEN 0.01 AND 10000000.00
    );

COMMIT;
