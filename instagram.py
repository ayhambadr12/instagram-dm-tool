"""
instagram.py — Official Instagram Graph API client.

All methods use only the official Meta Graph API endpoints.
No third-party automation libraries (Selenium, instagrapi, etc.) are used.

Key methods:
  - reply_to_comment(comment_id, message)  → posts a public reply
  - send_dm(instagram_user_id, message)    → sends a private DM
  - get_post_details(post_id)              → fetches thumbnail + caption
"""
import os
import time
import logging
import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

GRAPH_API_BASE = "https://graph.facebook.com/v19.0"

# Retry settings for rate-limit handling
MAX_RETRIES = 3
BACKOFF_BASE = 2  # seconds — doubles on each retry


def _get_token() -> str:
    """Retrieve the access token from environment or DB (env takes priority)."""
    token = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")
    return token


def _request_with_retry(
    method: str,
    url: str,
    *,
    params: dict | None = None,
    json: dict | None = None,
    access_token: str | None = None,
) -> dict:
    """
    Makes an HTTP request to the Graph API with exponential-backoff retry
    on rate-limit errors (HTTP 429 or error code 4/17/32/613).
    """
    token = access_token or _get_token()
    if params is None:
        params = {}
    params["access_token"] = token

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with httpx.Client(timeout=30) as client:
                if method.upper() == "GET":
                    response = client.get(url, params=params)
                else:
                    response = client.post(url, params=params, json=json or {})

            data = response.json()
            logger.debug("Graph API %s %s → %s", method, url, data)

            # Detect rate-limit errors
            error = data.get("error", {})
            error_code = error.get("code", 0)
            if response.status_code == 429 or error_code in (4, 17, 32, 613):
                wait = BACKOFF_BASE ** attempt
                logger.warning(
                    "Rate limit hit (code=%s). Retrying in %ss (attempt %d/%d).",
                    error_code, wait, attempt, MAX_RETRIES,
                )
                time.sleep(wait)
                continue

            if not response.is_success or "error" in data:
                logger.error("Graph API error: %s", data)

            return data

        except httpx.RequestError as exc:
            logger.error("HTTP request failed (attempt %d): %s", attempt, exc)
            if attempt < MAX_RETRIES:
                time.sleep(BACKOFF_BASE ** attempt)
            else:
                raise

    return {"error": {"message": "Max retries exceeded"}}


# ---------------------------------------------------------------------------
# Public API methods
# ---------------------------------------------------------------------------

def reply_to_comment(comment_id: str, message: str, access_token: str | None = None) -> dict:
    """
    Post a public reply to an Instagram comment.

    Endpoint: POST /{comment-id}/replies
    Docs: https://developers.facebook.com/docs/instagram-api/reference/ig-comment/replies
    """
    url = f"{GRAPH_API_BASE}/{comment_id}/replies"
    payload = {"message": message}
    result = _request_with_retry("POST", url, json=payload, access_token=access_token)
    logger.info("reply_to_comment(%s) → %s", comment_id, result)
    return result


def send_dm(instagram_user_id: str, message: str, access_token: str | None = None) -> dict:
    """
    Send a private DM to an Instagram user via the Messaging API.

    ⚠️  LIMITATION: The recipient must have previously sent a message to the
    business account, OR the business must have the `instagram_manage_messages`
    permission with an approved use case from Meta.
    See README for details on how to apply for this permission.

    Endpoint: POST /{ig-account-id}/messages
    Docs: https://developers.facebook.com/docs/messenger-platform/instagram/features/send-message
    """
    ig_account_id = os.getenv("INSTAGRAM_BUSINESS_ACCOUNT_ID", "")
    url = f"{GRAPH_API_BASE}/{ig_account_id}/messages"
    payload = {
        "recipient": {"id": instagram_user_id},
        "message": {"text": message},
    }
    result = _request_with_retry("POST", url, json=payload, access_token=access_token)
    logger.info("send_dm(user=%s) → %s", instagram_user_id, result)
    return result


def get_post_details(post_id: str, access_token: str | None = None) -> dict:
    """
    Fetch caption, media type, and thumbnail URL for an Instagram post.

    Returns a dict with keys: id, caption, media_type, thumbnail_url, permalink
    """
    url = f"{GRAPH_API_BASE}/{post_id}"
    params = {
        "fields": "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp",
    }
    data = _request_with_retry("GET", url, params=params, access_token=access_token)

    if "error" in data:
        logger.error("get_post_details(%s) error: %s", post_id, data["error"])
        return {}

    # For video posts, thumbnail_url holds the preview image; for images, use media_url
    thumbnail = data.get("thumbnail_url") or data.get("media_url", "")

    return {
        "id": data.get("id", post_id),
        "caption": data.get("caption", ""),
        "media_type": data.get("media_type", ""),
        "thumbnail_url": thumbnail,
        "permalink": data.get("permalink", ""),
        "timestamp": data.get("timestamp", ""),
    }


def get_comment_user_id(comment_id: str, access_token: str | None = None) -> str | None:
    """
    Fetch the Instagram User ID of the person who left a comment.
    Used to target DMs.
    """
    url = f"{GRAPH_API_BASE}/{comment_id}"
    params = {"fields": "from,username"}
    data = _request_with_retry("GET", url, params=params, access_token=access_token)
    from_info = data.get("from", {})
    user_id = from_info.get("id")
    logger.info("get_comment_user_id(%s) → %s", comment_id, user_id)
    return user_id
