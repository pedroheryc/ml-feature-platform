"""Entities and feature views for the churn features. ``feast apply`` registers them."""

from datetime import timedelta

from feast import Entity, FeatureView, Field, FileSource, ValueType
from feast.types import Bool, Float64, Int64, String

customer = Entity(
    name="customer",
    join_keys=["customer_id"],
    value_type=ValueType.STRING,
    description="A subscriber who may churn",
)

billing_source = FileSource(
    name="billing_snapshots",
    path="data/billing_snapshots.parquet",
    timestamp_field="event_timestamp",
)

support_source = FileSource(
    name="support_snapshots",
    path="data/support_snapshots.parquet",
    timestamp_field="event_timestamp",
)

# Each ttl is two snapshot intervals: one missed snapshot is tolerated, two are not.
customer_billing = FeatureView(
    name="customer_billing",
    description="Monthly snapshot of tenure, charges and contract",
    entities=[customer],
    ttl=timedelta(days=62),
    schema=[
        Field(name="tenure_months", dtype=Int64),
        Field(name="monthly_charges", dtype=Float64),
        Field(name="contract_type", dtype=String),
        Field(name="payment_method", dtype=String),
        Field(name="internet_service", dtype=String),
        Field(name="paperless_billing", dtype=Bool),
    ],
    source=billing_source,
)

customer_support = FeatureView(
    name="customer_support",
    description="Weekly count of support tickets opened in the previous 90 days",
    entities=[customer],
    ttl=timedelta(days=14),
    schema=[Field(name="support_tickets_90d", dtype=Int64)],
    source=support_source,
)
