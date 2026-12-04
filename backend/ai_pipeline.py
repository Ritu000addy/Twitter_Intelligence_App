import hashlib
import time

import json

import logging
import re

from datetime import datetime, timedelta

from backend.database import get_posts, get_cached_analysis, save_ai_setting, get_ai_setting
from backend.intelligence.claim_extractor import analyze_post
from backend.intelligence.claim_grouping import group_claims


logger = logging.getLogger(__name__)

AI_PAUSED_UNTIL = None

def process_pending_posts(batch_size=10, delay_seconds=5):

    global AI_PAUSED_UNTIL

    saved_pause = get_ai_setting("gemini_paused_until")

    if saved_pause:
        try:
            AI_PAUSED_UNTIL = datetime.fromisoformat(saved_pause)
        except ValueError:
            AI_PAUSED_UNTIL = None
            save_ai_setting("gemini_paused_until", "")

    if AI_PAUSED_UNTIL and datetime.now() < AI_PAUSED_UNTIL:
        return {
            "status": "QUOTA_PAUSED",
            "retry_at": AI_PAUSED_UNTIL.isoformat(),
            "analyzed": 0,
            "failed": 0
        }

    if AI_PAUSED_UNTIL:
        AI_PAUSED_UNTIL = None
        save_ai_setting("gemini_paused_until", "")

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

        else:
            try:
                cached_result = json.loads(cached)
                if not isinstance(cached_result, dict) or not all(
                    field in cached_result
                    for field in ["detected_topic", "entities"]
                ):
                    posts_to_analyze.append(post)
            except (json.JSONDecodeError, TypeError):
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
            error_text = str(e)

            if "429" in error_text or "RESOURCE_EXHAUSTED" in error_text:
                match = re.search(r"retryDelay['\"]?\s*:\s*['\"]?(\d+)s", error_text)

                retry_seconds = (
                    int(match.group(1)) if match else 3600
                )

                AI_PAUSED_UNTIL = (
                    datetime.now() + timedelta(seconds=retry_seconds)
                )

                save_ai_setting(
                    "gemini_paused_until",
                    AI_PAUSED_UNTIL.isoformat()
                )

                logger.warning(
                    "Gemini quota exhausted. AI paused until %s",
                    AI_PAUSED_UNTIL
                )

                failed_count += 1
                break

            if "503" in error_text or "UNAVAILABLE" in error_text:
                AI_PAUSED_UNTIL = (
                    datetime.now() + timedelta(minutes=5)
                )

                save_ai_setting(
                    "gemini_paused_until",
                    AI_PAUSED_UNTIL.isoformat()
                )

                logger.warning(
                    "Gemini service unavailable. AI paused until %s",
                    AI_PAUSED_UNTIL
                )

                failed_count += 1
                break

            failed_count += 1
            logger.exception(
                "Analysis failed for %s",
                post["post_id"]
            )

    if analyzed_count > 0:
        try:
            group_claims()
        except Exception:
            logger.exception("Claim grouping failed")

    return {
        "status": (
            "QUOTA_PAUSED" if AI_PAUSED_UNTIL else "COMPLETED"
        ),
        "analyzed": analyzed_count,
        "failed": failed_count,
        "retry_at": (
            AI_PAUSED_UNTIL.isoformat()
            if AI_PAUSED_UNTIL else None
        )
    }