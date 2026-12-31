-- At the time of a transaction, exactly one version of the user must be valid.
-- Returns transactions with no version (a gap) or several versions (an overlap).
select
    fct.transaction_id,
    count(history.user_id) as matching_versions
from {{ ref('fct_transactions') }} as fct
left join {{ ref('dim_users_history') }} as history
    on
        fct.user_id = history.user_id
        and fct.created_at >= history.valid_from
        and (fct.created_at < history.valid_to or history.valid_to is null)
group by fct.transaction_id
having count(history.user_id) <> 1
