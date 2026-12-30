-- One row per wallet: the latest version landed so far.
select
    wallet_id,
    user_id,
    balance_idr,
    status as wallet_status,
    created_at,
    updated_at,
    _loaded_at
from {{ source('raw', 'wallets') }}
qualify row_number() over (partition by wallet_id order by updated_at desc, _loaded_at desc) = 1
