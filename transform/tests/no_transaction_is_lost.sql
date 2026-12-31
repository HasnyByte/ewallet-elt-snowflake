-- Every staged transaction must be in the fact table or be flagged as not reportable.
select
    staged.transaction_id,
    staged.transaction_ref
from {{ ref('stg_transactions') }} as staged
left join {{ ref('int_transactions_checked') }} as checked
    on staged.transaction_id = checked.transaction_id
left join {{ ref('fct_transactions') }} as fct
    on staged.transaction_id = fct.transaction_id
where
    fct.transaction_id is null
    and coalesce(checked.is_reportable, true)
