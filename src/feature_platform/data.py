"""Seeded customer history, as the two source tables behind the feature views.

Value ranges match the synthetic customers of ml-churn-serving, but each customer has a
history: monthly billing snapshots and weekly support snapshots. A row's ``event_timestamp``
is the moment the snapshot is taken, and its values only use what happened before then.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

CONTRACT_TYPES = ("month-to-month", "one-year", "two-year")
PAYMENT_METHODS = ("credit-card", "bank-transfer", "electronic-check", "mailed-check")
INTERNET_SERVICES = ("none", "dsl", "fiber")
BASE_CHARGES = np.array([25.0, 55.0, 85.0])

START = pd.Timestamp("2026-01-01", tz="UTC")
END = pd.Timestamp("2026-07-01", tz="UTC")
TICKET_WINDOW_DAYS = 90
TICKETS_PER_WINDOW = 1.2
SERVICE_CHANGE_RATE = 0.3
MAX_TENURE_DAYS = 72 * 30

# One random stream per group of quantities, so changing one table leaves the other intact.
_SIGNUP_STREAM, _BILLING_STREAM, _SUPPORT_STREAM = range(3)


def _rng(seed: int, stream: int) -> np.random.Generator:
    return np.random.default_rng([seed, stream])


def generate_signups(n_customers: int = 500, seed: int = 42) -> pd.DataFrame:
    """Return one row per customer with the day they signed up, some of them after ``START``."""
    if n_customers <= 0:
        raise ValueError("n_customers must be positive")
    days_before_end = _rng(seed, _SIGNUP_STREAM).integers(1, MAX_TENURE_DAYS + 1, size=n_customers)
    return pd.DataFrame(
        {
            "customer_id": [f"c{i:06d}" for i in range(1, n_customers + 1)],
            "signup_date": END - pd.to_timedelta(days_before_end, unit="D"),
        }
    )


def generate_billing(signups: pd.DataFrame, seed: int = 42) -> pd.DataFrame:
    """Return monthly snapshots of tenure, charges and contract, from signup to ``END``.

    Some customers change internet service once, which also changes what they pay.
    """
    rng = _rng(seed, _BILLING_STREAM)
    n = len(signups)
    months = pd.date_range(START, END, freq="MS")
    signup = signups["signup_date"]

    contract = rng.choice(CONTRACT_TYPES, size=n, p=[0.55, 0.25, 0.20])
    payment = rng.choice(PAYMENT_METHODS, size=n, p=[0.25, 0.25, 0.35, 0.15])
    paperless = rng.random(n) < 0.6
    first_service = rng.choice(len(INTERNET_SERVICES), size=n, p=[0.20, 0.35, 0.45])
    other_service = (first_service + rng.integers(1, len(INTERNET_SERVICES), size=n)) % len(
        INTERNET_SERVICES
    )
    changes = rng.random(n) < SERVICE_CHANGE_RATE
    change_month = np.where(changes, rng.integers(1, len(months), size=n), len(months))
    charge_offset = rng.normal(0, 12, size=n)

    snapshots = []
    for index, month in enumerate(months):
        service = np.where(index >= change_month, other_service, first_service)
        charges = np.clip(BASE_CHARGES[service] + charge_offset, 18.0, 130.0).round(2)
        # Snapshots fall on the 1st, so a month only completes on it for signups on a 1st.
        tenure = (
            (month.year - signup.dt.year) * 12
            + (month.month - signup.dt.month)
            - (signup.dt.day > 1)
        )
        snapshot = pd.DataFrame(
            {
                "customer_id": signups["customer_id"],
                "event_timestamp": month,
                "tenure_months": tenure.astype("int64"),
                "monthly_charges": charges,
                "contract_type": contract,
                "payment_method": payment,
                "internet_service": np.array(INTERNET_SERVICES)[service],
                "paperless_billing": paperless,
            }
        )
        snapshots.append(snapshot[signup <= month])
    return _sorted(pd.concat(snapshots))


def generate_support(signups: pd.DataFrame, seed: int = 42) -> pd.DataFrame:
    """Return weekly snapshots of the tickets each customer opened in the previous 90 days.

    Tickets are drawn per day and then counted, so consecutive snapshots overlap the way a
    real rolling window does. The day of the snapshot itself is never counted.
    """
    rng = _rng(seed, _SUPPORT_STREAM)
    first_day = START - pd.Timedelta(days=TICKET_WINDOW_DAYS)
    days = pd.date_range(first_day, END, freq="D", inclusive="left")
    tickets = rng.poisson(TICKETS_PER_WINDOW / TICKET_WINDOW_DAYS, size=(len(signups), len(days)))
    signup = signups["signup_date"]
    tickets[days.to_numpy() < signup.to_numpy()[:, None]] = 0

    snapshots = []
    for week in pd.date_range(START, END, freq="W-MON"):
        end = (week - first_day).days
        snapshot = pd.DataFrame(
            {
                "customer_id": signups["customer_id"],
                "event_timestamp": week,
                "support_tickets_90d": tickets[:, end - TICKET_WINDOW_DAYS : end].sum(axis=1),
            }
        )
        snapshots.append(snapshot[signup <= week])
    return _sorted(pd.concat(snapshots))


def _sorted(table: pd.DataFrame) -> pd.DataFrame:
    return table.sort_values(["event_timestamp", "customer_id"], ignore_index=True)
