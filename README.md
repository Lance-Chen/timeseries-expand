# timeseries-expand

[![CI](https://github.com/Lance-Chen/timeseries-expand/actions/workflows/ci.yml/badge.svg)](https://github.com/Lance-Chen/timeseries-expand/actions)
[![PyPI](https://img.shields.io/pypi/v/timeseries-expand)](https://pypi.org/project/timeseries-expand/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

Expand a low-frequency time series onto a finer grid by carrying each value forward from its own timestamp until the next one.

`timeseries-expand` is a pandas helper for series published on an irregular calendar: a weekly index that slips to Wednesday when Monday is a holiday, a monthly print that skips a month, an annual figure needed on a daily index. It forward-fills. It does not interpolate, and it does not place a value on any timestamp earlier than the one you supplied.

The project is alpha. The public API is `expand`, `ExpandConfig`, `FrequencyExpander`, and `Frequency`, plus the `ts-expand` command.

## Why it exists

A low-frequency number is often about an earlier period than the day it becomes known. January CPI may be released in February. A weekly price index may be dated the day it is posted, and that day moves when a holiday delays the release.

Expanding that series by interpolating toward the next print, or by backward-filling from a period-end label, writes a not-yet-released value onto earlier dates. A model trained on that grid is fitting the future.

This library does not estimate a publication lag, and it does not keep vintages or revisions. It forward-fills from the timestamps in your frame, on the half-open interval `[T, T_next)`. If you date each row at the moment the figure was knowable, that figure appears only on that timestamp and later ones. A skipped release stays on the previous value instead of being bridged by the following print. Intervals that are long for the source cadence are marked so you can audit them.

## Install

Python 3.10 or newer. Runtime dependencies are `pandas` (>= 2.2) and `numpy`.

```bash
pip install timeseries-expand
```

From a checkout:

```bash
pip install -e ".[dev]"
```

## Quickstart

```python
import pandas as pd
from timeseries_expand import expand

# Publication dates, not the period each figure describes.
# The 2024-02-05 release is missing.
df = pd.DataFrame(
    {
        "timestamp": pd.to_datetime(
            [
                "2024-01-08",
                "2024-01-15",
                "2024-01-22",
                "2024-01-29",
                "2024-02-12",
            ]
        ),
        "value": [101.5, 102.3, 103.1, 102.8, 104.2],
    }
)

daily = expand(df, source_freq="W-MON", target_freq="D")

window = daily.loc[(daily["timestamp"] >= "2024-02-09") & (daily["timestamp"] <= "2024-02-12")]
print(window.to_string(index=False))
```

The same example is [`examples/quickstart.py`](examples/quickstart.py). It prints:

```text
                timestamp  value  gap_flag
2024-02-09 00:00:00+00:00  102.8     False
2024-02-10 00:00:00+00:00  102.8     False
2024-02-11 00:00:00+00:00  102.8     False
2024-02-12 00:00:00+00:00  104.2      True
```

`2024-02-05` was never published. Through `2024-02-11` the series still holds the 29 January value, `102.8`. The 12 February print, `104.2`, starts on that day only. `gap_flag` is true on that row because the gap is 14 days and the default weekly threshold is `7 * 1.5` days. The same call with `target_freq="h"` keeps `102.8` through `2024-02-11 23:00` UTC.

## What the expansion does

Given a frame with a timestamp column and a value column:

- Timestamps are parsed with `utc=True`. Naive values are read as UTC. Aware values are converted to UTC.
- The output index runs from the first timestamp through the last at `target_freq`, and every source timestamp is inserted into it. A release that misses the regular grid (Wednesday instead of Monday) keeps its real timestamp.
- `value` is forward-filled. The observation at `T` covers `[T, T_next)`. Nothing is filled before the first timestamp. With two or more distinct timestamps, the index stops at the last one: there is no extrapolation past the last publication.
- One distinct timestamp has no end, so the expander emits a short default run of target periods: 2 for yearly, monthly, and semi-monthly; 4 for quarterly; 7 for weekly; 24 for daily and hourly.
- `source_freq` does not snap dates onto a calendar. It only selects the expected spacing used for gap detection.
- `gap_flag` is true only on the source timestamp that ends an interval longer than `expected_days * gap_threshold_multiplier` (default multiplier `1.5`). Filled rows inside the gap stay `False`. `expected_days` is 366, 92, 31, 15, 7, 1, and 1 for `YE`, `QE`, `ME`, `SME`, `W-MON`, `D`, and `h`. The hourly alias uses one day, not one hour.
- `timezone` other than `"UTC"` converts the finished timestamps for display. `date_format`, if set, then applies `strftime` and the time column becomes strings.
- `start` and `end` must fall inside the input minimum and maximum, inclusive, or the call raises `ValueError`. `start > end` also raises `ValueError`. The grid is limited to that window, but forward-fill only sees source timestamps inside the window. If `start` sits between two publications, output begins at the next source timestamp in range, not at `start`, and the earlier value is not carried in.
- Duplicate timestamps: the last row is kept. Rows with a missing timestamp are dropped. A NaN value is filled from the previous observation, and a leading NaN is dropped. Gap detection looks at timestamp spacing only, so a NaN value is not itself a gap.
- The only implemented fill is forward fill. `FrequencyExpander.expand(..., how="nearest")` raises `NotImplementedError`.
- Unknown frequency strings raise `ValueError`. A coarser target than the source is not rejected; the table below is the set of coarser-to-finer expansions the tests cover.

## Frequencies

| Source \ target | QE | ME | SME | W-MON | D | h |
| --- | --- | --- | --- | --- | --- | --- |
| YE | yes | yes | yes | yes | yes | yes |
| QE |  | yes | yes | yes | yes | yes |
| ME |  |  | yes | yes | yes | yes |
| SME |  |  |  | yes | yes | yes |
| W-MON |  |  |  |  | yes | yes |
| D |  |  |  |  |  | yes |

That is 21 combinations. `h` is a valid alias and a valid target. Nothing in this set is finer than hourly.

`Frequency` members and their pandas aliases:

| Member | Alias |
| --- | --- |
| `Frequency.YEARLY` | `YE` |
| `Frequency.QUARTERLY` | `QE` |
| `Frequency.MONTHLY` | `ME` |
| `Frequency.SEMI_MONTHLY` | `SME` |
| `Frequency.WEEKLY` | `W-MON` |
| `Frequency.DAILY` | `D` |
| `Frequency.HOURLY` | `h` |

## API

### `expand`

```python
expand(
    df,
    source_freq,
    target_freq,
    *,
    timezone="UTC",
    gap_threshold_multiplier=1.5,
    time_col="timestamp",
    value_col="value",
    date_format=None,
    start=None,
    end=None,
)
```

`source_freq` and `target_freq` are aliases or `Frequency` values. The result has the time column, the value column, and `gap_flag`. Column names follow `time_col` and `value_col`. `start`, `end`, and `date_format` are optional; see the clipping and formatting rules above.

### `ExpandConfig` and `FrequencyExpander`

`FrequencyExpander.expand` takes an `ExpandConfig` and returns the same kind of frame. Use it when you want to reuse one configuration.

```python
import pandas as pd
from timeseries_expand import ExpandConfig, Frequency, FrequencyExpander

df = pd.DataFrame(
    {
        "timestamp": pd.to_datetime(["2024-01-08", "2024-01-15"]),
        "value": [101.5, 102.3],
    }
)
cfg = ExpandConfig(source_freq=Frequency.WEEKLY, target_freq=Frequency.DAILY)
result = FrequencyExpander().expand(df, cfg)
```

`Frequency.parse` accepts a member or one of the aliases above.

### Command line

`ts-expand` reads a CSV and writes a CSV. Both frequency flags are required to run a conversion. `--time-col` and `--value-col` default to `timestamp` and `value`. `--timezone` defaults to `UTC`.

```bash
ts-expand input.csv output.csv --source-freq W-MON --target-freq D
ts-expand input.csv output.csv --source-freq ME --target-freq D \
    --start 2024-03-31 --end 2024-06-30 --date-format "%Y-%m-%d"
```

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md). Tests live in `tests/` and use pytest and Hypothesis:

```bash
TZ=UTC pytest
```

Changes are recorded in [CHANGELOG.md](CHANGELOG.md). Issues: <https://github.com/Lance-Chen/timeseries-expand/issues>.

## License

Released under the MIT License. See [LICENSE](LICENSE).
