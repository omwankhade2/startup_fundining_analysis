import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path

# ---------------- PAGE CONFIG ----------------
st.set_page_config(
    page_title="Startup Funding Intelligence",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------------- CUSTOM DESIGN ----------------
st.markdown("""
<style>
    .stApp {background: linear-gradient(135deg, #f7f9ff 0%, #eef3ff 100%);}
    .main .block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
    .hero {
        padding: 28px 30px; border-radius: 20px; color: white;
        background: linear-gradient(110deg, #101b3f 0%, #253f86 55%, #6b5bd2 100%);
        margin-bottom: 20px;
    }
    .hero h1 {font-size: 2.25rem; margin: 0 0 8px 0; color: white;}
    .hero p {font-size: 1rem; margin: 0; color: #e7eaff;}
    div[data-testid="stMetric"] {
        background: white; border: 1px solid #e6eaf5; padding: 16px 18px;
        border-radius: 16px; box-shadow: 0 4px 14px rgba(30,50,100,.06);
    }
    div[data-testid="stMetricLabel"] {color: #596780;}
    div[data-testid="stMetricValue"] {color: #172554;}
    .section-title {font-size: 1.25rem; font-weight: 700; color: #18264b; margin: 8px 0 12px;}
    .insight {
        background: white; padding: 15px 18px; border-left: 4px solid #6558d3;
        border-radius: 10px; margin: 8px 0 16px; color: #263451;
    }
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)

# ---------------- DATA LOADING ----------------
@st.cache_data
def load_data(file):
    data = pd.read_csv(file)
    return data

def standardize_columns(data):
    data = data.copy()
    data.columns = [str(c).strip() for c in data.columns]
    rename_map = {
        "Startup Name": "Startup_Name",
        "Industry Vertical": "Industry_Vertical",
        "SubVertical": "Sub_Vertical",
        "Sub Vertical": "Sub_Vertical",
        "City  Location": "City",
        "City Location": "City",
        "Investors Name": "Investors_Name",
        "InvestmentnType": "Investment_Type",
        "Investment Type": "Investment_Type",
        "Amount in USD": "Amount_in_USD",
        "Date dd/mm/yyyy": "Date",
    }
    data = data.rename(columns=rename_map)

    # Support common spelling variations in the source file
    aliases = {
        "Startup_Name": ["Startup_Name", "StartupName"],
        "Industry_Vertical": ["Industry_Vertical", "Industry"],
        "Sub_Vertical": ["Sub_Vertical", "SubVertical"],
        "City": ["City", "City_Location"],
        "Investors_Name": ["Investors_Name", "Investor_Name"],
        "Investment_Type": ["Investment_Type", "Investmentn_Type", "InvestmentType"],
        "Amount_in_USD": ["Amount_in_USD", "Amount_USD", "Funding_Amount"],
        "Date": ["Date", "Funding_Date"],
    }
    for target, options in aliases.items():
        if target not in data.columns:
            for option in options:
                if option in data.columns:
                    data = data.rename(columns={option: target})
                    break

    for col in ["Startup_Name", "Industry_Vertical", "Sub_Vertical",
                "City", "Investors_Name", "Investment_Type", "Remarks"]:
        if col not in data.columns:
            data[col] = "Not Mentioned"
        data[col] = data[col].fillna("Not Mentioned").astype(str).str.strip()
        data.loc[data[col].isin(["", "nan", "None", "NaN"]), col] = "Not Mentioned"

    if "Amount_in_USD" not in data.columns:
        data["Amount_in_USD"] = np.nan
    # Handles Indian comma grouping, standard commas, currency symbols and text
    amount = (data["Amount_in_USD"].astype(str)
              .str.replace(",", "", regex=False)
              .str.replace("$", "", regex=False)
              .str.replace("USD", "", regex=False)
              .str.replace(" ", "", regex=False))
    data["Amount_in_USD"] = pd.to_numeric(amount, errors="coerce")

    if "Date" not in data.columns:
        data["Date"] = pd.NaT
    data["Date"] = pd.to_datetime(data["Date"], errors="coerce", dayfirst=True)
    data["Year"] = data["Date"].dt.year
    data = data.drop_duplicates()
    return data

def money_short(value):
    if pd.isna(value):
        return "$0"
    value = float(value)
    if abs(value) >= 1_000_000_000:
        return f"${value/1_000_000_000:.2f}B"
    if abs(value) >= 1_000_000:
        return f"${value/1_000_000:.2f}M"
    if abs(value) >= 1_000:
        return f"${value/1_000:.1f}K"
    return f"${value:,.0f}"

# Prefer a CSV stored beside app.py; otherwise show uploader
data_path = Path(__file__).with_name("Startup_Funding.csv")
if data_path.exists():
    raw_df = load_data(str(data_path))
    st.sidebar.success("Dataset loaded from project folder")
else:
    st.sidebar.info("Upload Startup_Funding.csv to get started.")
    uploaded = st.sidebar.file_uploader("Upload startup funding CSV", type=["csv"])
    if uploaded is None:
        st.markdown("""
        <div class="hero">
            <h1>🚀 Startup Funding Intelligence</h1>
            <p>Explore India's startup ecosystem, funding trends, industries and investors.</p>
        </div>
        """, unsafe_allow_html=True)
        st.warning("Add `Startup_Funding.csv` in the same GitHub repository as `app.py`, or upload it using the sidebar.")
        st.stop()
    raw_df = load_data(uploaded)

df = standardize_columns(raw_df)

if df.empty:
    st.error("The uploaded dataset is empty.")
    st.stop()

# ---------------- HEADER ----------------
st.markdown("""
<div class="hero">
    <h1>🚀 Startup Funding Intelligence</h1>
    <p>Interactive analysis of startup investments, funding patterns, industries, cities and investors.</p>
</div>
""", unsafe_allow_html=True)

# ---------------- SIDEBAR FILTERS ----------------
st.sidebar.title("🎛️ Dashboard Filters")

def multiselect_filter(label, column):
    options = sorted([x for x in df[column].dropna().unique().tolist()
                      if str(x).strip() != ""])
    return st.sidebar.multiselect(label, options, default=[])

industry_selected = multiselect_filter("Industry", "Industry_Vertical")
city_selected = multiselect_filter("City", "City")
investment_selected = multiselect_filter("Investment Type", "Investment_Type")

filtered = df.copy()
if industry_selected:
    filtered = filtered[filtered["Industry_Vertical"].isin(industry_selected)]
if city_selected:
    filtered = filtered[filtered["City"].isin(city_selected)]
if investment_selected:
    filtered = filtered[filtered["Investment_Type"].isin(investment_selected)]

valid_years = filtered["Year"].dropna()
if not valid_years.empty:
    min_year, max_year = int(valid_years.min()), int(valid_years.max())
    if min_year < max_year:
        year_range = st.sidebar.slider("Funding Year", min_year, max_year, (min_year, max_year))
        filtered = filtered[filtered["Year"].between(year_range[0], year_range[1])]
    else:
        st.sidebar.caption(f"Available year: {min_year}")

if st.sidebar.button("↻ Reset filters"):
    st.rerun()

# ---------------- KPI CARDS ----------------
total_records = len(filtered)
total_startups = filtered["Startup_Name"].replace("Not Mentioned", np.nan).nunique()
total_funding = filtered["Amount_in_USD"].sum()
avg_funding = filtered["Amount_in_USD"].mean()
total_cities = filtered["City"].replace("Not Mentioned", np.nan).nunique()
total_investors = filtered["Investors_Name"].replace("Not Mentioned", np.nan).nunique()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Funding Records", f"{total_records:,}")
k2.metric("Unique Startups", f"{total_startups:,}")
k3.metric("Total Funding", money_short(total_funding))
k4.metric("Average Funding", money_short(avg_funding))
k5.metric("Cities", f"{total_cities:,}")

st.caption(f"Investor names recorded: {total_investors:,}  |  Showing {len(filtered):,} of {len(df):,} records")

if filtered.empty:
    st.warning("No records match the selected filters. Change or reset the filters.")
    st.stop()

# ---------------- TABS ----------------
tab_overview, tab_industry, tab_geography, tab_investors, tab_data = st.tabs(
    ["📊 Overview", "🏭 Industry Analysis", "📍 City Analysis", "🤝 Investors & Deals", "📄 Explore Data"]
)

plot_template = "plotly_white"

with tab_overview:
    st.markdown('<div class="section-title">Funding Overview</div>', unsafe_allow_html=True)
    left, right = st.columns(2)

    yearly = (filtered.dropna(subset=["Year"])
              .groupby("Year", as_index=False)["Amount_in_USD"].sum())
    with left:
        if not yearly.empty:
            fig = px.line(yearly, x="Year", y="Amount_in_USD", markers=True,
                          title="Total Funding by Year", template=plot_template)
            fig.update_traces(line=dict(width=3), marker=dict(size=8))
            fig.update_yaxes(tickprefix="$", tickformat="~s")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No valid dates available for yearly analysis.")

    monthly_df = filtered.dropna(subset=["Date"]).copy()
    if not monthly_df.empty:
        monthly_df["Month"] = monthly_df["Date"].dt.month_name()
        monthly_df["Month_No"] = monthly_df["Date"].dt.month
        monthly = (monthly_df.groupby(["Month_No", "Month"], as_index=False)
                   .size().sort_values("Month_No"))
        with right:
            fig = px.bar(monthly, x="Month", y="size", title="Funding Deals by Month",
                         template=plot_template, color="size", color_continuous_scale="Teal")
            st.plotly_chart(fig, use_container_width=True)
    else:
        with right:
            st.info("No valid dates available for monthly analysis.")

    left, right = st.columns(2)
    deal_counts = filtered["Investment_Type"].value_counts().head(10).reset_index()
    deal_counts.columns = ["Investment_Type", "Deals"]
    with left:
        fig = px.bar(deal_counts.sort_values("Deals"), x="Deals", y="Investment_Type",
                     orientation="h", title="Top 10 Investment Types by Deal Count",
                     template=plot_template, color="Deals", color_continuous_scale="Blues")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        funding_dist = filtered.dropna(subset=["Amount_in_USD"])
        if not funding_dist.empty:
            fig = px.histogram(funding_dist, x="Amount_in_USD", nbins=35,
                               title="Funding Amount Distribution", template=plot_template)
            fig.update_xaxes(tickprefix="$", tickformat="~s")
            st.plotly_chart(fig, use_container_width=True)

    st.markdown('<div class="insight">💡 <b>How to read this page:</b> Use the filters to compare funding activity across industries, cities, investment types and years. Funding amounts are shown in USD.</div>', unsafe_allow_html=True)

with tab_industry:
    st.markdown('<div class="section-title">Which industries attract the most funding?</div>', unsafe_allow_html=True)
    industry_deals = filtered["Industry_Vertical"].value_counts().head(12).reset_index()
    industry_deals.columns = ["Industry", "Startup_Records"]
    industry_funding = (filtered.groupby("Industry_Vertical", as_index=False)["Amount_in_USD"]
                        .sum().sort_values("Amount_in_USD", ascending=False).head(12))
    a, b = st.columns(2)
    with a:
        fig = px.bar(industry_deals.sort_values("Startup_Records"), x="Startup_Records", y="Industry",
                     orientation="h", title="Top Industries by Number of Funding Records",
                     template=plot_template, color="Startup_Records", color_continuous_scale="Purples")
        st.plotly_chart(fig, use_container_width=True)
    with b:
        fig = px.bar(industry_funding.sort_values("Amount_in_USD"), x="Amount_in_USD",
                     y="Industry_Vertical", orientation="h",
                     title="Top Industries by Total Funding", template=plot_template,
                     color="Amount_in_USD", color_continuous_scale="Teal")
        fig.update_xaxes(tickprefix="$", tickformat="~s")
        st.plotly_chart(fig, use_container_width=True)

    if not industry_funding.empty:
        top_industry = industry_funding.iloc[0]
        st.markdown(f'<div class="insight">🏆 <b>Top funded industry in the current selection:</b> {top_industry["Industry_Vertical"]} — {money_short(top_industry["Amount_in_USD"])} in recorded funding.</div>', unsafe_allow_html=True)

with tab_geography:
    st.markdown('<div class="section-title">Where are startups raising funds?</div>', unsafe_allow_html=True)
    city_deals = filtered[filtered["City"] != "Not Mentioned"]["City"].value_counts().head(12).reset_index()
    city_deals.columns = ["City", "Funding_Records"]
    city_funding = (filtered[filtered["City"] != "Not Mentioned"]
                    .groupby("City", as_index=False)["Amount_in_USD"].sum()
                    .sort_values("Amount_in_USD", ascending=False).head(12))
    a, b = st.columns(2)
    with a:
        if not city_deals.empty:
            fig = px.bar(city_deals.sort_values("Funding_Records"), x="Funding_Records", y="City",
                         orientation="h", title="Top Cities by Funding Records",
                         template=plot_template, color="Funding_Records", color_continuous_scale="Blues")
            st.plotly_chart(fig, use_container_width=True)
    with b:
        if not city_funding.empty:
            fig = px.bar(city_funding.sort_values("Amount_in_USD"), x="Amount_in_USD", y="City",
                         orientation="h", title="Top Cities by Total Funding",
                         template=plot_template, color="Amount_in_USD", color_continuous_scale="Teal")
            fig.update_xaxes(tickprefix="$", tickformat="~s")
            st.plotly_chart(fig, use_container_width=True)

with tab_investors:
    st.markdown('<div class="section-title">Investor and deal analysis</div>', unsafe_allow_html=True)
    inv = filtered[filtered["Investors_Name"] != "Not Mentioned"].copy()
    # Investor strings may contain multiple names; this view ranks recorded investor fields.
    investor_counts = inv["Investors_Name"].value_counts().head(12).reset_index()
    investor_counts.columns = ["Investor", "Records"]
    a, b = st.columns(2)
    with a:
        if not investor_counts.empty:
            fig = px.bar(investor_counts.sort_values("Records"), x="Records", y="Investor",
                         orientation="h", title="Most Frequently Recorded Investors",
                         template=plot_template, color="Records", color_continuous_scale="Purples")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Investor names are not available for this selection.")
    with b:
        deal_funding = (filtered.groupby("Investment_Type", as_index=False)["Amount_in_USD"]
                        .sum().sort_values("Amount_in_USD", ascending=False).head(10))
        fig = px.bar(deal_funding.sort_values("Amount_in_USD"), x="Amount_in_USD",
                     y="Investment_Type", orientation="h",
                     title="Investment Types by Total Funding", template=plot_template,
                     color="Amount_in_USD", color_continuous_scale="Teal")
        fig.update_xaxes(tickprefix="$", tickformat="~s")
        st.plotly_chart(fig, use_container_width=True)

with tab_data:
    st.markdown('<div class="section-title">Search and download startup funding records</div>', unsafe_allow_html=True)
    search = st.text_input("Search startup, industry, city or investor", placeholder="Type a keyword...")
    view = filtered.copy()
    if search:
        mask = view.astype(str).apply(lambda col: col.str.contains(search, case=False, na=False)).any(axis=1)
        view = view[mask]
    show_cols = [c for c in ["Date", "Startup_Name", "Industry_Vertical", "City",
                             "Investment_Type", "Investors_Name", "Amount_in_USD", "Remarks"]
                 if c in view.columns]
    st.dataframe(view[show_cols].sort_values("Date", ascending=False, na_position="last"),
                 use_container_width=True, hide_index=True)
    csv = view.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Download filtered data as CSV", data=csv,
                       file_name="filtered_startup_funding.csv", mime="text/csv")

st.markdown("---")
st.markdown(
    "<div style='text-align:center;color:#69758d;font-size:0.85rem;'>"
    "Startup Funding Intelligence Dashboard • Built with Python, Streamlit, Pandas and Plotly"
    "</div>", unsafe_allow_html=True
)
