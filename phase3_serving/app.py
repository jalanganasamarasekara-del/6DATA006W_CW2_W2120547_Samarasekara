"""Phase 3.3 - local Streamlit dashboard over Cosmos DB (falls back to exported Gold Parquet).

Run from repo root:  streamlit run phase3_serving/app.py
Env: COSMOS_ENDPOINT, COSMOS_KEY  (or none -> reads data/derived/gold_export.parquet)
"""
import os
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

st.set_page_config(page_title="GlobalMart - Electronics", layout="wide")

QUERY = "SELECT c.product_id, c.category, c.primary_metric, c.secondary_metric, c.target_label FROM c"
FALLBACK = "data/derived/gold_export.parquet"


@st.cache_resource
def get_container():
    from azure.cosmos import CosmosClient

    client = CosmosClient(os.environ["COSMOS_ENDPOINT"], credential=os.environ["COSMOS_KEY"])
    return client.get_database_client("retail").get_container_client("products")


@st.cache_data(ttl=300, show_spinner="Loading products ...")
def load_products():
    """Cached for 5 minutes: widget changes re-run the script but do not re-query Cosmos DB."""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    if os.getenv("COSMOS_ENDPOINT") and os.getenv("COSMOS_KEY"):
        try:
            items = list(get_container().query_items(QUERY, enable_cross_partition_query=True))
            return pd.DataFrame(items), "Azure Cosmos DB (retail/products)", stamp
        except Exception as exc:  # noqa: BLE001 - show the reason, then fall back
            st.warning(f"Cosmos DB unavailable ({exc.__class__.__name__}); using Gold Parquet export.")
    g = pd.read_parquet(FALLBACK).rename(
        columns={
            "avg_primary_metric": "primary_metric",
            "avg_secondary_metric": "secondary_metric",
            "positive_target_rate": "target_label",
        }
    )
    return g, "Gold Parquet export (after teardown)", stamp


df, source, retrieved = load_products()

st.title("GlobalMart - Consumer Electronics Explorer")
st.caption(f"Source: {source} | retrieved {retrieved} | values are native Kaggle fields")

categories = ["All"] + sorted(df["category"].dropna().unique().tolist())
choice = st.sidebar.selectbox("Electronics category", categories)
view = df if choice == "All" else df[df["category"] == choice]

c1, c2, c3 = st.columns(3)
c1.metric("Products", f"{len(view):,}")
c2.metric("Mean price (currency units as published)", f"{view['primary_metric'].mean():,.2f}")
c3.metric("Mean satisfaction (1-5)", f"{view['secondary_metric'].mean():.2f}")

st.subheader("Distribution of customer satisfaction (1 = lowest, 5 = highest)")
dist = view["secondary_metric"].round().value_counts().sort_index()
st.bar_chart(dist.rename("Number of products"))

st.subheader("10 lowest-rated products")
lowest = (
    view.sort_values(["secondary_metric", "product_id"])
    .head(10)
    .rename(
        columns={
            "product_id": "Product ID",
            "category": "Category",
            "primary_metric": "Price (currency units as published)",
            "secondary_metric": "Satisfaction (1-5)",
        }
    )[["Product ID", "Category", "Price (currency units as published)", "Satisfaction (1-5)"]]
)
st.dataframe(lowest, hide_index=True)
st.caption("Ties on satisfaction are broken by Product ID (ascending) so the list is deterministic.")
