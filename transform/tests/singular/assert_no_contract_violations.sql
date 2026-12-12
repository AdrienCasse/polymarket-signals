-- Tout enregistrement bronze du DERNIER run doit respecter son contrat (src/polysignals/models.py).
-- Seul le dernier run est vérifié : le bronze est immuable, une violation passée bloquerait
-- sinon le pipeline pour toujours (cas réel : 1 événement du 2026-11-26).
-- En cas d'échec : `polysignals contracts` liste les violations à corriger.
with last_run as (
    select run_id
    from {{ ref('stg_ingestion_runs') }}
    qualify row_number() over (order by started_at desc) = 1
)
select 'gamma_events' as stream, record_id, contract_errors
from {{ source('bronze', 'gamma_events') }}
where not contract_ok and run_id in (select run_id from last_run)
union all
select 'clob_prices_history', record_id, contract_errors
from {{ source('bronze', 'clob_prices_history') }}
where not contract_ok and run_id in (select run_id from last_run)
