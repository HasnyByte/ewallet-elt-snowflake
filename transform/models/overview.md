{% docs __overview__ %}

# E-wallet transactions: dbt project

This project turns raw e-wallet data in Snowflake into tested tables for reporting.
All data is synthetic.

| Layer | Schema | What happens there |
|---|---|---|
| Source | `RAW` | Append-only copies of the files in S3. A changed row appears once per version |
| Staging | `STAGING` | The latest version of every row, one model per source table |
| Intermediate | `INTERMEDIATE` | Owner, business date and data quality flags for each transaction |
| Marts | `MARTS` | Facts, dimensions and daily totals that the dashboard reads |

**Where to start**

- Open the lineage graph with the round button at the bottom right.
- `fct_transactions` is the central table. `int_transactions_checked` shows which rows it leaves
  out, and why.
- `dim_users_history` keeps the history of a user's city and KYC tier (SCD type 2).

[Source code](https://github.com/HasnyByte/ewallet-elt-snowflake) ·
[Dashboard](https://ewallet-elt.streamlit.app)

{% enddocs %}
