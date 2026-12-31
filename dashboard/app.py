"""E-wallet operations dashboard. Reads the CSV files written by dashboard/export_data.py."""

from datetime import timedelta
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

FOLDER = Path(__file__).parent
TEAL = "#1db5a3"
BLUE = "#338ced"
MUTED = "#93aeaa"
LINE = "#1c4742"
# Vega writes 2 billion as "2G"; readers expect "2B".
NUMBER_AXIS = alt.Axis(format="~s", tickCount=3, labelExpr="replace(datum.label, 'G', 'B')")
HOUR_LABEL = "(datum.value < 10 ? '0' : '') + datum.value + ':00'"
PERIODS = {"7 days": 7, "30 days": 30, "All": None}
TYPES = {"PAYMENT": "Payment", "TRANSFER": "Transfer", "TOPUP": "Top-up", "REFUND": "Refund"}
CHANNELS = {"APP": "App", "QRIS": "QRIS", "BANK_TRANSFER": "Bank transfer"}
RUNS_SHOWN = 24


# --- data -----------------------------------------------------------------------------


@st.cache_data(ttl="1h")  # new CSV files show up within an hour, without a restart
def load(mart: str, date_column: str = "transaction_date") -> pd.DataFrame:
    return pd.read_csv(FOLDER / "data" / f"{mart}.csv", parse_dates=[date_column])


def in_period(df: pd.DataFrame, start, end) -> pd.DataFrame:
    return df[df["transaction_date"].between(pd.Timestamp(start), pd.Timestamp(end))]


def only(df: pd.DataFrame, column: str, chosen: str | None) -> pd.DataFrame:
    """Keep the rows of the chosen type or channel. None keeps everything."""
    return df if chosen is None else df[df[column] == chosen]


def success_rate(df: pd.DataFrame) -> float:
    """Share of finished transactions that succeeded (pending ones are not finished)."""
    finished = df["succeeded_count"].sum() + df["failed_count"].sum()
    return df["succeeded_count"].sum() / finished if finished else 0.0


# --- formatting -----------------------------------------------------------------------


def rupiah(amount: float) -> str:
    for size, unit in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(amount) >= size:
            return f"Rp {amount / size:,.1f}{unit}"
    return f"Rp {amount:,.0f}"


def readable(code: str) -> str:
    names = {"UNKNOWN": "Unknown merchant", "FOOD_BEVERAGE": "Food & beverage"}
    return names.get(code, code.replace("_", " ").capitalize())


# --- building blocks ------------------------------------------------------------------


def heading(text: str) -> None:
    st.html(f'<div class="heading">{text}</div>')


def figure(label: str, value: str) -> str:
    return f'<div><div class="label">{label}</div><div class="number">{value}</div></div>'


def dim(code: str, chosen: str | None) -> str:
    """CSS class that fades everything except the chosen filter value."""
    return " dim" if chosen not in (None, code) else ""


def bar(label: str, value: str, share: float, css: str = "") -> str:
    return (
        f'<div class="bar{css}">'
        f'<div class="row small"><span>{label}</span><span>{value}</span></div>'
        f'<div class="track-bg"><div class="fill" style="width:{share:.1%}"></div></div></div>'
    )


def area_chart(df: pd.DataFrame, column: str, color: str, title: str):
    """Daily area chart with a crosshair and tooltip."""
    x = alt.X("transaction_date:T", title=None, axis=alt.Axis(format="%d %b", tickCount=5))
    y = alt.Y(f"{column}:Q", title=None, axis=NUMBER_AXIS)
    tooltip = [
        alt.Tooltip("transaction_date:T", title="Date", format="%a, %d %b %Y"),
        alt.Tooltip(f"{column}:Q", title=title, format=",.0f"),
    ]
    hover = alt.selection_point(
        on="pointerover", nearest=True, fields=["transaction_date"], empty=False
    )
    gradient = alt.Gradient(
        gradient="linear",
        stops=[alt.GradientStop(color=color + "08", offset=0),
               alt.GradientStop(color=color + "88", offset=1)],
        x1=1, x2=1, y1=1, y2=0,
    )  # fmt: skip
    area = alt.Chart(df).mark_area(line={"color": color, "strokeWidth": 2}, color=gradient)
    points = alt.Chart(df).mark_point(size=70, filled=True, color=color)
    rule = alt.Chart(df).mark_rule(color=MUTED)
    return finish(
        area.encode(x=x, y=y)
        + rule.encode(
            x="transaction_date:T",
            opacity=alt.condition(hover, alt.value(0.6), alt.value(0)),
            tooltip=tooltip,
        ).add_params(hover)
        + points.encode(
            x="transaction_date:T",
            y=f"{column}:Q",
            opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        )
    )


