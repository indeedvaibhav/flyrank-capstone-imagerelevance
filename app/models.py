from datetime import datetime,timezone
from sqlalchemy import Boolean,DateTime,Float,ForeignKey,Index,Integer,JSON,String,Text,UniqueConstraint
from sqlalchemy.orm import Mapped,mapped_column
from .database import Base
def now(): return datetime.now(timezone.utc)

class ImageAsset(Base):
    __tablename__="image_assets"
    id:Mapped[str]=mapped_column(String(100),primary_key=True)
    path:Mapped[str]=mapped_column(String(500),unique=True)
    source_url:Mapped[str]=mapped_column(String(2000))
    license_name:Mapped[str]=mapped_column(String(100))
    attribution:Mapped[str]=mapped_column(String(300))
    category:Mapped[str]=mapped_column(String(40),index=True)
    status:Mapped[str]=mapped_column(String(30),default="pending",index=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class ImageMetadata(Base):
    __tablename__="image_metadata"
    image_id:Mapped[str]=mapped_column(ForeignKey("image_assets.id",ondelete="CASCADE"),primary_key=True)
    subject:Mapped[str]=mapped_column(String(100))
    category:Mapped[str]=mapped_column(String(40),index=True)
    attributes:Mapped[list[str]]=mapped_column(JSON)
    caption:Mapped[str]=mapped_column(Text)
    confidence:Mapped[float]=mapped_column(Float)
    needs_review:Mapped[bool]=mapped_column(Boolean,default=False,index=True)
    model:Mapped[str]=mapped_column(String(100))
    updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class Embedding(Base):
    __tablename__="embeddings"
    __table_args__=(UniqueConstraint("owner_type","owner_id","model",name="uq_embedding_owner_model"),)
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    owner_type:Mapped[str]=mapped_column(String(20),index=True)
    owner_id:Mapped[str]=mapped_column(String(100),index=True)
    model:Mapped[str]=mapped_column(String(100))
    vector:Mapped[list[float]]=mapped_column(JSON)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class Post(Base):
    __tablename__="posts"
    id:Mapped[str]=mapped_column(String(100),primary_key=True)
    title:Mapped[str]=mapped_column(String(200))
    body:Mapped[str]=mapped_column(Text)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class MatchSuggestion(Base):
    __tablename__="match_suggestions"
    __table_args__=(Index("ix_suggestion_post_score","post_id","similarity"),)
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    post_id:Mapped[str]=mapped_column(ForeignKey("posts.id",ondelete="CASCADE"),index=True)
    image_id:Mapped[str]=mapped_column(ForeignKey("image_assets.id",ondelete="CASCADE"),index=True)
    similarity:Mapped[float]=mapped_column(Float)
    accepted:Mapped[bool]=mapped_column(Boolean,index=True)
    reason:Mapped[str]=mapped_column(String(500))
    review_status:Mapped[str]=mapped_column(String(20),default="pending")
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class Review(Base):
    __tablename__="reviews"
    __table_args__=(UniqueConstraint("suggestion_id","idempotency_key",name="uq_review_idempotency"),)
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    suggestion_id:Mapped[str]=mapped_column(ForeignKey("match_suggestions.id",ondelete="CASCADE"),index=True)
    idempotency_key:Mapped[str]=mapped_column(String(100))
    decision:Mapped[str]=mapped_column(String(10))
    note:Mapped[str]=mapped_column(String(500),default="")
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class BatchJob(Base):
    __tablename__="batch_jobs"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    status:Mapped[str]=mapped_column(String(20),default="queued",index=True)
    total:Mapped[int]=mapped_column(Integer,default=0)
    completed:Mapped[int]=mapped_column(Integer,default=0)
    retries:Mapped[int]=mapped_column(Integer,default=0)
    last_error:Mapped[str|None]=mapped_column(String(500),nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class AIUsage(Base):
    __tablename__="ai_usage"
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    job_id:Mapped[str|None]=mapped_column(String(36),index=True,nullable=True)
    owner_type:Mapped[str]=mapped_column(String(20),index=True)
    owner_id:Mapped[str]=mapped_column(String(100),index=True)
    operation:Mapped[str]=mapped_column(String(30))
    model:Mapped[str]=mapped_column(String(100))
    input_units:Mapped[int]=mapped_column(Integer,default=0)
    cost_usd:Mapped[float]=mapped_column(Float,default=0.0)
    succeeded:Mapped[bool]=mapped_column(Boolean,default=False)
    error:Mapped[str|None]=mapped_column(String(300),nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
