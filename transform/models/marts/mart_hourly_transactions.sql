-- Transactions per hour of the day (Jakarta clock), to show when customers are active.
select
    transaction_date,
    hour(convert_timezone('Asia/Jakarta', created_at)) as transaction_hour,
    transaction_type,
    channel,
    count(*) as transaction_count
from {{ ref('fct_transactions') }}
group by 1, 2, 3, 4
