-- Daily count of source problems, including the rows that the fact table leaves out.
select
    transaction_date,
    transaction_type,
    channel,
    count(*) as transaction_count,
    count_if(has_invalid_amount) as invalid_amount_count,
    count_if(is_double_submit) as double_submit_count,
    count_if(has_unknown_merchant) as unknown_merchant_count,
    count_if(not is_reportable) as excluded_count
from {{ ref('int_transactions_checked') }}
group by 1, 2, 3
