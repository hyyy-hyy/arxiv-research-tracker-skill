---
name: arxiv-research-tracker
description: Fetch recent arXiv papers, exclude previously processed entries, rank them against a natural-language research topic, and produce Chinese or English Markdown research digests with paper summaries and trend analysis. Use when users ask for daily arXiv tracking, recent-paper discovery, personalized literature digests, research trend reports, or recurring arXiv monitoring by category or keyword.
---

# arXiv Research Tracker

Fetch metadata deterministically with the bundled scripts. Use model reasoning for semantic selection, summaries, and trend synthesis. Keep reports and state in the user's project rather than inside the Skill directory.

## Workflow

1. Resolve a project output directory. Default to `output/daily-arxiv` under the active project unless the user specifies another location.
2. Start from `assets/default-config.json`. Read `references/configuration.md` when changing categories, keywords, limits, or language.
3. Run `scripts/fetch_arxiv.py` with explicit config, output, and state paths. Capture the one-line JSON result printed by the script.
4. Read the returned candidate JSON. Treat it as the source of truth for titles, authors, dates, abstracts, category codes, identifiers, and links. Never invent missing metadata.
5. Rank all unseen candidates by semantic relevance to `research_topic`. Select no more than `max_selected` papers, preferring direct methodological or empirical relevance over incidental keyword matches.
6. Write a Markdown digest in the configured language. Include:
   - title and date;
   - a short overview and two to five research hotspots;
   - a compact table with title, relevance, category, and links;
   - one card per selected paper covering the problem, method, main contribution, evidence or evaluation, relevance, and one limitation or open question;
   - cross-paper trends, research questions, and actionable experiment ideas.
7. Clearly distinguish claims stated in abstracts from model inference. Paraphrase abstracts instead of copying long passages.
8. After the report exists and is non-empty, run `scripts/mark_seen.py` with the exact candidate JSON path, state path, and report path.
9. Return the report link plus fetched, recent, candidate, and selected counts.

## Empty and failed runs

- If no unseen candidates remain, create a brief zero-result report and commit the empty candidate set normally.
- If fetching, parsing, ranking, or report writing fails, preserve the previous state and report the error. Do not mark papers as seen.
- Mark every fetched candidate after a successful report, including candidates rejected by semantic ranking, so weak matches do not recur on every run.
- Do not send email, post messages, or publish files unless the user explicitly requests it.

## Custom requests

Translate user constraints into config or repeatable command overrides:

- arXiv areas -> `--category`
- exact search phrases -> `--keyword`
- time window -> `--lookback-days`
- retrieval cap -> `--max-results`
- report language, semantic topic, and final selection cap -> config fields

Use categories without keywords for broad discovery. Use keywords for recurring focused monitoring.

## Safety and provenance

- The fetcher only reads the public arXiv Atom API and writes local output files.
- The state update is intentionally separate from retrieval and only occurs after a report succeeds.
- Preserve upstream attribution in `references/upstream-license.txt` when redistributing this Skill.
