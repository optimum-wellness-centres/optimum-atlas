"""Publish the 3 new blog posts (magnesium comparison, NPN/regulatory
explainer, probiotics buying guide). Dry-run by default -- prints each
post's title/summary/body preview; --commit actually creates the articles.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from catalog_admin.local_settings import shopify_id

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient

BLOG_ID = shopify_id("Blog", "blog_posts_blog_01")
AUTHOR = "Optimum Mind & Movement Collective"

POSTS = [
    {
        "title": "Magnesium Glycinate vs. Citrate vs. L-Threonate vs. Malate: Which One Should You Actually Take?",
        "handle": "magnesium-glycinate-vs-citrate-vs-l-threonate-vs-malate",
        "summary": "Magnesium isn't one supplement -- it's several, and picking the wrong form for your goal is the most common reason people say it \"didn't work.\" Here's what the research actually shows about each form.",
        "file": "blog_post_1_magnesium.html",
        "tags": ["Nutrition", "Sleep", "Comparison"],
    },
    {
        "title": "Buying Supplements from a Canadian Retailer vs. Amazon/US Sites: What NPN Verification Actually Means",
        "handle": "canadian-vs-us-supplements-npn-verification-explained",
        "summary": "Canadian supplements need a licence before they can legally be sold. US supplements don't need premarket approval at all. Here's exactly what that difference means for what you're buying.",
        "file": "blog_post_2_npn.html",
        "tags": ["Regulatory", "Buying Guide"],
    },
    {
        "title": "How to Choose a Probiotic: Strains, CFUs, and What's Actually Backed by Evidence",
        "handle": "how-to-choose-a-probiotic-strains-cfus-evidence",
        "summary": "Gut health affects a lot more than digestion -- but most probiotic labels don't give you the information you'd need to tell a well-studied product from a guess. Here's what actually matters.",
        "file": "blog_post_3_probiotics.html",
        "tags": ["Nutrition", "Gut Health", "Buying Guide"],
    },
]

ARTICLE_CREATE_MUTATION = """
mutation CreateArticle($article: ArticleCreateInput!) {
  articleCreate(article: $article) {
    article { id title handle }
    userErrors { field message }
  }
}
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true", help="Actually create the articles. Default is dry-run.")
    args = parser.parse_args()

    print(f"{len(POSTS)} post(s) to publish to blog {BLOG_ID}:\n")
    payloads = []
    for post in POSTS:
        body = (Path(__file__).parent / "output" / post["file"]).read_text(encoding="utf-8")
        payload = {
            "blogId": BLOG_ID,
            "title": post["title"],
            "handle": post["handle"],
            "body": body,
            "summary": post["summary"],
            "isPublished": True,
            "tags": post["tags"],
            "author": {"name": AUTHOR},
        }
        payloads.append(payload)
        word_count = len(body.split())
        print(f"=== {post['title']} ===")
        print(f"  handle: /{post['handle']}")
        print(f"  summary: {post['summary']}")
        print(f"  body: ~{word_count} words, {body.count('<a ')} links")
        print()

    if not args.commit:
        print("Dry run complete. Re-run with --commit to publish.")
        return

    config = load_config()
    client = ShopifyClient(config, TokenManager(config))
    for post, payload in zip(POSTS, payloads):
        result = client.execute(ARTICLE_CREATE_MUTATION, {"article": payload})
        errors = result["articleCreate"]["userErrors"]
        if errors:
            print(f"  FAILED: {post['title']} -> {errors}")
            continue
        article = result["articleCreate"]["article"]
        print(f"  published: {article['title']} -> {article['id']} (/blogs/blog-posts/{article['handle']})")
    client.close()


if __name__ == "__main__":
    main()
