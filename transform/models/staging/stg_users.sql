-- One row per user: the latest version landed so far.
select
    user_id,
    full_name,
    email,
    phone_number,
    city,
    kyc_tier,
    registered_at,
    updated_at,
    _loaded_at
from {{ source('raw', 'users') }}
qualify row_number() over (partition by user_id order by updated_at desc, _loaded_at desc) = 1