def hour_chart(df: pd.DataFrame):
    chart = alt.Chart(df).mark_bar(color=TEAL, cornerRadiusEnd=3, width={"band": 0.75})
    return finish(
        chart.encode(
            x=alt.X(
                "transaction_hour:O",
                title=None,
                axis=alt.Axis(values=[0, 6, 12, 18, 23], labelAngle=0, labelExpr=HOUR_LABEL),
            ),
            y=alt.Y("average:Q", title=None, axis=NUMBER_AXIS),
            tooltip=[
                alt.Tooltip("hour_label:N", title="Hour (WIB)"),
                alt.Tooltip("average:Q", title="Average per day", format=",.0f"),
            ],
        )
    )


def finish(chart):
    return (
        chart.properties(height=170, background="transparent")
        .configure_view(strokeWidth=0)
        .configure_axis(
            gridColor=LINE, gridOpacity=0.6, domainColor=LINE, tickColor=LINE, labelColor=MUTED
        )
    )


def chart_with_extremes(chart, highest: tuple[str, str], lowest: tuple[str, str]) -> None:
    left, right = st.columns([4, 1.15], gap="small")
    left.altair_chart(chart, width="stretch", theme=None)
    right.html(
        '<div class="side">'
        f'<div class="label">Highest</div><div>{highest[1]}</div>'
        f'<div class="number">{highest[0]}</div>'
        f'<div class="label">Lowest</div><div>{lowest[1]}</div>'
        f'<div class="number">{lowest[0]}</div></div>'
    )


def daily_extremes(daily: pd.DataFrame, column: str, show) -> tuple:
    high, low = daily.loc[daily[column].idxmax()], daily.loc[daily[column].idxmin()]
    return tuple((show(row[column]), f"{row['transaction_date']:%d %b}") for row in (high, low))


def phone(period: str, moved: pd.DataFrame, by_type: pd.Series, chosen: str | None) -> str:
    value, count = moved["succeeded_amount_idr"].sum(), moved["transaction_count"].sum()
    largest = by_type.max() or 1
    bars = "".join(
        bar(TYPES[code], rupiah(amount), amount / largest, dim(code, chosen))
        for code, amount in by_type.items()
    )
    return (
        '<div class="phone"><div class="screen"><div class="camera"></div>'
        f'<div class="label">{period}</div>'
        '<div class="card"><div class="small">Transaction value</div>'
        f'<div class="amount">{rupiah(value)}</div>'
        f'<div class="small">{count:,} transactions</div></div>'
        f'<div class="label">Value by type</div>{bars}<div class="home"></div></div></div>'
    )


def callout(code: str, daily: pd.DataFrame, chosen: str | None) -> str:
    rows = daily[daily["transaction_type"] == code]
    count = rows["transaction_count"].sum()
    average = rows["succeeded_amount_idr"].sum() / max(rows["succeeded_count"].sum(), 1)
    return (
        f'<div class="callout{dim(code, chosen)}"><div class="name">{TYPES[code]}</div>'
        f'<div class="label">Transactions</div><div class="number">{count:,}</div>'
        f'<div class="label">Average</div><div class="number">{rupiah(average)}</div></div>'
    )


def run_square(run: pd.Series) -> str:
    """One recorded run. A failed run also gets a cross, so color is not the only signal."""
    failed = run["status"] != "SUCCESS"
    result = f"failed in {run['failed_task']}" if failed else "succeeded"
    return (
        f'<div class="run{" failed" if failed else ""}" '
        f'title="{run["started_at_wib"]:%d %b, %H:%M} WIB: {result}">{"×" if failed else ""}</div>'
    )


