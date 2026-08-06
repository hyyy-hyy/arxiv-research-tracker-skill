# Configuration reference

## Files and state

- Keep the reusable default at `assets/default-config.json`.
- Keep generated candidates, digests, and `state/seen.json` under the user's project output directory.
- Treat the state file as persistent. Deleting it intentionally causes old papers in the lookback window to be considered again.

## Configuration fields

| Field | Meaning |
|---|---|
| `research_topic` | Natural-language relevance target used by the model. |
| `categories` | arXiv category codes combined with OR. |
| `keywords` | Search phrases combined with OR and then ANDed with categories. Use an empty list for broad discovery. |
| `lookback_days` | Reject entries published before this rolling UTC window. |
| `max_results` | Maximum feed entries requested; valid range is 1-200. |
| `max_selected` | Maximum number of papers included in the final digest. |
| `language` | Preferred report language. |

## Command overrides

Repeat `--category` or `--keyword`, or use comma-separated values. Command values override the corresponding JSON field.

```powershell
python scripts/fetch_arxiv.py `
  --config assets/default-config.json `
  --output-dir D:/project/output/daily-arxiv `
  --state D:/project/output/daily-arxiv/state/seen.json `
  --category cs.CV --category cs.LG `
  --keyword "text-to-image" --keyword "diffusion model" `
  --lookback-days 7 --max-results 80
```

The fetcher prints a one-line JSON object containing the exact candidate JSON and Markdown paths. Use that path rather than guessing a timestamped filename.

## Retrieval guidance

- Use keywords for recurring runs to keep candidate volume and model cost bounded.
- Use categories without keywords for exploratory searches where recall matters more than cost.
- Increase `lookback_days` for the first run or after holidays; state-based deduplication prevents already processed papers from being repeated.
- Commit every fetched candidate after a successful report, including candidates rejected by semantic ranking. Otherwise irrelevant papers reappear every day.
