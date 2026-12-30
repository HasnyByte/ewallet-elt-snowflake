-- One row per transaction: the latest version landed so far.
select
    transaction_id,
    transaction_ref,
    transaction_type,
    wallet_id,
    counterparty_wallet_id,
    merchant_id,
    amount_idr,
    fee_idr,
    channel,
    status,
    created_at,
    updated_at,
    _loaded_at
from {{ source('raw', 'transactions') }}
qualify row_number() over (partition by transaction_id order by updated_at desc, _loaded_at desc) = 1
