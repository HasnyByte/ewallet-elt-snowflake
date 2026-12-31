-- One row per merchant, plus one "unknown" row for payments whose merchant does not exist.
select
    merchant_id,
    merchant_name,
    merchant_category,
    merchant_city
from {{ ref('stg_merchants') }}

union all

select
    -1,
    'Unknown merchant',
    'UNKNOWN',
    'Unknown'