def pipeline_panel(runs: pd.DataFrame) -> str:
    """State of the pipeline when the data was exported. The page filters do not apply."""
    last = runs.iloc[-1]
    failed = last["status"] != "SUCCESS"
    minutes, seconds = divmod(int(last["duration_seconds"]), 60)
    html = (
        f'<div class="row middle"><div class="badge{" failed" if failed else ""}">'
        f"{'Failed' if failed else 'Success'}</div>"
        f'<div style="flex:1"><div class="label">Last run</div><div class="small">'
        f"{last['started_at_wib']:%d %b, %H:%M} WIB, {minutes}m {seconds}s"
        f"{', in ' + last['failed_task'] if failed else ''}</div></div></div>"
    )
    checked = runs.dropna(subset="reconciliation_status")
    if not checked.empty:
        check = checked.iloc[-1]
        layers = {"Postgres": "source_rows", "Snowflake": "warehouse_rows", "Marts": "mart_rows"}
        stops = "".join(
            f'<div class="stop">{name}<div class="number">{check[column]:,.0f}</div></div>'
            for name, column in layers.items()
        )
        if check["reconciliation_status"] == "MATCH":
            verdict = "Postgres and Snowflake hold the same transactions and the same amount."
        else:
            verdict = f"Mismatch: the amounts differ by {rupiah(check['amount_difference_idr'])}."
        html += (
            f'<div class="track">{stops}</div><div class="note">{verdict} '
            "The marts leave out invalid amounts and double submits.</div>"
        )
    recent = runs.tail(RUNS_SHOWN)
    succeeded = (recent["status"] == "SUCCESS").sum()
    squares = "".join(run_square(run) for _, run in recent.iterrows())
    return html + (
        f'<div class="row small runs-label"><span class="label">Recorded runs, newest last</span>'
        f"<span>{succeeded} of {len(recent)} succeeded</span></div>"
        f'<div class="runs">{squares}</div>'
    )


# --- page -----------------------------------------------------------------------------

st.set_page_config(page_title="E-wallet operations", page_icon="💳", layout="wide")
st.html(FOLDER / "style.css")

all_daily = load("mart_daily_transactions")
all_hourly = load("mart_hourly_transactions")
all_quality = load("mart_daily_data_quality")
pipeline_runs = load("mart_pipeline_runs", "started_at_wib").sort_values("started_at_wib")
first_day = all_daily["transaction_date"].min().date()
last_day = all_daily["transaction_date"].max().date()

st.html(
    '<div class="title">E-WALLET OPERATIONS</div>'
    '<div class="subtitle">Synthetic data, processed with Airflow, S3, Snowflake and dbt</div>'
)
period_box, type_box, channel_box = st.columns([1.3, 1.5, 1.5], gap="medium")
with period_box:
    period = st.segmented_control("Period", [*PERIODS, "Custom"], default="30 days", required=True)
    if period == "Custom":
        chosen_dates = st.date_input(
            "Dates", (last_day - timedelta(days=13), last_day), first_day, last_day
        )
        if len(chosen_dates) < 2:
            st.info("Pick an end date.")
            st.stop()
        start, end = chosen_dates
    else:
        end = last_day
        days = PERIODS[period]
        start = max(first_day, end - timedelta(days=days - 1)) if days else first_day
# Nothing selected means no filter: every type, every channel.
chosen_type = type_box.segmented_control("Transaction type", TYPES, format_func=TYPES.get)
chosen_channel = channel_box.segmented_control("Channel", CHANNELS, format_func=CHANNELS.get)

in_dates = in_period(all_daily, start, end)
# The type panels ignore the type filter, and the channel panel ignores the channel filter,
# so the reader can always compare the choice with the alternatives.
all_types = only(in_dates, "channel", chosen_channel)
all_channels = only(in_dates, "transaction_type", chosen_type)
daily = only(all_types, "transaction_type", chosen_type)
hourly, quality = (
    only(
        only(in_period(df, start, end), "transaction_type", chosen_type), "channel", chosen_channel
    )
    for df in (all_hourly, all_quality)
)
if daily.empty:
    st.info("No transactions for this selection. Try another type or channel.")
    st.stop()

# Refunds are money going back, so they only count when the reader asks for them.
moved = daily if chosen_type == "REFUND" else daily[daily["transaction_type"] != "REFUND"]
if moved.empty:
    st.info("No transactions for this selection. Try another type or channel.")
    st.stop()
per_day = (
    moved.groupby("transaction_date")[["succeeded_amount_idr", "transaction_count"]]
    .sum()
    .asfreq("D", fill_value=0)  # a day without transactions is a real zero, not a gap
    .reset_index()
)
by_type = (
    all_types.groupby("transaction_type")["succeeded_amount_idr"]
    .sum()
    .reindex(["PAYMENT", "TRANSFER", "TOPUP"], fill_value=0)
)
period_label = f"{start:%d %b} – {end:%d %b %Y}"

