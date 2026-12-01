import hashlib
import time

from backend.database import get_posts, get_cached_analysis
from backend.intelligence.claim_extractor import analyze_post
from backend.intelligence.claim_grouping import group_claims


def process_pending_posts(batch_size=10, delay_seconds=5):

    posts = get_posts()
    posts_to_analyze = []

    for post in posts:
        text_hash = hashlib.sha256(
            post["text"].encode("utf-8")
        ).hexdigest()

        cached = get_cached_analysis(
            post["post_id"],
            text_hash
        )

        if not cached:
            posts_to_analyze.append(post)

    posts_to_analyze = posts_to_analyze[:batch_size]

    if not posts_to_analyze:
        return {
            "status": "NO_PENDING_POSTS",
            "analyzed": 0,
            "failed": 0
        }

    analyzed_count = 0
    failed_count = 0

    for index, post in enumerate(posts_to_analyze):

        if index > 0:
            time.sleep(delay_seconds)

        try:
            result = analyze_post(
                post["text"],
                post["topic"],
                post_id=post["post_id"]
            )

            if "error" not in result:
                analyzed_count += 1
            else:
                failed_count += 1

        except Exception as e:
            failed_count += 1
            print(
                f"Analysis failed for {post['post_id']}: {e}"
            )

    if analyzed_count > 0:
        try:
            group_claims()
        except Exception as e:
            print(f"Claim grouping failed: {e}")

    return {
        "status": "COMPLETED",
        "analyzed": analyzed_count,
        "failed": failed_count
    }