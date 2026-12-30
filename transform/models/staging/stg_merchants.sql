-- One row per merchant: the latest version landed so far.
select
    merchant_id,
    merchant_name,
    category as merchant_category,
    city as merchant_city,
    created_at,
    updated_at,
    _loaded_at
from {{ source('raw', 'merchants') }}
qualify row_number() over (partition by merchant_id order by updated_at desc, _loaded_at desc) = 1
