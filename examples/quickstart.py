"""README quickstart: expand a weekly series with a missing release to daily bars.

Run from a checkout after ``pip install -e .``::

    python examples/quickstart.py
"""

from __future__ import annotations

import pandas as pd

from timeseries_expand import expand


def main() -> None:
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


if __name__ == "__main__":
    main()
