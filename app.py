from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

DATA = Path(__file__).parent / "data"
LAUNCH = pd.Timestamp("2026-09-28")
COLORS = {"Night": "#4451a8", "Day": "#d98c10"}

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data  # read the files only once
def load():
    daily = pd.read_csv(DATA / "daily.csv", parse_dates=["date"])
    store = pd.read_csv(DATA / "store_cost.csv", parse_dates=["date"])
    night = pd.read_csv(DATA / "night_orders.csv", parse_dates=["date"])
    assigned = pd.read_csv(DATA / "assigned.csv")
    return daily, store, night, assigned

daily, store, night, assigned = load()

st.title("Zippto Night Owl: are late-night orders making money?")
st.caption("Night is 00:00 to 04:00 IST. All figures except total delivered orders "
           "cover the period since night delivery launched on 28 September 2026.")

# ---------- Filters ----------
st.sidebar.header("Filters")
cities = st.sidebar.multiselect("City", sorted(daily["city"].unique()),
                                default=sorted(daily["city"].unique()))
period = st.sidebar.radio("Night / Day", ["All", "Night", "Day"])
first, last = daily["date"].min().date(), daily["date"].max().date()
dates = st.sidebar.date_input("Date range", (first, last), min_value=first, max_value=last)
if len(dates) != 2 or not cities:
    st.info("Pick at least one city, and both a start and an end date.")
    st.stop()
start, end = pd.Timestamp(dates[0]), pd.Timestamp(dates[1])

def pick(table, city_col="city"):
    return table[table[city_col].isin(cities) & table["date"].between(start, end)]

all_rows = pick(daily)                               # includes pre-launch
since = all_rows[all_rows["date"] >= LAUNCH]
periods = ["Night", "Day"] if period == "All" else [period]

# ---------- Calculations ----------
totals = since.groupby("period")[["orders", "gmv", "refunded", "on_time", "cm_before_store"]].sum()
totals = totals.reindex(["Night", "Day"], fill_value=0)
store_cost = pick(store)["store_cost"].sum()
totals["store_cost"] = [store_cost, 0]
nonzero = totals["orders"].where(totals["orders"] > 0)   # avoids divide-by-zero
m = pd.DataFrame({
    "aov": totals["gmv"] / nonzero,
    "on_time": 100 * totals["on_time"] / nonzero,
    "cm": (totals["cm_before_store"] - totals["store_cost"]) / nonzero,
    "refund_rate": 100 * totals["refunded"] / totals["gmv"].where(totals["gmv"] > 0),
})
share = 100 * totals.loc["Night", "orders"] / totals["orders"].sum() if totals["orders"].sum() else None

per_customer = pick(night).groupby("customer").size()
repeat = 100 * (per_customer >= 2).mean() if len(per_customer) else None

# Experiment uses the customer's home city, so numerator and denominator match
users = assigned[assigned["home_city"].isin(cities)].groupby("experiment_group")["users"].sum()
orders = pick(night, "home_city").groupby("experiment_group").size()
per_user = (orders.reindex(users.index, fill_value=0) / users)
lift = None
if per_user.get("control", 0) > 0:
    lift = 100 * (per_user["free_delivery"] / per_user["control"] - 1)

def show(value, pattern):
    return "n/a" if value is None or pd.isna(value) else pattern.format(value)

def only(label, column):
    return m.loc[label, column] if label in periods else None

# ---------- KPI cards ----------
a, b, c, d = st.columns(4)
delivered = all_rows[all_rows["period"].isin(periods)]["orders"].sum()
a.metric("Delivered orders", f"{delivered:,.0f}")
b.metric("Night order share", show(share, "{:.2f}%"))
c.metric("Night AOV", show(only("Night", "aov"), "₹{:,.2f}"))
d.metric("Day AOV", show(only("Day", "aov"), "₹{:,.2f}"))
a, b, c, d = st.columns(4)
a.metric("Night margin per order", show(only("Night", "cm"), "₹{:,.2f}"))
b.metric("Day margin per order", show(only("Day", "cm"), "₹{:,.2f}"))
c.metric("Night repeat rate", show(repeat, "{:.2f}%"))
d.metric("Free delivery lift", show(lift, "{:.2f}%"))

# ---------- Charts ----------
def bar(table, x, y, title, **extra):
    fig = px.bar(table, x=x, y=y, title=title, text_auto=".3s", **extra)
    fig.update_layout(showlegend=False, xaxis_title=None, yaxis_title=None)
    return fig

def compare(column, title, values):
    t = pd.DataFrame({"period": periods, column: values.reindex(periods).values})
    return bar(t, "period", column, title, color="period", color_discrete_map=COLORS)

shown = since[since["period"].isin(periods)]
by_city = shown.groupby("city", as_index=False)["net_gmv"].sum().sort_values("net_gmv", ascending=False)

night_city = since[since["period"] == "Night"].groupby("city")[["orders", "cm_before_store"]].sum()
cost_city = pick(store).groupby("city")["store_cost"].sum()
night_city["cm"] = (night_city["cm_before_store"] - cost_city.reindex(night_city.index, fill_value=0)) / night_city["orders"]
night_city = night_city.reset_index().sort_values("cm")

left, right = st.columns(2)
left.plotly_chart(bar(by_city, "city", "net_gmv", "Net GMV by city (₹)"))
right.plotly_chart(compare("orders", "Delivered orders", totals["orders"]))
left.plotly_chart(compare("cm", "Contribution margin per order (₹)", m["cm"]))
if "Night" in periods:
    right.plotly_chart(bar(night_city, "city", "cm", "Night margin per order by city (₹)",
                           color_discrete_sequence=[COLORS["Night"]]))
left.plotly_chart(compare("on_time", "On-time delivery (%)", m["on_time"]))
right.plotly_chart(compare("refund_rate", "Refunded GMV (% of GMV)", m["refund_rate"]))
if "Night" in periods:
    exp = per_user.rename("per_user").reset_index()
    left.plotly_chart(bar(exp, "experiment_group", "per_user", "Night orders per assigned user",
                          color_discrete_sequence=[COLORS["Night"]]))