left, center, right = st.columns([1, 1.15, 1.15], gap="medium")

with left:
    with st.container(key="panel_pipeline"):
        heading("Pipeline")
        st.html(pipeline_panel(pipeline_runs))

    with st.container(key="panel_merchants"):
        merchant_type = "REFUND" if chosen_type == "REFUND" else "PAYMENT"
        heading(f"{TYPES[merchant_type]}s by merchant")
        categories = (
            daily[daily["transaction_type"] == merchant_type]
            .groupby("merchant_category")["succeeded_amount_idr"]
            .sum()
            .sort_values(ascending=False)
        )
        if categories.empty:
            st.html('<div class="note">Transfers and top-ups have no merchant.</div>')
        else:
            largest = categories.max() or 1
            st.html(
                "".join(
                    bar(readable(name), rupiah(amount), amount / largest)
                    for name, amount in categories.items()
                )
            )

    with st.container(key="panel_quality"):
        heading("Data quality")
        received, excluded = quality["transaction_count"].sum(), quality["excluded_count"].sum()
        passed = 1 - excluded / received
        st.html(
            bar(f"Passed the rules ({received:,} received)", f"{passed:.2%}", passed)
            + '<div class="label problems">Problems found in the source data</div><div class="row">'
            + figure("Double submits", f"{quality['double_submit_count'].sum():,}")
            + figure("Invalid amounts", f"{quality['invalid_amount_count'].sum():,}")
            + figure("Unknown merchants", f"{quality['unknown_merchant_count'].sum():,}")
            + '</div><div class="note">Double submits and invalid amounts are left out of every '
            "total. Payments to unknown merchants are real money, so they stay in.</div>"
        )

with center:
    callouts = {code: callout(code, all_types, chosen_type) for code in TYPES}
    st.html(
        f'<div class="phone-grid"><div>{callouts["PAYMENT"]}{callouts["TOPUP"]}</div>'
        + phone(period_label, moved, by_type, chosen_type)
        + f"<div>{callouts['TRANSFER']}{callouts['REFUND']}</div></div>"
    )

    with st.container(key="panel_success"):
        heading("Success rate")
        rate = success_rate(daily)
        st.html(
            bar("Finished transactions that succeeded", f"{rate:.1%}", rate)
            + '<div class="ticks"><span>0%</span><span>25%</span><span>50%</span>'
            "<span>75%</span><span>100%</span></div>"
        )

    with st.container(key="panel_channel"):
        heading("Transactions by channel")
        counts = all_channels.groupby("channel")["transaction_count"].sum()
        shares = (counts / counts.sum()).reindex(list(CHANNELS), fill_value=0)
        st.html(
            "".join(
                bar(CHANNELS[code], f"{share:.0%}", share, dim(code, chosen_channel))
                for code, share in shares.items()
            )
        )

with right:
    with st.container(key="panel_value"):
        heading("Transaction value per day")
        chart_with_extremes(
            area_chart(per_day, "succeeded_amount_idr", TEAL, "Value (Rp)"),
            *daily_extremes(per_day, "succeeded_amount_idr", rupiah),
        )

    with st.container(key="panel_count"):
        heading("Transactions per day")
        chart_with_extremes(
            area_chart(per_day, "transaction_count", BLUE, "Transactions"),
            *daily_extremes(per_day, "transaction_count", "{:,}".format),
        )

    with st.container(key="panel_hours"):
        heading("Busy hours (WIB)")
        hours = hourly.groupby("transaction_hour", as_index=False)["transaction_count"].sum()
        hours["average"] = hours["transaction_count"] / hourly["transaction_date"].nunique()
        hours["hour_label"] = hours["transaction_hour"].map("{:02d}:00".format)
        busiest = hours.loc[hours["average"].idxmax()]
        quietest = hours.loc[hours["average"].idxmin()]
        chart_with_extremes(
            hour_chart(hours),
            (f"{busiest['average']:,.0f}", busiest["hour_label"]),
            (f"{quietest['average']:,.0f}", quietest["hour_label"]),
        )

st.html(
    '<div class="note">Quiet days come from the source: its simulator runs on a laptop that is '
    "sometimes switched off.</div>"
)
with st.expander("Show the data"):
    st.dataframe(daily, width="stretch", hide_index=True)
    st.download_button(
        "Download CSV", daily.to_csv(index=False), "ewallet_daily_transactions.csv", "text/csv"
    )
