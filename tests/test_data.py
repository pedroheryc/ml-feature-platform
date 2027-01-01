import numpy as np
import pandas as pd
import pytest

from feature_platform.data import (
    END,
    START,
    generate_billing,
    generate_signups,
    generate_support,
)


@pytest.fixture(scope="module")
def signups():
    return generate_signups(n_customers=400, seed=7)


@pytest.fixture(scope="module")
def billing(signups):
    return generate_billing(signups, seed=7)


@pytest.fixture(scope="module")
def support(signups):
    return generate_support(signups, seed=7)


@pytest.mark.parametrize("generate", [generate_billing, generate_support])
def test_same_seed_gives_same_table_and_other_seed_does_not(signups, generate):
    pd.testing.assert_frame_equal(generate(signups, seed=7), generate(signups, seed=7))
    assert not generate(signups, seed=7).equals(generate(signups, seed=8))


def test_rejects_empty_population():
    with pytest.raises(ValueError, match="positive"):
        generate_signups(n_customers=0)


@pytest.mark.parametrize("table", ["billing", "support"])
def test_one_row_per_customer_and_snapshot_inside_the_window(table, request):
    rows = request.getfixturevalue(table)
    assert not rows.duplicated(["customer_id", "event_timestamp"]).any()
    assert not rows.isna().any().any()
    assert rows["event_timestamp"].between(START, END).all()


@pytest.mark.parametrize("table", ["billing", "support"])
def test_no_snapshot_before_signup(signups, table, request):
    rows = request.getfixturevalue(table).merge(signups, on="customer_id")
    assert (signups["signup_date"] > START).any()
    assert (rows["signup_date"] <= rows["event_timestamp"]).all()


def test_tenure_counts_complete_months():
    signups = pd.DataFrame(
        {
            "customer_id": ["first", "second"],
            "signup_date": pd.to_datetime(["2025-12-01", "2025-12-02"], utc=True),
        }
    )
    january = generate_billing(signups).query("event_timestamp == @START")
    assert january.set_index("customer_id")["tenure_months"].to_dict() == {"first": 1, "second": 0}


def test_tenure_grows_by_one_each_month(billing):
    steps = billing.groupby("customer_id")["tenure_months"].diff().dropna()
    assert (steps == 1).all()
    assert (billing["tenure_months"] >= 0).all()


def test_charges_change_only_with_the_internet_service(billing):
    groups = billing.groupby("customer_id")
    changed = groups["internet_service"].nunique() > 1
    assert changed.any() and not changed.all()
    assert (groups["monthly_charges"].nunique()[~changed] == 1).all()


def test_ticket_count_ignores_the_snapshot_day_and_days_past_the_window(monkeypatch):
    """Put a single ticket on a known day and check which snapshots count it."""
    opened = pd.Timestamp("2026-01-12", tz="UTC")  # a Monday, so also a snapshot day

    class OneTicket:
        def poisson(self, lam, size):
            tickets = np.zeros(size, dtype="int64")
            tickets[:, (opened - (START - pd.Timedelta(days=90))).days] = 1
            return tickets

    monkeypatch.setattr("feature_platform.data._rng", lambda seed, stream: OneTicket())
    signups = pd.DataFrame(
        {"customer_id": ["c1"], "signup_date": pd.to_datetime(["2025-01-01"], utc=True)}
    )
    support = generate_support(signups)
    counted = support.loc[support["support_tickets_90d"] == 1, "event_timestamp"]
    assert counted.min() == pd.Timestamp("2026-01-19", tz="UTC")
    assert counted.max() == pd.Timestamp("2026-04-06", tz="UTC")  # 84 days later; 91 is too old


def test_ticket_rate_matches_the_churn_serving_data(support, signups):
    tenured = signups.loc[signups["signup_date"] < START - pd.Timedelta(days=90), "customer_id"]
    mean = support.loc[support["customer_id"].isin(tenured), "support_tickets_90d"].mean()
    assert mean == pytest.approx(1.2, abs=0.15)
