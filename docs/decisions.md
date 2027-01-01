# Design decisions

Short records of choices worth defending in a review or interview.

## D1: Generate the sources instead of committing them

`feature-data` writes the parquet files from a seed in about a second. Committed binaries would
be hard to review and would need replacing whenever the generator changes. Trade-off: a clean
clone needs one more command before features can be read.

## D2: Two feature views with different cadences

Billing changes monthly and support tickets weekly. With a single table updated on one
schedule, a join on the wrong timestamp could still return plausible values. With two
cadences, each training row has to find its own latest snapshot in each view.

## D3: `event_timestamp` is when the value became known

Feast selects rows by `event_timestamp` only. A monthly total stamped with the start of its
month would be joined to labels from days on which it did not exist yet. Here a snapshot is
stamped when it is taken and excludes its own day. Delay between taking a snapshot and it
reaching the store is not modelled.

## D4: A ttl of two snapshot intervals

One missed snapshot still returns the previous value. After two, the feature is null, which is
easier to notice than a stale number.

## D5: Test the schema against the files

`feast apply` succeeds even when a source file is missing or has different column types, so a
passing apply says little about the data. A test compares every declared field with the parquet
schema, and another reads all features back through Feast.
