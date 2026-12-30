-- One row per user. Name, email and phone number are left out on purpose: reports do not need them.
select
    user_id,
    city as user_city,
    kyc_tier,
    convert_timezone('Asia/Jakarta', registered_at)::date as registered_date
from {{ ref('stg_users') }}
