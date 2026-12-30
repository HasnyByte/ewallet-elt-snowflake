-- Returns payments that repeat the same wallet, merchant and amount within 10 seconds (double tap).
{{ config(severity='warn') }}

with payments as (
    select
        transaction_id,
        transaction_ref,
        wallet_id,
        merchant_id,
        amount_idr,
        created_at,
        lag(created_at) over (
            partition by wallet_id, merchant_id, amount_idr
            order by created_at, transaction_id
        ) as previous_created_at
    from {{ ref('stg_transactions') }}
    where transaction_type = 'PAYMENT'
      and status in ('SUCCESS', 'REFUNDED')
)

select *
from payments
where previous_created_at is not null
  and datediff('second', previous_created_at, created_at) <= 10
