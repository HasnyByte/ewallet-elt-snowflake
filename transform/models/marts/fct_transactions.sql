-- One row per reportable transaction. Excluded rows stay visible in int_transactions_checked.
select
    transaction_id,
    transaction_ref,
    transaction_date,
    transaction_type,
    channel,
    status,
    user_id,
    wallet_id,
    counterparty_wallet_id,
    -- -1 is the "unknown" row in dim_merchants. Top-ups and transfers have no merchant (null).
    case when has_unknown_merchant then -1 else merchant_id end as merchant_id,
    amount_idr,
    fee_idr,
    created_at,
    updated_at
from {{ ref('int_transactions_checked') }}
where is_reportable
