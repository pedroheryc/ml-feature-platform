import pandas as pd
import pytest

from feature_platform.cli import main


def test_writes_identical_files_for_the_same_seed(tmp_path, capsys):
    for run in ("first", "second"):
        main(["--customers", "50", "--seed", "3", "--out", str(tmp_path / run)])
    assert "billing_snapshots.parquet rows=" in capsys.readouterr().out
    names = sorted(path.name for path in (tmp_path / "first").iterdir())
    assert names == ["billing_snapshots.parquet", "support_snapshots.parquet"]
    for name in names:
        first, second = (tmp_path / run / name for run in ("first", "second"))
        assert first.read_bytes() == second.read_bytes()


def test_timestamps_keep_their_time_zone(tmp_path):
    main(["--customers", "5", "--out", str(tmp_path)])
    for path in tmp_path.iterdir():
        assert str(pd.read_parquet(path)["event_timestamp"].dt.tz) == "UTC"


@pytest.mark.parametrize("argument", [["--customers", "0"], ["--seed", "-1"]])
def test_rejects_invalid_arguments(tmp_path, argument):
    with pytest.raises(SystemExit):
        main([*argument, "--out", str(tmp_path)])
    assert not list(tmp_path.iterdir())
