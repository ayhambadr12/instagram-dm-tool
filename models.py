"""
models.py — SQLAlchemy ORM models.

Tables:
  - Config           : Instagram/Facebook credentials (single row)
  - Campaign         : One automation rule per Instagram post
  - ProcessedComment : Deduplication log — tracks comment IDs already handled
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from database import Base


class Config(Base):
    """
    Stores the user's Instagram API credentials.
    Only one row is expected (id=1), updated in-place via the Settings page.
    """
    __tablename__ = "config"

    id = Column(Integer, primary_key=True, index=True, default=1)
    access_token = Column(Text, nullable=True)        # Long-lived User Access Token
    page_id = Column(String(64), nullable=True)       # Facebook Page ID
    instagram_account_id = Column(String(64), nullable=True)  # IG Business Account ID
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Campaign(Base):
    """
    One automation campaign = one Instagram post + trigger keywords + reply/DM templates.
    """
    __tablename__ = "campaigns"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, default="")          # Human-readable label
    post_id = Column(String(64), nullable=False)                    # Instagram Media ID
    post_caption = Column(Text, nullable=True)                      # Cached caption
    post_thumbnail_url = Column(Text, nullable=True)                # Cached thumbnail
    keywords = Column(Text, nullable=False)                         # Comma-separated trigger words
    comment_reply = Column(Text, nullable=False)                    # Public reply text
    dm_message = Column(Text, nullable=False)                       # Private DM text
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    processed_comments = relationship(
        "ProcessedComment", back_populates="campaign", cascade="all, delete-orphan"
    )

    def keyword_list(self) -> list[str]:
        """Return keywords as a cleaned list of lowercase strings."""
        return [k.strip().lower() for k in self.keywords.split(",") if k.strip()]


class ProcessedComment(Base):
    """
    Tracks comment IDs that have already been processed to prevent duplicate replies/DMs.
    """
    __tablename__ = "processed_comments"

    id = Column(Integer, primary_key=True, index=True)
    comment_id = Column(String(64), nullable=False, unique=True, index=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id"), nullable=False)
    processed_at = Column(DateTime, default=datetime.utcnow)

    campaign = relationship("Campaign", back_populates="processed_comments")
