-- Every transaction, with its owner, its business date and data quality flags.
-- No row is dropped here: the marts filter on is_reportable, and bad rows stay easy to find.
with transactions as (
    select * from {{ ref('stg_transactions') }}
),

wallets as (
    select
        wallet_id,
        user_id
    from {{ ref('stg_wallets') }}
),

merchants as (
    select merchant_id from {{ ref('stg_merchants') }}
),

double_submits as (
    -- The same payment sent again within 10 seconds (double tap). The first one is kept.
    select transaction_id
    from transactions
    where
        transaction_type = 'PAYMENT'
        and status in ('SUCCESS', 'REFUNDED')
    qualify datediff(
        'second',
        lag(created_at) over (
            partition by wallet_id, merchant_id, amount_idr
            order by created_at, transaction_id
        ),
        created_at
    ) <= 10
),

flagged as (
    select
        transactions.*,
        wallets.user_id,
        -- The business day follows the Jakarta clock, not UTC.
        convert_timezone('Asia/Jakarta', transactions.created_at)::date as transaction_date,
        transactions.amount_idr <= 0 as has_invalid_amount,
        double_submits.transaction_id is not null as is_double_submit,
        transactions.merchant_id is not null
        and merchants.merchant_id is null as has_unknown_merchant
    from transactions
    left join wallets on transactions.wallet_id = wallets.wallet_id
    left join merchants on transactions.merchant_id = merchants.merchant_id
    left join double_submits on transactions.transaction_id = double_submits.transaction_id
)

select
    *,
    -- An unknown merchant is still real money, so it stays in the totals.
    not has_invalid_amount and not is_double_submit as is_reportable
from flagged
