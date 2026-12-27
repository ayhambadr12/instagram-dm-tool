"""
routes/webhook.py — Instagram Webhook endpoints.

GET  /webhook/instagram  → Facebook hub verification challenge
POST /webhook/instagram  → Incoming comment event handler

Security:
  - GET  verifies hub.verify_token against WEBHOOK_VERIFY_TOKEN env var
  - POST validates X-Hub-Signature-256 HMAC using FACEBOOK_APP_SECRET
"""
import hashlib
import hmac
import logging
import os

from fastapi import APIRouter, Request, Response, HTTPException, Depends
from sqlalchemy.orm import Session

from database import get_db
from models import Campaign, ProcessedComment, Config
import instagram as ig

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _verify_signature(body: bytes, signature_header: str | None) -> bool:
    """
    Validate the X-Hub-Signature-256 header sent by Facebook on every POST.
    Returns True if the signature matches, False otherwise.
    """
    app_secret = os.getenv("FACEBOOK_APP_SECRET", "")
    if not app_secret:
        logger.warning("FACEBOOK_APP_SECRET not set — skipping signature validation.")
        return True  # Allow in dev; enforce in production

    if not signature_header or not signature_header.startswith("sha256="):
        logger.error("Missing or malformed X-Hub-Signature-256 header.")
        return False

    expected_sig = signature_header[len("sha256="):]
    computed = hmac.new(
        app_secret.encode("utf-8"), msg=body, digestmod=hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(computed, expected_sig)


def _get_access_token(db: Session) -> str:
    """Retrieve access token: env var takes priority, then DB."""
    env_token = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")
    if env_token:
        return env_token
    config = db.query(Config).filter(Config.id == 1).first()
    return config.access_token if config and config.access_token else ""


# ---------------------------------------------------------------------------
# GET /webhook/instagram — Hub challenge verification
# ---------------------------------------------------------------------------

@router.get("/webhook/instagram")
async def verify_webhook(request: Request):
    """
    Facebook sends a GET request with hub.mode, hub.verify_token, and hub.challenge
    when a webhook is first configured. We must echo back hub.challenge if the
    verify token matches our secret.
    """
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    expected_token = os.getenv("WEBHOOK_VERIFY_TOKEN", "")

    if mode == "subscribe" and token == expected_token:
        logger.info("Webhook verified successfully.")
        return Response(content=challenge, media_type="text/plain")

    logger.warning("Webhook verification failed. token=%s", token)
    raise HTTPException(status_code=403, detail="Verification failed")


# ---------------------------------------------------------------------------
# POST /webhook/instagram — Incoming comment events
# ---------------------------------------------------------------------------

@router.post("/webhook/instagram")
async def receive_webhook(request: Request, db: Session = Depends(get_db)):
    """
    Processes incoming Instagram webhook events.

    Flow:
      1. Validate HMAC signature
      2. Parse comment entries from payload
      3. For each comment: check if it's on a tracked post with a matching keyword
      4. Skip if already processed (deduplication)
      5. Reply to comment + send DM
      6. Mark comment as processed
    """
    body = await request.body()
    sig_header = request.headers.get("X-Hub-Signature-256")

    if not _verify_signature(body, sig_header):
        raise HTTPException(status_code=401, detail="Invalid signature")

    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    logger.debug("Webhook payload: %s", payload)

    # Facebook sends a list of "entry" objects
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") != "comments":
                continue

            value = change.get("value", {})
            comment_id = value.get("id")
            comment_text = value.get("text", "")
            media_id = value.get("media", {}).get("id")
            commenter_id = value.get("from", {}).get("id")

            if not comment_id or not media_id:
                continue

            logger.info(
                "Comment event: id=%s media=%s text=%r commenter=%s",
                comment_id, media_id, comment_text, commenter_id,
            )

            # --- Deduplication check ---
            already_processed = (
                db.query(ProcessedComment)
                .filter(ProcessedComment.comment_id == comment_id)
                .first()
            )
            if already_processed:
                logger.info("Comment %s already processed — skipping.", comment_id)
                continue

            # --- Find matching active campaigns ---
            campaigns = (
                db.query(Campaign)
                .filter(Campaign.post_id == media_id, Campaign.is_active == True)
                .all()
            )

            for campaign in campaigns:
                comment_lower = comment_text.lower()
                matched = any(kw in comment_lower for kw in campaign.keyword_list())

                if not matched:
                    continue

                logger.info(
                    "Keyword match! campaign=%d comment=%s", campaign.id, comment_id
                )

                access_token = _get_access_token(db)

                # 1. Reply to the comment (public)
                try:
                    reply_result = ig.reply_to_comment(
                        comment_id, campaign.comment_reply, access_token=access_token
                    )
                    logger.info("Reply result: %s", reply_result)
                except Exception as exc:
                    logger.error("Failed to reply to comment %s: %s", comment_id, exc)

                # 2. Send a DM (private)
                # Resolve commenter ID from payload or fall back to Graph API call
                user_id = commenter_id or ig.get_comment_user_id(
                    comment_id, access_token=access_token
                )
                if user_id:
                    try:
                        dm_result = ig.send_dm(
                            user_id, campaign.dm_message, access_token=access_token
                        )
                        logger.info("DM result: %s", dm_result)
                    except Exception as exc:
                        logger.error("Failed to send DM to %s: %s", user_id, exc)
                else:
                    logger.warning("Could not resolve user ID for comment %s", comment_id)

                # 3. Mark as processed (only once, for the first matching campaign)
                processed = ProcessedComment(
                    comment_id=comment_id, campaign_id=campaign.id
                )
                db.add(processed)
                db.commit()
                break  # Only process against the first matching campaign per comment

    return {"status": "ok"}
