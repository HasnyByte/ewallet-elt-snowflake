-- User history (slowly changing dimension, type 2): one row per period in which the city and
-- KYC tier of a user stayed the same. RAW keeps every landed version, so this table can be
-- rebuilt from scratch at any time.
with changes as (
    -- Keep a version only when a tracked column differs from the version before it.
    select *
    from {{ ref('stg_user_versions') }}
    qualify
        row_number() over (partition by user_id order by updated_at) = 1
        or city is distinct from lag(city) over (partition by user_id order by updated_at)
        or kyc_tier is distinct from lag(kyc_tier) over (partition by user_id order by updated_at)
),

numbered as (
    select
        *,
        row_number() over (partition by user_id order by updated_at) as version_number,
        lead(updated_at) over (partition by user_id order by updated_at) as next_change_at
    from changes
)

select
    user_id,
    version_number,
    city as user_city,
    kyc_tier,
    -- The first version we know is assumed to hold since registration.
    iff(version_number = 1, registered_at, updated_at) as valid_from,
    next_change_at as valid_to,
    next_change_at is null as is_current
from numbered
