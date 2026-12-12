"""Cross-source checks: compare lap tables against official results."""
from __future__ import annotations

import pandas as pd


def compare_laps_to_results(laps: pd.DataFrame, results: pd.DataFrame) -> pd.DataFrame:
    """Per driver: laps present in the lap table vs official laps completed.

    `lap_gap` = table laps - official laps. A gap of 0 or a small positive number is expected
    (a classified driver's in-lap rows can include a final partial lap); large negative numbers
    mean missing laps in the lap table, large positive numbers mean extra rows.
    """
    per_driver = (
        laps.groupby("DriverNumber")
        .agg(table_laps=("LapNumber", "nunique"), timed_laps=("LapTimeS", "count"))
        .reset_index()
    )
    merged = per_driver.merge(
        results[["DriverNumber", "Driver", "LapsCompleted", "Status"]], on="DriverNumber", how="outer"
    )
    merged["lap_gap"] = merged["table_laps"] - merged["LapsCompleted"]
    return merged.sort_values("DriverNumber").reset_index(drop=True)
