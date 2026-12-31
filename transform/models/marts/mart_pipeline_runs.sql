-- One row per pipeline run, with the reconciliation result of that run.
-- A view, because the audit rows of a run are written after dbt has finished.
{{ config(materialized='view') }}

with runs as (
    -- A run that was cleared and rerun has more than one row: keep the newest.
    select *
    from {{ source('audit', 'pipeline_runs') }}
    qualify row_number() over (partition by run_id order by finished_at desc) = 1
),

reconciliations as (
    select *
    from {{ source('audit', 'reconciliation') }}
    qualify row_number() over (partition by run_id order by checked_at desc) = 1
)

select
    date_trunc('second', convert_timezone('Asia/Jakarta', runs.started_at))::timestamp_ntz as started_at_wib,
    runs.run_id,
    runs.run_type,
    runs.status,
    runs.failed_task,
    datediff('second', runs.started_at, runs.finished_at) as duration_seconds,
    runs.rows_loaded,
    -- Empty when the run failed before the reconciliation, or ran before it existed.
    reconciliations.status as reconciliation_status,
    reconciliations.source_rows,
    reconciliations.warehouse_rows,
    reconciliations.mart_rows,
    reconciliations.source_amount - reconciliations.warehouse_amount as amount_difference_idr
from runs
left join reconciliations on runs.run_id = reconciliations.run_id
