"""Adjust blog post dates while retaining posts that meet the minimum gap.

Preview by default. Use --commit to write the new publishedAt values.
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from catalog_admin.local_settings import shopify_id

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient

random.seed(42)

POSTS = [
    (shopify_id("Article", "blog_dates_article_01"), "Buying Supplements: Canadian vs US (NPN)", "2026-08-24T16:04:57Z"),
    (shopify_id("Article", "blog_dates_article_02"), "How to Choose a Probiotic", "2026-08-24T16:04:57Z"),
    (shopify_id("Article", "blog_dates_article_03"), "Magnesium Glycinate vs. Citrate vs. L-Threonate vs. Malate", "2026-08-24T16:04:56Z"),
    (shopify_id("Article", "blog_dates_article_04"), "The Mechanics of Posture", "2026-08-04T16:04:28Z"),
    (shopify_id("Article", "blog_dates_article_05"), "The Science of Recovery", "2026-07-13T13:23:46Z"),
    (shopify_id("Article", "blog_dates_article_06"), "The Cellular Guard", "2026-06-24T18:21:45Z"),
    (shopify_id("Article", "blog_dates_article_07"), "The Focus Pivot", "2026-06-15T00:04:16Z"),
    (shopify_id("Article", "blog_dates_article_08"), "From Burnout to Brilliance", "2026-05-13T02:37:23Z"),
    (shopify_id("Article", "blog_dates_article_09"), "Stay in the Game", "2026-05-04T15:10:41Z"),
    (shopify_id("Article", "blog_dates_article_10"), "The Skin Engine", "2026-04-23T02:42:19Z"),
    (shopify_id("Article", "blog_dates_article_11"), "Injury Recovery Rehabilitation Products", "2026-02-02T16:02:47Z"),
    (shopify_id("Article", "blog_dates_article_12"), "The 2026 Sleep Frontier", "2026-01-12T19:08:02Z"),
    (shopify_id("Article", "blog_dates_article_13"), "Women's Health & Wellness During Pregnancy", "2025-11-25T04:25:51Z"),
    (shopify_id("Article", "blog_dates_article_14"), "Coping & Changing My Stress Response", "2025-02-19T21:32:27Z"),
    (shopify_id("Article", "blog_dates_article_15"), "Four Ways to Avoid Health-Related Winter Woes", "2025-02-18T21:53:00Z"),
    (shopify_id("Article", "blog_dates_article_16"), "Minimizing The Stress Response: Awareness", "2025-02-17T22:01:00Z"),
]

MIN_ACCEPTABLE_GAP = timedelta(days=12)
TODAY = datetime(2026, 8, 24, 16, 0, 0, tzinfo=timezone.utc)


def jitter_gap() -> timedelta:
    return timedelta(days=random.randint(12, 17))


def build_plan() -> list[tuple[str, str, datetime, datetime, str]]:
    plan = []
    prev_date = TODAY
    for i, (aid, title, orig) in enumerate(POSTS[:3]):
        new_date = TODAY if i == 0 else prev_date - jitter_gap()
        plan.append((aid, title, orig, new_date, "NEW"))
        prev_date = new_date

    for aid, title, orig_str in POSTS[3:]:
        orig = datetime.fromisoformat(orig_str.replace("Z", "+00:00"))
        if prev_date - orig >= MIN_ACCEPTABLE_GAP:
            new_date, tag = orig, "keep"
        else:
            new_date, tag = prev_date - jitter_gap(), "CHANGE"
        plan.append((aid, title, orig, new_date, tag))
        prev_date = new_date
    return plan


ARTICLE_UPDATE_MUTATION = """
mutation UpdateArticleDate($id: ID!, $article: ArticleUpdateInput!) {
  articleUpdate(id: $id, article: $article) {
    article { id publishedAt }
    userErrors { field message }
  }
}
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true", help="Actually write the new dates. Default is dry-run.")
    args = parser.parse_args()

    plan = build_plan()
    to_change = [p for p in plan if p[4] != "keep"]
    print(f"{len(to_change)} of {len(plan)} post(s) need a date change:\n")
    for aid, title, orig, new, tag in plan:
        orig_d = orig.date() if hasattr(orig, "date") else orig
        print(f"  [{tag:6}] {title[:55]:55} {orig_d} -> {new.date()}")

    if not args.commit:
        print("\nDry run complete. Re-run with --commit to apply.")
        return

    config = load_config()
    client = ShopifyClient(config, TokenManager(config))
    for aid, title, orig, new, tag in to_change:
        result = client.execute(
            ARTICLE_UPDATE_MUTATION,
            {"id": aid, "article": {"publishDate": new.isoformat()}},
        )
        errors = result["articleUpdate"]["userErrors"]
        if errors:
            print(f"  FAILED: {title} -> {errors}")
            continue
        print(f"  updated: {title} -> {result['articleUpdate']['article']['publishedAt']}")
    client.close()


if __name__ == "__main__":
    main()
