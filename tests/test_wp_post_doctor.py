"""Tests for wp_post_doctor."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import wp_post_doctor as wpd

AS_OF = datetime(2026, 11, 18, tzinfo=timezone.utc)

HEADER = ("post_id,title,slug,status,published_date,"
          "last_modified_date,word_count,category,"
          "featured_image,excerpt,views\n")

SAMPLE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "examples", "posts.csv")
CLEAN_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "examples", "clean.csv")
WARNINGS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "examples", "warnings-only.csv")


def make_post(**overrides):
    """Build one post dict with sane defaults."""
    post = {"id": "P-1",
            "title": "How to Speed Up WordPress",
            "slug": "how-to-speed-up-wordpress",
            "status": "published",
            "published_date": datetime(2026, 10, 1,
                                      tzinfo=timezone.utc),
            "last_modified_date": datetime(2026, 11, 10,
                                          tzinfo=timezone.utc),
            "word_count": 1450,
            "category": "Tutorials",
            "featured_image": True,
            "excerpt": True,
            "views": 1200,
            "word_count_invalid": False,
            "views_invalid": False,
            "line": 2}
    post.update(overrides)
    return post


def write_csv(text):
    """Write CSV text to a temp file and return its path."""
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".csv", delete=False, encoding="utf-8")
    handle.write(text)
    handle.close()
    return handle.name


def run_cli(*argv):
    """Run main() capturing stdout and stderr, return code/out/err."""
    buffer = io.StringIO()
    errors = io.StringIO()
    with redirect_stdout(buffer), redirect_stderr(errors):
        try:
            code = wpd.main(list(argv))
        except SystemExit as exc:
            code = exc.code
    return code, buffer.getvalue(), errors.getvalue()


def rules(findings):
    """Return the set of rule names in a findings list."""
    return {item.rule for item in findings}


def parse_text(text):
    """Parse CSV text in memory and return (posts, findings)."""
    path = write_csv(text)
    try:
        return wpd.parse_csv(path, AS_OF)
    finally:
        os.unlink(path)


class TestParseDate(unittest.TestCase):
    def test_iso_date_only(self):
        parsed = wpd.parse_date("2026-11-18")
        self.assertEqual(parsed, datetime(2026, 11, 18,
                                         tzinfo=timezone.utc))

    def test_iso_with_space(self):
        parsed = wpd.parse_date("2026-11-18 08:00")
        self.assertEqual(parsed, datetime(2026, 11, 18, 8, 0,
                                          tzinfo=timezone.utc))

    def test_iso_with_t_and_z(self):
        parsed = wpd.parse_date("2026-11-18T08:00:00Z")
        self.assertEqual(parsed, datetime(2026, 11, 18, 8, 0,
                                          tzinfo=timezone.utc))

    def test_day_month_year(self):
        parsed = wpd.parse_date("18/11/2026")
        self.assertEqual(parsed, datetime(2026, 11, 18,
                                         tzinfo=timezone.utc))

    def test_month_day_year(self):
        parsed = wpd.parse_date("11/18/2026")
        self.assertEqual(parsed, datetime(2026, 11, 18,
                                         tzinfo=timezone.utc))

    def test_empty_returns_none(self):
        self.assertIsNone(wpd.parse_date(""))
        self.assertIsNone(wpd.parse_date("   "))
        self.assertIsNone(wpd.parse_date(None))

    def test_unreadable_returns_none(self):
        self.assertIsNone(wpd.parse_date("not-a-date"))
        self.assertIsNone(wpd.parse_date("2026-13-40"))

    def test_days_between(self):
        earlier = datetime(2025, 1, 5, tzinfo=timezone.utc)
        self.assertEqual(wpd.days_between(earlier, AS_OF), 682.0)


class TestParseInt(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(wpd.parse_int("1450"), (1450, True))

    def test_with_commas(self):
        self.assertEqual(wpd.parse_int("18,200"), (18200, True))

    def test_empty_is_missing_not_invalid(self):
        self.assertEqual(wpd.parse_int(""), (None, True))
        self.assertEqual(wpd.parse_int("   "), (None, True))

    def test_non_numeric_is_invalid(self):
        self.assertEqual(wpd.parse_int("abc"), (None, False))

    def test_negative_is_invalid(self):
        self.assertEqual(wpd.parse_int("-5"), (None, False))

    def test_decimal_is_invalid(self):
        self.assertEqual(wpd.parse_int("12.5"), (None, False))


class TestParseFlag(unittest.TestCase):
    def test_yes_values(self):
        for value in ("yes", "Yes", "Y", "true", "1", "on"):
            self.assertTrue(wpd.parse_flag(value), value)

    def test_no_values(self):
        for value in ("no", "N", "false", "0", "off", "none", ""):
            self.assertFalse(wpd.parse_flag(value), value)

    def test_url_means_image(self):
        self.assertTrue(
            wpd.parse_flag("https://example.com/hero.jpg"))

    def test_excerpt_text_means_excerpt(self):
        self.assertTrue(
            wpd.parse_flag("A short summary of the post."))

    def test_none_is_false(self):
        self.assertFalse(wpd.parse_flag(None))


class TestParseCsv(unittest.TestCase):
    def test_header_aliases(self):
        text = ("id,post_title,post_name,post_status,post_date,"
                "post_modified,words,categories,image,"
                "post_excerpt,pageviews\n"
                "P-1,Hello,hello,publish,2026-10-01,2026-11-10,"
                "500,Tutorials,yes,yes,100\n")
        posts, findings = parse_text(text)
        self.assertEqual(findings, [])
        self.assertEqual(posts[0]["id"], "P-1")
        self.assertEqual(posts[0]["title"], "Hello")
        self.assertEqual(posts[0]["status"], "publish")
        self.assertEqual(posts[0]["word_count"], 500)
        self.assertEqual(posts[0]["views"], 100)

    def test_bom_header(self):
        text = ("\ufeff" + HEADER +
                "P-1,Hello,hello,published,2026-10-01,2026-11-10,"
                "500,Tutorials,yes,yes,100\n")
        posts, findings = parse_text(text)
        self.assertEqual(findings, [])
        self.assertEqual(len(posts), 1)

    def test_extra_columns_ignored(self):
        text = (HEADER.rstrip("\n") + ",author,extra\n"
                "P-1,Hello,hello,published,2026-10-01,2026-11-10,"
                "500,Tutorials,yes,yes,100,Amir,x\n")
        posts, findings = parse_text(text)
        self.assertEqual(findings, [])
        self.assertEqual(len(posts), 1)

    def test_missing_post_id_column(self):
        text = ("title,slug\nHello,hello\n")
        path = write_csv(text)
        try:
            with self.assertRaises(ValueError) as caught:
                wpd.parse_csv(path, AS_OF)
            self.assertIn("no post_id column", str(caught.exception))
        finally:
            os.unlink(path)

    def test_empty_file(self):
        path = write_csv("")
        try:
            with self.assertRaises(ValueError) as caught:
                wpd.parse_csv(path, AS_OF)
            self.assertIn("empty", str(caught.exception))
        finally:
            os.unlink(path)

    def test_missing_file(self):
        with self.assertRaises(ValueError) as caught:
            wpd.parse_csv("/tmp/does-not-exist-wpd.csv", AS_OF)
        self.assertIn("cannot read", str(caught.exception))

    def test_malformed_row_skipped(self):
        text = (HEADER +
                "P-1,Hello,hello,published,2026-10-01,2026-11-10,"
                "500,Tutorials,yes,yes,100\n"
                "P-2,Bad Row,2026-11-01\n"
                "P-3,World,world,published,2026-10-02,2026-11-11,"
                "600,News,yes,yes,200\n")
        posts, findings = parse_text(text)
        self.assertEqual(len(posts), 2)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "malformed-row")
        self.assertEqual(findings[0].severity, "error")
        self.assertEqual(findings[0].post, "row 3")

    def test_blank_lines_skipped(self):
        text = (HEADER +
                "P-1,Hello,hello,published,2026-10-01,2026-11-10,"
                "500,Tutorials,yes,yes,100\n\n"
                "P-2,World,world,published,2026-10-02,2026-11-11,"
                "600,News,yes,yes,200\n")
        posts, findings = parse_text(text)
        self.assertEqual(len(posts), 2)
        self.assertEqual(findings, [])

    def test_invalid_date_reported_row_still_audited(self):
        text = (HEADER +
                "P-1,Hello,hello,published,2026-10-01,not-a-date,"
                "500,Tutorials,yes,yes,100\n")
        posts, findings = parse_text(text)
        self.assertEqual(len(posts), 1)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "invalid-date")
        self.assertIsNone(posts[0]["last_modified_date"])

    def test_invalid_word_count(self):
        text = (HEADER +
                "P-1,Hello,hello,published,2026-10-01,2026-11-10,"
                "abc,Tutorials,yes,yes,100\n")
        posts, findings = parse_text(text)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "invalid-word-count")
        self.assertTrue(posts[0]["word_count_invalid"])

    def test_invalid_views(self):
        text = (HEADER +
                "P-1,Hello,hello,published,2026-10-01,2026-11-10,"
                "500,Tutorials,yes,yes,abc\n")
        posts, findings = parse_text(text)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "invalid-views")
        self.assertTrue(posts[0]["views_invalid"])

    def test_empty_word_count_is_missing_not_invalid(self):
        text = (HEADER +
                "P-1,Hello,hello,published,2026-10-01,2026-11-10,"
                ",Tutorials,yes,yes,100\n")
        posts, findings = parse_text(text)
        self.assertEqual(findings, [])
        self.assertIsNone(posts[0]["word_count"])


class TestAuditStaleAndThin(unittest.TestCase):
    def test_stale_post(self):
        post = make_post(
            published_date=datetime(2024, 11, 1,
                                    tzinfo=timezone.utc),
            last_modified_date=datetime(2025, 1, 5,
                                        tzinfo=timezone.utc))
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"stale-post"})
        self.assertIn("682.0 days ago", findings[0].message)

    def test_stale_boundary_exactly_365_days_passes(self):
        post = make_post(
            published_date=datetime(2025, 1, 1,
                                    tzinfo=timezone.utc),
            last_modified_date=datetime(2025, 11, 18,
                                        tzinfo=timezone.utc))
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(findings, [])

    def test_stale_boundary_366_days_fails(self):
        post = make_post(
            published_date=datetime(2025, 1, 1,
                                    tzinfo=timezone.utc),
            last_modified_date=datetime(2025, 11, 17,
                                        tzinfo=timezone.utc))
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"stale-post"})

    def test_stale_days_flag(self):
        post = make_post(
            published_date=datetime(2024, 11, 1,
                                    tzinfo=timezone.utc),
            last_modified_date=datetime(2025, 1, 5,
                                        tzinfo=timezone.utc))
        self.assertEqual(wpd.audit([post], AS_OF, stale_days=2000),
                         [])

    def test_thin_post(self):
        post = make_post(word_count=180)
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"thin-post"})
        self.assertIn("180 words", findings[0].message)

    def test_thin_boundary_exactly_300_passes(self):
        post = make_post(word_count=300)
        self.assertEqual(wpd.audit([post], AS_OF), [])

    def test_thin_boundary_299_fails(self):
        post = make_post(word_count=299)
        self.assertEqual(rules(wpd.audit([post], AS_OF)),
                         {"thin-post"})

    def test_min_words_flag(self):
        post = make_post(word_count=180)
        self.assertEqual(wpd.audit([post], AS_OF, min_words=100),
                         [])

    def test_invalid_word_count_skips_thin_check(self):
        post = make_post(word_count=None, word_count_invalid=True)
        self.assertEqual(wpd.audit([post], AS_OF), [])

    def test_missing_word_count_is_warning(self):
        post = make_post(word_count=None)
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"missing-word-count"})
        self.assertEqual(findings[0].severity, "warning")


class TestAuditMissingFields(unittest.TestCase):
    def test_no_featured_image(self):
        post = make_post(featured_image=False)
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"no-featured-image"})
        self.assertEqual(findings[0].severity, "warning")

    def test_no_excerpt(self):
        post = make_post(excerpt=False)
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"no-excerpt"})

    def test_no_category(self):
        post = make_post(category="")
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"no-category"})

    def test_missing_title(self):
        post = make_post(title="")
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"missing-title"})
        self.assertEqual(findings[0].severity, "error")

    def test_missing_slug(self):
        post = make_post(slug="")
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"missing-slug"})
        self.assertEqual(findings[0].severity, "warning")

    def test_draft_skips_content_checks(self):
        post = make_post(status="draft", featured_image=False,
                         excerpt=False, category="", word_count=50,
                         last_modified_date=datetime(
                             2026, 11, 10, tzinfo=timezone.utc))
        self.assertEqual(wpd.audit([post], AS_OF), [])

    def test_scheduled_skips_content_checks(self):
        post = make_post(status="scheduled", featured_image=False,
                         excerpt=False, category="", word_count=50,
                         published_date=datetime(
                             2026, 12, 1, tzinfo=timezone.utc),
                         last_modified_date=datetime(
                             2026, 11, 17, tzinfo=timezone.utc))
        self.assertEqual(wpd.audit([post], AS_OF), [])

    def test_unknown_status_is_warning_and_not_published(self):
        post = make_post(status="holding", word_count=50,
                         featured_image=False)
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"unknown-status"})

    def test_modified_before_published(self):
        post = make_post(
            published_date=datetime(2026, 11, 1,
                                    tzinfo=timezone.utc),
            last_modified_date=datetime(2026, 10, 15,
                                        tzinfo=timezone.utc))
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings),
                         {"modified-before-published"})

    def test_modified_before_published_ignored_for_scheduled(self):
        post = make_post(
            status="scheduled",
            published_date=datetime(2026, 12, 1,
                                    tzinfo=timezone.utc),
            last_modified_date=datetime(2026, 11, 17,
                                        tzinfo=timezone.utc))
        self.assertEqual(wpd.audit([post], AS_OF), [])


class TestAuditDrafts(unittest.TestCase):
    def test_stale_draft(self):
        post = make_post(
            status="draft",
            last_modified_date=datetime(2025, 8, 1,
                                        tzinfo=timezone.utc))
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"stale-draft"})
        self.assertEqual(findings[0].severity, "warning")
        self.assertIn("474.0 days ago", findings[0].message)

    def test_fresh_draft_passes(self):
        post = make_post(
            status="draft",
            last_modified_date=datetime(2026, 11, 10,
                                        tzinfo=timezone.utc))
        self.assertEqual(wpd.audit([post], AS_OF), [])

    def test_stale_draft_boundary_exactly_365_passes(self):
        post = make_post(
            status="draft",
            last_modified_date=datetime(2025, 11, 18,
                                        tzinfo=timezone.utc))
        self.assertEqual(wpd.audit([post], AS_OF), [])

    def test_stale_draft_uses_published_when_no_modified(self):
        post = make_post(
            status="draft",
            published_date=datetime(2025, 8, 1,
                                    tzinfo=timezone.utc),
            last_modified_date=None)
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(rules(findings), {"stale-draft"})

    def test_stale_draft_flag(self):
        post = make_post(
            status="draft",
            last_modified_date=datetime(2025, 8, 1,
                                        tzinfo=timezone.utc))
        self.assertEqual(wpd.audit([post], AS_OF, stale_days=2000),
                         [])


class TestDuplicates(unittest.TestCase):
    def test_duplicate_title(self):
        first = make_post(id="P-1")
        second = make_post(id="P-2", slug="how-to-speed-up-wordpress-2")
        findings = wpd.audit([first, second], AS_OF)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule, "duplicate-title")
        self.assertEqual(findings[0].post, "P-2")
        self.assertIn("P-1", findings[0].message)

    def test_duplicate_title_case_insensitive(self):
        first = make_post(id="P-1", title="Hello World")
        second = make_post(id="P-2", title="  hello   WORLD ",
                           slug="hello-world-2")
        findings = wpd.audit([first, second], AS_OF)
        self.assertEqual(rules(findings), {"duplicate-title"})

    def test_duplicate_slug(self):
        first = make_post(id="P-1")
        second = make_post(id="P-2", title="Something Else")
        findings = wpd.audit([first, second], AS_OF)
        self.assertEqual(rules(findings), {"duplicate-slug"})
        self.assertEqual(findings[0].post, "P-2")

    def test_duplicate_slug_case_insensitive(self):
        first = make_post(id="P-1")
        second = make_post(id="P-2", title="Something Else",
                           slug="HOW-TO-SPEED-UP-WORDPRESS")
        findings = wpd.audit([first, second], AS_OF)
        self.assertEqual(rules(findings), {"duplicate-slug"})

    def test_different_titles_pass(self):
        first = make_post(id="P-1")
        second = make_post(id="P-2", title="Something Else",
                           slug="something-else")
        self.assertEqual(wpd.audit([first, second], AS_OF), [])

    def test_empty_title_not_a_duplicate(self):
        first = make_post(id="P-1", title="")
        second = make_post(id="P-2", title="", slug="something-else")
        findings = wpd.audit([first, second], AS_OF)
        self.assertEqual(rules(findings), {"missing-title"})

    def test_three_same_titles_flagged_twice(self):
        posts = [make_post(id="P-%d" % number)
                 for number in (1, 2, 3)]
        findings = wpd.audit(posts, AS_OF)
        duplicates = [item for item in findings
                      if item.rule == "duplicate-title"]
        self.assertEqual(len(duplicates), 2)
        self.assertEqual([item.post for item in duplicates],
                         ["P-2", "P-3"])


class TestRefreshPriority(unittest.TestCase):
    def test_ranked_by_age_then_views(self):
        old_busy = make_post(
            id="P-1",
            published_date=datetime(2023, 12, 1,
                                    tzinfo=timezone.utc),
            last_modified_date=datetime(2024, 1, 1,
                                        tzinfo=timezone.utc),
            views=5000)
        old_quiet = make_post(
            id="P-2", title="Old Quiet", slug="old-quiet",
            published_date=datetime(2023, 12, 1,
                                    tzinfo=timezone.utc),
            last_modified_date=datetime(2024, 1, 1,
                                        tzinfo=timezone.utc),
            views=100)
        recent = make_post(
            id="P-3", title="Recent", slug="recent",
            last_modified_date=datetime(2026, 11, 1,
                                        tzinfo=timezone.utc),
            views=99999)
        for post in (old_busy, old_quiet, recent):
            post["word_count"] = 100
        rows = wpd.refresh_priority(
            [recent, old_quiet, old_busy], [], AS_OF)
        self.assertEqual(rows, [])

        findings = wpd.audit([old_busy, old_quiet, recent], AS_OF)
        rows = wpd.refresh_priority(
            [old_busy, old_quiet, recent], findings, AS_OF)
        self.assertEqual([row["post"] for row in rows],
                         ["P-1", "P-2", "P-3"])
        self.assertEqual(rows[0]["findings"], 2)
        self.assertEqual(rows[0]["views"], 5000)

    def test_clean_posts_excluded(self):
        post = make_post()
        rows = wpd.refresh_priority([post], [], AS_OF)
        self.assertEqual(rows, [])

    def test_drafts_excluded(self):
        post = make_post(
            status="draft",
            last_modified_date=datetime(2024, 1, 1,
                                        tzinfo=timezone.utc))
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(wpd.refresh_priority([post], findings,
                                              AS_OF), [])

    def test_unparseable_modified_date_excluded(self):
        post = make_post(last_modified_date=None, word_count=100)
        findings = wpd.audit([post], AS_OF)
        self.assertEqual(wpd.refresh_priority([post], findings,
                                              AS_OF), [])


class TestSummarize(unittest.TestCase):
    def test_sample_counts(self):
        posts, findings = wpd.parse_csv(SAMPLE_PATH, AS_OF)
        findings = findings + wpd.audit(posts, AS_OF)
        summary = wpd.summarize(posts, findings, AS_OF)
        self.assertEqual(summary["posts"], 27)
        self.assertEqual(summary["findings"], 30)
        self.assertEqual(summary["errors"], 20)
        self.assertEqual(summary["warnings"], 10)
        self.assertEqual(summary["published"], 23)
        self.assertEqual(summary["drafts"], 3)
        self.assertEqual(summary["stale_posts"], 5)
        self.assertEqual(summary["thin_posts"], 4)
        self.assertEqual(summary["duplicate_titles"], 4)
        self.assertEqual(summary["duplicate_slugs"], 1)
        self.assertEqual(summary["total_views"], 180600)
        self.assertEqual(summary["total_words"], 20685)
        self.assertEqual(len(summary["refresh_priority"]), 18)
        first = summary["refresh_priority"][0]
        self.assertEqual(first["post"], "P-103")
        self.assertEqual(first["days_since_update"], 1344.0)
        self.assertEqual(first["views"], 22100)
        self.assertEqual(first["findings"], 4)

    def test_clean_counts(self):
        posts, findings = wpd.parse_csv(CLEAN_PATH, AS_OF)
        findings = findings + wpd.audit(posts, AS_OF)
        summary = wpd.summarize(posts, findings, AS_OF)
        self.assertEqual(summary["posts"], 4)
        self.assertEqual(summary["findings"], 0)
        self.assertEqual(summary["total_views"], 4500)
        self.assertEqual(summary["total_words"], 3100)

    def test_warnings_only_counts(self):
        posts, findings = wpd.parse_csv(WARNINGS_PATH, AS_OF)
        findings = findings + wpd.audit(posts, AS_OF)
        summary = wpd.summarize(posts, findings, AS_OF)
        self.assertEqual(summary["posts"], 2)
        self.assertEqual(summary["findings"], 3)
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["warnings"], 3)


class TestRender(unittest.TestCase):
    def test_text_sample_contains_summary(self):
        posts, findings = wpd.parse_csv(SAMPLE_PATH, AS_OF)
        findings = findings + wpd.audit(posts, AS_OF)
        summary = wpd.summarize(posts, findings, AS_OF)
        text = wpd.render_text(posts, findings, summary)
        self.assertIn(
            "Posts: 27, findings: 30, errors: 20, warnings: 10",
            text)
        self.assertIn(
            "Published: 23, drafts: 3, stale posts: 5, "
            "thin posts: 4, duplicate titles: 4, "
            "duplicate slugs: 1", text)
        self.assertIn("Total views: 180,600, total words: 20,685",
                      text)
        self.assertIn(
            "Oldest published post: P-103 (WordPress Security "
            "Checklist), 1344.0 days since update", text)
        self.assertIn("Refresh priority:", text)
        self.assertIn("P-103", text)

    def test_text_clean_says_all_clean(self):
        posts, findings = wpd.parse_csv(CLEAN_PATH, AS_OF)
        findings = findings + wpd.audit(posts, AS_OF)
        summary = wpd.summarize(posts, findings, AS_OF)
        text = wpd.render_text(posts, findings, summary)
        self.assertIn(
            "Oldest published post: C-203 (WordPress Security "
            "Checklist), 8.0 days since update", text)
        self.assertIn("All posts clean.", text)

    def test_oldest_published_post_omitted_without_parseable_date(self):
        posts = [
            make_post(id="P-1", status="published",
                      last_modified_date=None),
            make_post(id="P-2", status="draft",
                      last_modified_date=datetime(2024, 1, 1,
                                                  tzinfo=timezone.utc)),
        ]
        findings = wpd.audit(posts, AS_OF)
        summary = wpd.summarize(posts, findings, AS_OF)
        text = wpd.render_text(posts, findings, summary)
        self.assertNotIn("Oldest published post:", text)

    def test_oldest_published_post_365_days_and_json_unchanged(self):
        posts = [
            make_post(id="C-201", title="Recent Post", views=1200,
                      last_modified_date=datetime(2026, 11, 10,
                                                  tzinfo=timezone.utc)),
            make_post(id="C-203", title="WordPress Security Checklist",
                      views=2500,
                      last_modified_date=datetime(2025, 11, 18,
                                                  tzinfo=timezone.utc)),
        ]
        findings = wpd.audit(posts, AS_OF)
        summary = wpd.summarize(posts, findings, AS_OF)
        text = wpd.render_text(posts, findings, summary)
        self.assertIn(
            "Oldest published post: C-203 (WordPress Security "
            "Checklist), 365.0 days since update", text)
        report = json.loads(wpd.render_json(posts, findings, summary))
        self.assertNotIn("oldest_published", report)

    def test_category_table_sample_rows(self):
        posts, findings = wpd.parse_csv(SAMPLE_PATH, AS_OF)
        findings = findings + wpd.audit(posts, AS_OF)
        summary = wpd.summarize(posts, findings, AS_OF)
        rows = [(row["category"], row["posts"], row["views"],
                 row["stale"], row["thin"], row["findings"])
                for row in summary["category_breakdown"]]
        self.assertEqual(rows, [
            ("Tutorials", 8, 55500, 3, 1, 11),
            ("WooCommerce", 3, 32500, 1, 0, 2),
            ("Security", 2, 29200, 1, 1, 6),
            ("SEO", 3, 21800, 0, 0, 3),
            ("Troubleshooting", 1, 12600, 0, 1, 1),
            ("Development", 1, 11200, 0, 0, 0),
            ("Performance", 1, 6100, 0, 1, 1),
            ("Plugins", 1, 5600, 0, 0, 0),
            ("News", 1, 3200, 0, 0, 1),
            ("(no category)", 1, 2900, 0, 0, 1),
            ("Maintenance", 1, 0, 0, 0, 1)])
        text = wpd.render_text(posts, findings, summary)
        self.assertIn("Categories:", text)
        self.assertIn("Tutorials                 8     55,500"
                      "      3     1       11", text)

    def test_category_table_skips_drafts_and_scheduled(self):
        posts = [
            make_post(id="P-1", category="A", views=10),
            make_post(id="P-2", category="B", status="draft"),
            make_post(id="P-3", category="C", status="scheduled"),
            make_post(id="P-4", category="", views=5),
        ]
        rows = wpd.category_breakdown(posts, [])
        self.assertEqual([row["category"] for row in rows],
                         ["A", "(no category)"])

    def test_category_table_not_in_json(self):
        posts, findings = wpd.parse_csv(SAMPLE_PATH, AS_OF)
        findings = findings + wpd.audit(posts, AS_OF)
        summary = wpd.summarize(posts, findings, AS_OF)
        report = json.loads(wpd.render_json(posts, findings, summary))
        self.assertNotIn("category_breakdown", report)

    def test_json_sample(self):
        posts, findings = wpd.parse_csv(SAMPLE_PATH, AS_OF)
        findings = findings + wpd.audit(posts, AS_OF)
        summary = wpd.summarize(posts, findings, AS_OF)
        report = json.loads(wpd.render_json(posts, findings,
                                            summary))
        self.assertEqual(report["posts"], 27)
        self.assertEqual(report["findings"][0]["rule"],
                         "invalid-date")
        self.assertEqual(len(report["findings"]), 30)
        self.assertEqual(len(report["refresh_priority"]), 18)
        self.assertEqual(report["refresh_priority"][0]["post"],
                         "P-103")
        self.assertEqual(
            report["refresh_priority"][0]["days_since_update"],
            1344.0)

    def test_finding_str(self):
        item = wpd.Finding("P-1", "thin-post", "error", "too thin")
        self.assertEqual(str(item),
                         "ERROR [thin-post] P-1: too thin")


class TestCli(unittest.TestCase):
    def test_sample_exit_zero_without_check(self):
        code, out, _ = run_cli(SAMPLE_PATH, "--as-of", "2026-11-18")
        self.assertEqual(code, 0)
        self.assertIn("Posts: 27, findings: 30", out)

    def test_sample_check_exit_one(self):
        code, _, _ = run_cli(SAMPLE_PATH, "--as-of", "2026-11-18",
                             "--check")
        self.assertEqual(code, 1)

    def test_clean_check_exit_zero(self):
        code, out, _ = run_cli(CLEAN_PATH, "--as-of", "2026-11-18",
                               "--check")
        self.assertEqual(code, 0)
        self.assertIn("findings: 0", out)

    def test_warnings_only_check_passes(self):
        code, _, _ = run_cli(WARNINGS_PATH, "--as-of", "2026-11-18",
                             "--check")
        self.assertEqual(code, 0)

    def test_warnings_only_strict_fails(self):
        code, _, _ = run_cli(WARNINGS_PATH, "--as-of", "2026-11-18",
                             "--check", "--strict")
        self.assertEqual(code, 1)

    def test_stale_days_flag_changes_counts(self):
        code, out, _ = run_cli(SAMPLE_PATH, "--as-of", "2026-11-18",
                               "--stale-days", "2000")
        self.assertEqual(code, 0)
        self.assertIn("findings: 23, errors: 15, warnings: 8", out)
        self.assertIn("stale posts: 0", out)

    def test_min_words_flag_changes_counts(self):
        code, out, _ = run_cli(SAMPLE_PATH, "--as-of", "2026-11-18",
                               "--min-words", "100")
        self.assertEqual(code, 0)
        self.assertIn("findings: 27, errors: 17, warnings: 10", out)
        self.assertIn("thin posts: 1", out)

    def test_json_flag(self):
        code, out, _ = run_cli(SAMPLE_PATH, "--as-of", "2026-11-18",
                               "--json")
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["posts"], 27)
        self.assertEqual(len(report["findings"]), 30)

    def test_out_writes_file(self):
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".txt", delete=False)
        handle.close()
        try:
            code, out, _ = run_cli(SAMPLE_PATH, "--as-of",
                                   "2026-11-18", "--out",
                                   handle.name)
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            with open(handle.name, encoding="utf-8") as saved:
                self.assertIn("Posts: 27, findings: 30",
                              saved.read())
        finally:
            os.unlink(handle.name)

    def test_missing_file_exit_two(self):
        code, _, err = run_cli("/tmp/does-not-exist-wpd.csv")
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_bad_as_of_exit_two(self):
        code, _, err = run_cli(SAMPLE_PATH, "--as-of", "not-a-date")
        self.assertEqual(code, 2)
        self.assertIn("not a readable date", err)

    def test_negative_stale_days_rejected(self):
        code, _, err = run_cli(SAMPLE_PATH, "--stale-days", "-1")
        self.assertEqual(code, 2)

    def test_non_numeric_min_words_rejected(self):
        code, _, err = run_cli(SAMPLE_PATH, "--min-words", "abc")
        self.assertEqual(code, 2)

    def test_version(self):
        self.assertEqual(wpd.__version__, "1.0.0")


if __name__ == "__main__":
    unittest.main()
