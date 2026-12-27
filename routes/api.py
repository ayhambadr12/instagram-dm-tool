"""
routes/api.py — REST API for campaigns and config management.

All endpoints return JSON and are consumed by the vanilla JS frontend.

Endpoints:
  GET    /api/config                       → load saved credentials
  POST   /api/config                       → save credentials
  GET    /api/campaigns                    → list all campaigns
  POST   /api/campaigns                    → create a campaign
  GET    /api/campaigns/{id}               → get single campaign
  PUT    /api/campaigns/{id}               → update campaign
  DELETE /api/campaigns/{id}               → delete campaign
  PATCH  /api/campaigns/{id}/toggle        → flip active/inactive
  GET    /api/campaigns/{id}/post-preview  → fetch IG post thumbnail + caption
"""
import logging
import os
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db
from models import Campaign, Config, ProcessedComment
import instagram as ig

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class ConfigIn(BaseModel):
    access_token: str
    page_id: str
    instagram_account_id: str


class CampaignIn(BaseModel):
    name: str
    post_id: str
    keywords: str
    comment_reply: str
    dm_message: str
    is_active: bool = True


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    post_id: Optional[str] = None
    keywords: Optional[str] = None
    comment_reply: Optional[str] = None
    dm_message: Optional[str] = None
    is_active: Optional[bool] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_access_token(db: Session) -> str:
    env_token = os.getenv("INSTAGRAM_ACCESS_TOKEN", "")
    if env_token:
        return env_token
    config = db.query(Config).filter(Config.id == 1).first()
    return config.access_token if config and config.access_token else ""


def _campaign_to_dict(c: Campaign) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "post_id": c.post_id,
        "post_caption": c.post_caption,
        "post_thumbnail_url": c.post_thumbnail_url,
        "keywords": c.keywords,
        "comment_reply": c.comment_reply,
        "dm_message": c.dm_message,
        "is_active": c.is_active,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
        "processed_count": len(c.processed_comments),
    }


# ---------------------------------------------------------------------------
# Config endpoints
# ---------------------------------------------------------------------------

@router.get("/config")
def get_config(db: Session = Depends(get_db)):
    config = db.query(Config).filter(Config.id == 1).first()
    if not config:
        return {"access_token": "", "page_id": "", "instagram_account_id": ""}
    return {
        "access_token": config.access_token or "",
        "page_id": config.page_id or "",
        "instagram_account_id": config.instagram_account_id or "",
    }


@router.post("/config")
def save_config(data: ConfigIn, db: Session = Depends(get_db)):
    config = db.query(Config).filter(Config.id == 1).first()
    if not config:
        config = Config(id=1)
        db.add(config)

    config.access_token = data.access_token
    config.page_id = data.page_id
    config.instagram_account_id = data.instagram_account_id
    config.updated_at = datetime.utcnow()
    db.commit()
    return {"status": "saved"}


# ---------------------------------------------------------------------------
# Campaign endpoints
# ---------------------------------------------------------------------------

@router.get("/campaigns")
def list_campaigns(db: Session = Depends(get_db)):
    campaigns = db.query(Campaign).order_by(Campaign.created_at.desc()).all()
    return [_campaign_to_dict(c) for c in campaigns]


@router.post("/campaigns", status_code=201)
def create_campaign(data: CampaignIn, db: Session = Depends(get_db)):
    # Try to auto-fetch post details
    access_token = _get_access_token(db)
    post_details = {}
    if access_token and data.post_id:
        try:
            post_details = ig.get_post_details(data.post_id, access_token=access_token)
        except Exception as exc:
            logger.warning("Could not fetch post details: %s", exc)

    campaign = Campaign(
        name=data.name,
        post_id=data.post_id,
        keywords=data.keywords,
        comment_reply=data.comment_reply,
        dm_message=data.dm_message,
        is_active=data.is_active,
        post_caption=post_details.get("caption", ""),
        post_thumbnail_url=post_details.get("thumbnail_url", ""),
    )
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return _campaign_to_dict(campaign)


@router.get("/campaigns/{campaign_id}")
def get_campaign(campaign_id: int, db: Session = Depends(get_db)):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return _campaign_to_dict(campaign)


@router.put("/campaigns/{campaign_id}")
def update_campaign(campaign_id: int, data: CampaignUpdate, db: Session = Depends(get_db)):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    update_data = data.model_dump(exclude_unset=True)

    # If post_id changed, refresh post details
    if "post_id" in update_data and update_data["post_id"] != campaign.post_id:
        access_token = _get_access_token(db)
        if access_token:
            try:
                post_details = ig.get_post_details(
                    update_data["post_id"], access_token=access_token
                )
                update_data["post_caption"] = post_details.get("caption", "")
                update_data["post_thumbnail_url"] = post_details.get("thumbnail_url", "")
            except Exception as exc:
                logger.warning("Could not refresh post details: %s", exc)

    for field, value in update_data.items():
        setattr(campaign, field, value)

    campaign.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(campaign)
    return _campaign_to_dict(campaign)


@router.delete("/campaigns/{campaign_id}")
def delete_campaign(campaign_id: int, db: Session = Depends(get_db)):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    db.delete(campaign)
    db.commit()
    return {"status": "deleted"}


@router.patch("/campaigns/{campaign_id}/toggle")
def toggle_campaign(campaign_id: int, db: Session = Depends(get_db)):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    campaign.is_active = not campaign.is_active
    campaign.updated_at = datetime.utcnow()
    db.commit()
    return {"id": campaign.id, "is_active": campaign.is_active}


@router.get("/campaigns/{campaign_id}/post-preview")
def get_post_preview(campaign_id: int, db: Session = Depends(get_db)):
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    access_token = _get_access_token(db)
    if not access_token:
        raise HTTPException(status_code=400, detail="No access token configured")

    details = ig.get_post_details(campaign.post_id, access_token=access_token)
    if not details:
        raise HTTPException(status_code=400, detail="Could not fetch post from Instagram API")

    # Cache the updated info
    campaign.post_caption = details.get("caption", "")
    campaign.post_thumbnail_url = details.get("thumbnail_url", "")
    campaign.updated_at = datetime.utcnow()
    db.commit()

    return details


@router.get("/post-preview")
def preview_post_by_id(post_id: str, db: Session = Depends(get_db)):
    """Fetch post preview by post_id directly (used in the Add Campaign form)."""
    access_token = _get_access_token(db)
    if not access_token:
        raise HTTPException(status_code=400, detail="No access token configured. Please save your settings first.")

    details = ig.get_post_details(post_id, access_token=access_token)
    if not details:
        raise HTTPException(status_code=400, detail="Could not fetch post. Check your Post ID and access token.")

    return details


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    """Summary stats for the dashboard header."""
    total_campaigns = db.query(Campaign).count()
    active_campaigns = db.query(Campaign).filter(Campaign.is_active == True).count()
    total_processed = db.query(ProcessedComment).count()
    return {
        "total_campaigns": total_campaigns,
        "active_campaigns": active_campaigns,
        "total_processed": total_processed,
    }
