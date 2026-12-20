from pathlib import Path
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select,func
from app.database import Base,make_engine,make_session_factory
from app.main import create_app
from app.models import AIUsage,BatchJob,Embedding,ImageAsset,ImageMetadata,MatchSuggestion
from app.schemas import ImageTags
from app.settings import Settings
from app.matching import cosine,guard

@pytest.fixture
def tmp_path():
    path=Path.cwd()/".test-data"/uuid4().hex; path.mkdir(parents=True,exist_ok=True); return path

class FakeProvider:
    def __init__(self): self.fail_once=True
    def tag_image(self,path,category):
        if self.fail_once: self.fail_once=False; raise RuntimeError("transient test failure")
        return ImageTags(subject="red fox" if category=="fox" else category,category=category,attributes=["wild","fur"],caption=f"A {category} outdoors",confidence=0.92)
    def embed(self,text): return [1.0,0.0] if "fox" in text.lower() else [0.0,1.0]

def setup(tmp_path,provider=None):
    cfg=Settings(database_url=f"sqlite:///{(tmp_path/'test.db').as_posix()}",min_confidence=.7,min_similarity=.2,max_retries=2)
    api=create_app(cfg,provider=provider or FakeProvider()); Base.metadata.create_all(api.state.engine)
    return TestClient(api),api.state.sessions

def test_schema_cosine_and_fox_wolf_guard():
    with pytest.raises(Exception): ImageTags.model_validate({"subject":"fox","category":"animal","attributes":[],"caption":"short","confidence":3})
    assert cosine([1,0],[1,0])==1
    assert guard("red fox article",ImageTags(subject="wolf",category="wolf",attributes=["wild"],caption="A gray wolf in a forest",confidence=.99),.99,.7,.4)[0] is False

def test_batch_retries_validates_and_tracks_every_local_call(tmp_path):
    fake=FakeProvider(); c,S=setup(tmp_path,fake)
    with S() as db:
        db.add(ImageAsset(id="fox-01",path="unused.jpg",source_url="https://commons.wikimedia.org/wiki/File:Fox.jpg",license_name="CC BY 4.0",attribution="author",category="fox",status="pending")); db.commit()
    started=c.post("/admin/jobs/images"); assert started.status_code==202
    job=c.get(f"/admin/jobs/{started.json()['job_id']}").json()
    assert job["status"]=="complete" and job["retries"]==1 and job["usage_calls"]==3
    with S() as db:
        meta=db.get(ImageMetadata,"fox-01"); assert meta and meta.category=="fox" and meta.confidence==.92
        assert db.scalar(select(func.count()).select_from(AIUsage))==3

def test_post_rank_reject_wolf_and_idempotent_review(tmp_path):
    c,S=setup(tmp_path,FakeProvider())
    with S() as db:
        for iid,subj,cat,vec in [("fox-01","red fox","fox",[1.,0.]),("wolf-01","gray wolf","wolf",[1.,0.])]:
            db.add(ImageAsset(id=iid,path=f"{iid}.jpg",source_url="https://commons.wikimedia.org/wiki/File:x.jpg",license_name="CC0",attribution="author",category=cat,status="tagged"))
            db.add(ImageMetadata(image_id=iid,subject=subj,category=cat,attributes=["wild"],caption=f"A {subj}",confidence=.95,needs_review=False,model="fake"))
            db.add(Embedding(owner_type="image",owner_id=iid,model="all-minilm",vector=vec))
        db.commit()
    p=c.post("/posts",json={"id":"fox-post","title":"Red fox behavior","body":"Learn about red fox behavior in the wild."})
    assert p.status_code==201
    result=c.get("/posts/fox-post/images").json()
    assert result["status"]=="suggestions_available"
    assert result["suggestions"][0]["image_id"]=="fox-01"
    rejected=result["rejected_candidates"][0]
    assert rejected["image_id"]=="wolf-01" and "Subject mismatch" in rejected["reason"]
    headers={"Idempotency-Key":"review-1"}
    one=c.post("/posts/fox-post/images/fox-01/review",headers=headers,json={"decision":"approve","note":"correct subject"})
    two=c.post("/posts/fox-post/images/fox-01/review",headers=headers,json={"decision":"approve","note":"correct subject"})
    assert one.status_code==200 and two.json()["duplicate"] is True

def test_review_requires_idempotency_and_unknown_posts_clean_404(tmp_path):
    c,_=setup(tmp_path)
    assert c.get("/posts/missing/images").status_code==404
    assert c.post("/posts/x/images/y/review",json={"decision":"approve"}).status_code==400
