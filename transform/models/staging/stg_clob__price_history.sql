-- Historique de prix d'une issue (token), dédupliqué. Grain : token × horodatage.
-- Chaque ingestion renvoie tout l'historique : on garde la version la plus récente de chaque point.
-- Deux formes dans le bronze :
--   - Data API v2 (depuis décembre 2026) : {"data": [{"timestamp", "price"}]}
--   - ancien CLOB (avant, endpoint retiré) : {"history": [{"t", "p"}]}
with points_v2 as (
    select
        record_key   as token_id,
        ingested_at,
        unnest(payload -> '$.data[*]') as point
    from {{ source('bronze', 'clob_prices_history') }}
),

points_legacy as (
    select
        record_key   as token_id,
        ingested_at,
        unnest(payload -> '$.history[*]') as point
    from {{ source('bronze', 'clob_prices_history') }}
),

points as (
    select
        token_id,
        ingested_at,
        try_cast(point ->> 'timestamp' as bigint) as ts,
        try_cast(point ->> 'price' as double)     as price
    from points_v2
    union all
    select
        token_id,
        ingested_at,
        try_cast(point ->> 't' as bigint),
        try_cast(point ->> 'p' as double)
    from points_legacy
)

select
    token_id,
    to_timestamp(ts) as price_at,
    price,
    ingested_at
from points
qualify row_number() over (partition by token_id, price_at order by ingested_at desc) = 1
