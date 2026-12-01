BEGIN;

UPDATE public.price_snapshots
SET is_fresh = false
WHERE is_fresh = true
AND (
    is_demo = true
    OR source_found_at IS NULL
    OR source_found_at > collected_at
    OR source_found_at > timezone('UTC', now())
    OR source_found_at < timezone('UTC', now()) - interval '48 hours'
);

ALTER TABLE public.price_snapshots
    ALTER COLUMN is_fresh SET DEFAULT false;

ALTER TABLE public.price_snapshots
    DROP CONSTRAINT IF EXISTS ck_snapshot_price_kzt;

ALTER TABLE public.price_snapshots
    ADD CONSTRAINT ck_snapshot_price_kzt
    CHECK (price_kzt BETWEEN 0.01 AND 10000000.00);

ALTER TABLE public.price_snapshots
    DROP CONSTRAINT IF EXISTS ck_snapshot_currency;

ALTER TABLE public.price_snapshots
    ADD CONSTRAINT ck_snapshot_currency
    CHECK (currency = 'KZT');

COMMIT;
