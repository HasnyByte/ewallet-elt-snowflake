-- Returns transactions with a zero or negative amount.
{{ config(severity='warn') }}

select
    transaction_id,
    transaction_ref,
    transaction_type,
    amount_idr,
    status
from {{ ref('stg_transactions') }}
where amount_idr <= 0
