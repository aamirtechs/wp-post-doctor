# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a worst-offenders table

Title: Show the posts with the most findings

Description: After the refresh priority table, print a short
table of the five posts with the most findings (post id, title,
finding count, worst rule), so a blog owner can see at a glance
which posts to fix first. Posts with no findings are excluded.
Ties should break by post id.

Difficulty: Easy

Acceptance criteria: the table appears in text output with the
correct top five for the sample file (P-103 first with 4 findings,
then P-113 with 3, then P-106, P-120, and P-125, each with 2
findings, in post id order); JSON output is unchanged; a test
checks the table rows.

## 2. Add a per-category summary table

Title: Show a per-category breakdown after the summary

Description: Add a second table after the refresh priority
table, one row per category for published posts (category,
posts, total views, stale posts, thin posts, findings), so a
blog owner can see which section of the blog has decayed the
most. Posts with no category are grouped under `(no category)`.
Drafts and scheduled posts are excluded.

Difficulty: Easy

Acceptance criteria: the table appears with the correct rows
for the sample file (Tutorials: 8 posts, 55,500 views, 3 stale,
1 thin, 11 findings; WooCommerce: 3 posts, 32,500 views, 1
stale, 0 thin, 2 findings; Security: 2 posts, 29,200 views, 1
stale, 1 thin, 6 findings; SEO: 3 posts, 21,800 views, 0 stale,
0 thin, 3 findings; Troubleshooting: 1 post, 12,600 views, 0
stale, 1 thin, 1 finding; Development: 1 post, 11,200 views, 0
stale, 0 thin, 0 findings; Performance: 1 post, 6,100 views, 0
stale, 1 thin, 1 finding; Plugins: 1 post, 5,600 views, 0 stale,
0 thin, 0 findings; News: 1 post, 3,200 views, 0 stale, 0 thin,
1 finding; `(no category)`: 1 post, 2,900 views, 0 stale, 0
thin, 1 finding; Maintenance: 1 post, 0 views, 0 stale, 0 thin,
1 finding); JSON output is unchanged; a test checks the table
rows.

## 3. Support a separate stale threshold for drafts

Title: Let teams flag stale drafts sooner than stale posts

Description: Drafts and published posts go stale on different
clocks: an unfinished draft is a problem after a few months,
while a published post is fine for a year. Add a --draft-days
flag that sets the stale threshold for drafts only. When the
flag is absent, drafts keep using --stale-days, so current
behavior is unchanged.

Difficulty: Easy

Acceptance criteria: with --draft-days 100 a draft last touched
200 days before the as-of date is flagged as a stale draft and a
draft touched 50 days before is not; with --draft-days absent
the sample file still reports 2 stale drafts (P-108 and P-128);
a test covers both cases; README documents the flag.

## 4. Report the oldest published post in the summary

Title: Print the oldest published post

Description: Add one line to the text summary naming the
published post that has gone longest without an update (post
id, title, days since update), so a blog owner can act on the
worst case without reading the whole refresh table. When no
published post has a parseable last modified date, the line is
omitted.

Difficulty: Easy

Acceptance criteria: the line appears for the sample file naming
P-103, WordPress Security Checklist, at 1344.0 days since
update, and for the clean file naming C-203, WordPress Security
Checklist, at 365.0 days; it is omitted when no published post
has a parseable last modified date; JSON output is unchanged; a
test checks both cases.
