-- The current version in the history must equal dim_users, one row per user.
select coalesce(users.user_id, history.user_id) as user_id
from {{ ref('dim_users') }} as users
full outer join (
    select * from {{ ref('dim_users_history') }}
    where is_current
) as history
    on users.user_id = history.user_id
where
    users.user_city is distinct from history.user_city
    or users.kyc_tier is distinct from history.kyc_tier
