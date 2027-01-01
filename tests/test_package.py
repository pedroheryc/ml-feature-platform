import feast

import feature_platform


def test_package_and_feast_import():
    assert feature_platform.__doc__
    assert feast.FeatureStore
