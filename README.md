# ml-feature-platform

Point-in-time correct churn features with a local [Feast](https://feast.dev) repo. Runs on a
laptop CPU with synthetic data.

Part of a five-project MLOps portfolio; see the
[roadmap](https://github.com/pedroheryc/ml-churn-serving/blob/main/ROADMAP.md).

## Status

Milestone 1 in progress:

- [x] Local Feast repo with an entity and feature views (#1)
- [ ] Proof that historical retrieval is point-in-time correct (#2)
- [ ] Materialization and a train/serve consistency check (#3)

## Quickstart

Requires Python 3.11 or 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/pedroheryc/ml-feature-platform.git
cd ml-feature-platform
uv sync --locked
uv run --no-sync feature-data
uv run --no-sync feast -c feature_repo apply
```

`feature-data` writes the source tables:

```
wrote feature_repo/data/billing_snapshots.parquet rows=3378
wrote feature_repo/data/support_snapshots.parquet rows=12554
```

`feast apply` then registers the entity and the feature views:

```
Created project churn_features
Created entity customer
Created feature view customer_billing
Created feature view customer_support
```

## Features

Both views are keyed by `customer_id`. The features are the inputs of the
[ml-churn-serving](https://github.com/pedroheryc/ml-churn-serving) model.

| feature view | snapshot | ttl | features |
|---|---|---|---|
| `customer_billing` | 1st of each month | 62 days | `tenure_months`, `monthly_charges`, `contract_type`, `payment_method`, `internet_service`, `paperless_billing` |
| `customer_support` | every Monday | 14 days | `support_tickets_90d` |

The data covers 500 customers from January to June 2026, plus the billing snapshot of 1 July.
`event_timestamp` is the moment of the snapshot, and its values only use what happened before it.

## Read features as of a date

```python
import pandas as pd
from feast import FeatureStore

store = FeatureStore(repo_path="feature_repo")
customers = pd.DataFrame(
    {
        "customer_id": ["c000001", "c000001"],
        "event_timestamp": pd.to_datetime(["2026-02-10", "2026-05-20"], utc=True),
    }
)
features = ["customer_billing:tenure_months", "customer_support:support_tickets_90d"]
print(store.get_historical_features(entity_df=customers, features=features).to_df())
```

```
  customer_id           event_timestamp  tenure_months  support_tickets_90d
0     c000001 2026-02-10 00:00:00+00:00              1                    0
1     c000001 2026-05-20 00:00:00+00:00              4                    1
```

## Commands

| task | command |
|---|---|
| install | `uv sync --locked` |
| tests | `uv run --no-sync pytest` |
| lint | `uv run --no-sync ruff check . && uv run --no-sync ruff format --check .` |
| generate other data | `uv run --no-sync feature-data --customers 2000 --seed 7` |
| list feature views | `uv run --no-sync feast -c feature_repo feature-views list` |
| relock dependencies | `uv lock` |

## Limitations

- The data is synthetic; customers never cancel and there are no churn labels yet.
- Feast runs with its file offline store, SQLite online store and a file registry. That suits
  one machine, not concurrent writers.
- Point-in-time correctness is not proven yet and nothing is materialized to the online
  store; see the status list above.

## License

MIT.
