"""Zippto Night Owl dashboard. Run: streamlit run app.py"""
from pathlib import Path
import pandas as pd, plotly.express as px, streamlit as st

DATA = Path(__file__).parent / "data" / "app"
st.set_page_config(page_title="Zippto Night Owl", page_icon="🌙", layout="wide")

@st.cache_data
def load():
    return pd.read_parquet(DATA / "orders.parquet")

df = load()
st.title("🌙 Zippto Night Owl")
st.caption("Cleaned, delivered orders. IST. Night = 00:00–04:00. Night delivery launched in week 9 (28 Sep 2026).")

sb = st.sidebar
sb.header("Filters")
def pick(label, col):
    opts = sorted(df[col].dropna().unique())
    return sb.multiselect(label, opts, default=opts, key=col)
city, band, group = pick("City", "city"), pick("Hour band", "hour_band"), pick("Experiment group", "experiment_group")
lo, hi = sb.slider("Week (9–16 = since launch)", 1, 16, (9, 16), key="week")
f = df[df.city.isin(city) & df.hour_band.isin(band) & df.experiment_group.isin(group) & df.week.between(lo, hi)]
if f.empty:
    st.warning("No orders match these filters.")
    st.stop()

def kpis(x):
    k = x.customer_id.value_counts()
    return {"Orders": f"{len(x):,}", "GMV": f"₹{x.gmv.sum()/1e7:,.2f} Cr", "AOV": f"₹{x.gmv.mean():,.0f}",
            "Margin / order": f"₹{x.cm.mean():,.2f}", "After refunds": f"₹{(x.cm - x.refund).mean():,.2f}",
            "Repeat rate": f"{100*(k >= 2).mean():.1f}%", "On-time": f"{100*(x.delivered_minutes <= x.promised_minutes).mean():.1f}%"}

k = kpis(f)
for cols, items in [(st.columns(4), list(k.items())[:4]), (st.columns(4), list(k.items())[4:])]:
    for col, (name, value) in zip(cols, items):
        col.metric(name, value)
st.caption("Repeat rate = customers with 2+ orders within the current selection (select only Night for the night repeat rate). "
           "Margin includes night store cost, spread over each store-night’s orders. Promise is 15 min at night, 10 min by day.")

def summarise(x, by):
    g = x.assign(on_time=x.delivered_minutes <= x.promised_minutes, cm_ref=x.cm - x.refund).groupby(by)
    return g.agg(orders=("order_id", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"), margin_per_order=("cm", "mean"),
                 after_refunds=("cm_ref", "mean"), on_time_pct=("on_time", "mean")).assign(on_time_pct=lambda t: 100*t.on_time_pct).round(2).reset_index()

trend, drill, exp, fc = st.tabs(["Trends", "Drill-down", "Experiment", "Night forecast"])
with trend:
    metric = st.selectbox("Metric", ["orders", "gmv", "aov", "margin_per_order", "after_refunds", "on_time_pct"], index=3)
    st.plotly_chart(px.line(summarise(f, ["week", "hour_band"]), x="week", y=metric, color="hour_band", markers=True), width="stretch")
    st.plotly_chart(px.bar(summarise(f, ["city", "hour_band"]), x="city", y=metric, color="hour_band", barmode="group"), width="stretch")
with drill:
    st.subheader("City → store → orders")
    st.dataframe(summarise(f, "city"), hide_index=True, width="stretch")
    c = st.selectbox("City to open", sorted(f.city.unique()))
    st.dataframe(summarise(f[f.city == c], "store_id"), hide_index=True, width="stretch")
    s = st.selectbox("Store to open", sorted(f[f.city == c].store_id.unique()))
    o = f[f.store_id == s]
    st.caption(f"{len(o):,} orders; latest 500 shown")
    st.dataframe(o.tail(500)[["order_id", "ts_ist", "hour_band", "experiment_group", "gmv", "delivery_fee", "refund", "store_cost", "cm"]], hide_index=True, width="stretch")
with exp:
    st.subheader("Free night delivery vs control")
    st.caption("Fixed view: all assigned users, since launch. Sidebar filters do not apply, so the randomised comparison stays valid.")
    n = df[df.post_launch & df.is_night]
    # assigned users per group, from experiment_assignment.csv
    size = {"control": 20902, "free_delivery": 21098}
    w = n.groupby(["week", "experiment_group"]).size().unstack()
    w = w / pd.Series(size)
    a, b, c3 = st.columns(3)
    per = n.experiment_group.value_counts() / pd.Series(size)
    a.metric("Night orders per user, free", f"{per['free_delivery']:.4f}")
    b.metric("Night orders per user, control", f"{per['control']:.4f}")
    c3.metric("Lift (95% CI 10.3% to 19.4%)", f"{100*(per['free_delivery']/per['control']-1):.1f}%")
    st.plotly_chart(px.line(w, markers=True, labels={"value": "night orders per user"}), width="stretch")
    st.plotly_chart(px.bar((100*(w.free_delivery/w.control - 1)).rename("lift %").reset_index(), x="week", y="lift %",
                           title="Weekly lift fades to zero"), width="stretch")
    st.dataframe(summarise(n, "experiment_group"), hide_index=True, width="stretch")
with fc:
    fx = pd.read_csv(DATA / "forecast.csv", parse_dates=["date"])
    st.plotly_chart(px.line(fx, x="date", y=["forecast", "low", "high"]), width="stretch")
    st.caption("Next 4 weeks after the data ends (23 Nov – 20 Dec 2026), all cities, assuming today’s setup. "
               "Weekday mean of the last 4 weeks; 14-day backtest error 3.7%. Band = 90th percentile backtest error. No holiday effects.")
