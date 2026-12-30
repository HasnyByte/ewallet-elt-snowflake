-- Every version of every user that ever landed, not only the latest one.
select
    user_id,
    city,
    kyc_tier,
    registered_at,
    updated_at
from {{ source('raw', 'users') }}
qualify row_number() over (partition by user_id, updated_at order by _loaded_at) = 1
