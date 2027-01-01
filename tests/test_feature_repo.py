"""Register the real ``feature_repo`` in a temporary directory and read from it."""

import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest
from feast import FeatureStore
from feast.type_map import pa_to_feast_value_type

from feature_platform.cli import write_sources

REPO = Path(__file__).parents[1] / "feature_repo"
FEATURES = {
    "customer_billing": [
        "tenure_months",
        "monthly_charges",
        "contract_type",
        "payment_method",
        "internet_service",
        "paperless_billing",
    ],
    "customer_support": ["support_tickets_90d"],
}


def feast_apply(repo: Path) -> str:
    command = [sys.executable, "-m", "feast.cli.cli", "-c", str(repo), "apply"]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    repo = tmp_path_factory.mktemp("feast") / "feature_repo"
    shutil.copytree(REPO, repo, ignore=shutil.ignore_patterns("data", "__pycache__"))
    write_sources(repo / "data", n_customers=60, seed=5)
    feast_apply(repo)
    return repo


@pytest.fixture(scope="module")
def store(repo):
    return FeatureStore(repo_path=str(repo))


def test_apply_registers_the_entity_and_feature_views(store):
    assert [entity.name for entity in store.list_entities()] == ["customer"]
    views = {view.name: [f.name for f in view.features] for view in store.list_feature_views()}
    assert views == FEATURES


def test_applying_again_changes_nothing(repo):
    assert "No changes to registry" in feast_apply(repo)


def test_declared_types_match_the_source_files(repo, store):
    """``feast apply`` accepts a schema that the parquet file does not have."""
    for view in store.list_feature_views():
        columns = pq.read_schema(repo / view.batch_source.path)
        declared = {field.name: field.dtype.to_value_type() for field in view.schema}
        actual = {
            name: pa_to_feast_value_type(str(columns.field(name).type))
            for name in columns.names
            if name != view.batch_source.timestamp_field
        }
        assert declared == actual


def test_historical_features_return_the_snapshot_values(repo, store):
    billing = pd.read_parquet(repo / "data/billing_snapshots.parquet")
    support = pd.read_parquet(repo / "data/support_snapshots.parquet")
    month = pd.Timestamp("2026-06-01", tz="UTC")  # a Monday: both tables have a snapshot
    both = billing.merge(support, on=["customer_id", "event_timestamp"])
    expected = both[both["event_timestamp"] == month]
    assert len(expected) > 50

    references = [f"{view}:{name}" for view, names in FEATURES.items() for name in names]
    retrieved = store.get_historical_features(
        entity_df=expected[["customer_id", "event_timestamp"]], features=references
    ).to_df()

    def ordered(table):
        return table.sort_values("customer_id", ignore_index=True)[list(expected.columns)]

    pd.testing.assert_frame_equal(ordered(retrieved), ordered(expected), check_dtype=False)
