# Adding your own race footage

Footage is never committed or redistributed. It stays in the git-ignored `footage/` folder, and the
repository only holds the code that plays it. Check that you may use a clip for research before you
add it (`docs/DATA_STATEMENT.md`).

1. Put H.264 MP4 or WebM files in `footage/`.
2. Describe them in `footage/manifest.json`:

```json
{
  "clips": [
    {
      "id": "monza-laps-10-12",
      "race_id": "2023_Italian_Grand_Prix",
      "title": "Monza, laps 10 to 12",
      "file": "monza-laps-10-12.mp4",
      "start_lap": 10,
      "end_lap": 12,
      "duration_s": 275.0,
      "lap_starts_s": [0.0, 91.5, 183.2],
      "source_note": "Where it came from and the licence it is held under"
    }
  ]
}
```

- `race_id` must match a downloaded race (`data/processed/laps/<race_id>.parquet`).
- `duration_s` is optional; the player reads the real length from the file.
- `lap_starts_s` is optional: the video time in seconds at which each lap from `start_lap` to
  `end_lap` begins, read off by hand. It links the lap slider and the video both ways. Without it the
  video plays but is not linked to the laps, and the panel says so.
- A clip is offered only if its file exists. A bad entry is skipped with a warning in the API log.

3. Run the API in local mode: `VISTA_DATA_MODE=local uv run uvicorn vista_api.main:app --reload`.
   The clip appears under its race in the Library.

Overlay boxes come from `footage/overlay/<id>.json`, which the perception stage writes in Phase 6.
Until then a clip plays without boxes. The overlay is drawn over the whole frame, so it assumes
the video is 16:9.
