-- Returns days where the daily summary and the fact table disagree on count or amount.
with fact as (
    select
        transaction_date,
        count(*) as transaction_count,
        sum(iff(status in ('SUCCESS', 'REFUNDED'), amount_idr, 0)) as amount_idr
    from {{ ref('fct_transactions') }}
    group by transaction_date
),

daily as (
    select
        transaction_date,
        sum(transaction_count) as transaction_count,
        sum(succeeded_amount_idr) as amount_idr
    from {{ ref('mart_daily_transactions') }}
    group by transaction_date
)

select
    coalesce(fact.transaction_date, daily.transaction_date) as transaction_date,
    fact.transaction_count as fact_count,
    daily.transaction_count as daily_count,
    fact.amount_idr as fact_amount_idr,
    daily.amount_idr as daily_amount_idr
from fact
full outer join daily on fact.transaction_date = daily.transaction_date
where
    fact.transaction_count is distinct from daily.transaction_count
    or fact.amount_idr is distinct from daily.amount_idr
