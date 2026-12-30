# Changelog

## Unreleased

* Set a separate age limit for stale drafts with --draft-days.
  When omitted, drafts still use --stale-days.

## 1.0.0 - 2026-11-28

Initial release.

* WordPress posts audit over a posts CSV export: published
  posts not updated in more than --stale-days (default 365),
  thin posts under --min-words (default 300), posts with no
  featured image, no excerpt, or no category, duplicate
  titles and slugs, stale drafts older than the same
  threshold, posts whose last-modified date is before their
  publish date, and bad data.
* A refresh priority table with the published posts that
  have findings, ranked by days since update and then by
  views, both highest first, so the oldest high-traffic
  post is the one to refresh first, plus summary counts
  for published and draft posts, stale and thin posts,
  duplicate titles and slugs, and total views and words.
* Stale and thin rules use strict thresholds: a post
  updated exactly --stale-days ago passes, and a post
  with exactly --min-words words passes.
* Drafts are checked only for going stale, using the last
  modified date or the published date when no modified
  date is recorded; scheduled posts skip the content
  checks, and a scheduled post's modified date being
  before its future publish date is not an error.
* Data quality checks: duplicate titles compared
  case-insensitively with collapsed whitespace, duplicate
  slugs compared case-insensitively, malformed rows,
  invalid or missing dates, invalid word counts and view
  counts, missing titles and slugs, and unknown statuses.
* Featured image and excerpt columns accept yes/no flags,
  and also the real values an export holds: an image URL
  counts as a featured image, and excerpt text counts as
  an excerpt.
* Defensive date parsing (ISO 8601 with or without a
  timezone, plus common day/month/year forms); a bad row
  is reported as a finding and never crashes the run.
  UTF-8 BOM headers and extra columns handled.
* Findings carry a post id, a rule name, a severity (error
  or warning), and a message; errors and warnings are
  counted in the summary.
* Text and --json output, --out file output, --stale-days,
  --min-words, and --as-of thresholds, and a --check CI
  gate that exits 1 on errors (and on warnings with
  --strict).
* Zero dependencies, Python 3.9 or newer.
