"""Write the synthetic source tables that the Feast repo reads."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from feature_platform.data import generate_billing, generate_signups, generate_support

DEFAULT_OUT = Path("feature_repo/data")


def write_sources(directory: Path, n_customers: int = 500, seed: int = 42) -> dict[str, int]:
    """Write one parquet file per source table and return the row count of each."""
    signups = generate_signups(n_customers, seed)
    tables: dict[str, pd.DataFrame] = {
        "billing_snapshots": generate_billing(signups, seed),
        "support_snapshots": generate_support(signups, seed),
    }
    directory.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_parquet(directory / f"{name}.parquet", index=False)
    return {name: len(table) for name, table in tables.items()}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="feature-data", description=__doc__)
    parser.add_argument("--customers", type=int, default=500, help="default: 500")
    parser.add_argument("--seed", type=int, default=42, help="default: 42")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"default: {DEFAULT_OUT}")
    args = parser.parse_args(argv)
    if args.customers <= 0:
        parser.error("--customers must be positive")
    if args.seed < 0:
        parser.error("--seed must not be negative")

    for name, rows in write_sources(args.out, args.customers, args.seed).items():
        print(f"wrote {(args.out / name).as_posix()}.parquet rows={rows}")


if __name__ == "__main__":
    main()
