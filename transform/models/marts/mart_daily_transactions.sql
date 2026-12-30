-- Daily totals per transaction type, channel and merchant category. The dashboard reads this table.
-- A REFUNDED payment did succeed first, so it counts as succeeded; the money going back is
-- its own REFUND transaction.
select
    fct.transaction_date,
    fct.transaction_type,
    fct.channel,
    coalesce(merchants.merchant_category, 'NO_MERCHANT') as merchant_category,
    count(*) as transaction_count,
    count_if(fct.status in ('SUCCESS', 'REFUNDED')) as succeeded_count,
    count_if(fct.status = 'FAILED') as failed_count,
    count_if(fct.status = 'PENDING') as pending_count,
    sum(iff(fct.status in ('SUCCESS', 'REFUNDED'), fct.amount_idr, 0)) as succeeded_amount_idr,
    sum(iff(fct.status in ('SUCCESS', 'REFUNDED'), fct.fee_idr, 0)) as fee_idr
from {{ ref('fct_transactions') }} as fct
left join {{ ref('dim_merchants') }} as merchants on fct.merchant_id = merchants.merchant_id
group by 1, 2, 3, 4
