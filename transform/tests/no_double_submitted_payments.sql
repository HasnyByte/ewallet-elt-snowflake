-- Returns payments sent twice within 10 seconds (the rule lives in int_transactions_checked).
{{ config(severity='warn') }}

select
    transaction_id,
    transaction_ref,
    wallet_id,
    merchant_id,
    amount_idr,
    created_at
from {{ ref('int_transactions_checked') }}
where is_double_submit
