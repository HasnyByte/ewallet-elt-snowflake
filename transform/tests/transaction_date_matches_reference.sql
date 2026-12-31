-- The source writes the Jakarta date into transaction_ref (TRX-YYYYMMDD-...).
-- Returns rows where our business date disagrees, for example after a time zone mistake.
select
    transaction_id,
    transaction_ref,
    created_at,
    transaction_date
from {{ ref('int_transactions_checked') }}
where transaction_date <> to_date(split_part(transaction_ref, '-', 2), 'YYYYMMDD')
