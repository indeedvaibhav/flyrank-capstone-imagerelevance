from pathlib import Path
from uuid import uuid4
import json,logging
from fastapi import BackgroundTasks,Depends,FastAPI,Header,HTTPException,Query
from sqlalchemy import func,select
from sqlalchemy.orm import Session
import httpx
from .database import Base,make_engine,make_session_factory
from .dataset import ingest_manifest
from .models import AIUsage,BatchJob,Embedding,ImageAsset,ImageMetadata,MatchSuggestion,Post,Review
from .providers import OllamaProvider
from .schemas import PostCreate,ReviewCreate
from .services.batch import process_batch
from .services.matching import embed_post,rank_post
from .settings import Settings
log=logging.getLogger("image-matching")
ROOT=Path(__file__).resolve().parents[1]

def create_app(settings=None,provider=None):
    cfg=settings or Settings.from_env(); engine=make_engine(cfg.database_url)
    if cfg.auto_create_schema: Base.metadata.create_all(engine)
    Sessions=make_session_factory(engine); app=FastAPI(title="AI Image Relevance & Auto-Tagging",version="0.1.0")
    app.state.engine=engine; app.state.sessions=Sessions; app.state.settings=cfg
    provider=provider or OllamaProvider(cfg.ollama_base_url,cfg.vision_model,cfg.embedding_model)
    def get_db():
        with Sessions() as db: yield db
    def log_embedding_call(db,owner_id,text,vector=None,error=None):
        db.add(AIUsage(owner_type="post",owner_id=owner_id,operation="embedding",model=cfg.embedding_model,input_units=len(text),cost_usd=0.0,succeeded=vector is not None,error=error)); db.commit()

    @app.get("/health")
    def health():
        try:
            with httpx.Client(timeout=2) as client: r=client.get(f"{cfg.ollama_base_url}/api/tags"); r.raise_for_status(); installed=[x["name"] for x in r.json().get("models",[])]
            return {"status":"ok","provider":"ollama","connected":True,"vision_model_available":any(x.startswith(cfg.vision_model) for x in installed),"embedding_model_available":any(x.startswith(cfg.embedding_model) for x in installed)}
        except Exception as exc: return {"status":"degraded","provider":"ollama","connected":False,"reason":type(exc).__name__}

    @app.post("/admin/ingest")
    def ingest(db:Session=Depends(get_db)):
        try: return ingest_manifest(db,ROOT/"dataset"/"manifest.json")
        except FileNotFoundError: raise HTTPException(409,"Corpus not downloaded yet; run python scripts/fetch_corpus.py")
        except (ValueError,json.JSONDecodeError) as exc: raise HTTPException(422,str(exc))

    def do_batch(job_id): process_batch(job_id,Sessions,cfg,provider)
    @app.post("/admin/jobs/images",status_code=202)
    def start_batch(background:BackgroundTasks,db:Session=Depends(get_db)):
        active=db.scalar(select(BatchJob).where(BatchJob.status.in_(["queued","running"])))
        if active: return {"job_id":active.id,"status":active.status,"reused":True}
        count=db.scalar(select(func.count()).select_from(ImageAsset).where(ImageAsset.status.in_(["pending","retry"]))) or 0
        if count==0: raise HTTPException(409,"No pending images. Run /admin/ingest and fetch the licensed corpus first.")
        job=BatchJob(id=str(uuid4()),status="queued",total=count,completed=0,retries=0); db.add(job); db.commit()
        background.add_task(do_batch,job.id)
        return {"job_id":job.id,"status":"queued","images":count}

    @app.get("/admin/jobs/{job_id}")
    def job_status(job_id:str,db:Session=Depends(get_db)):
        job=db.get(BatchJob,job_id)
        if not job: raise HTTPException(404,"Job not found")
        usage=db.scalar(select(func.count()).select_from(AIUsage).where(AIUsage.job_id==job_id)) or 0
        return {"id":job.id,"status":job.status,"completed":job.completed,"total":job.total,"retries":job.retries,"usage_calls":usage,"cost_usd":0.0,"last_error":job.last_error}

    @app.get("/admin/images")
    def list_images(category:str|None=None,db:Session=Depends(get_db)):
        q=select(ImageAsset,ImageMetadata).outerjoin(ImageMetadata,ImageMetadata.image_id==ImageAsset.id)
        if category: q=q.where(ImageAsset.category==category)
        rows=db.execute(q.order_by(ImageAsset.id)).all()
        return [{"id":a.id,"category":a.category,"status":a.status,"source_url":a.source_url,"license":a.license_name,"attribution":a.attribution,"tags":({"subject":m.subject,"confidence":m.confidence,"caption":m.caption,"needs_review":m.needs_review} if m else None)} for a,m in rows]

    @app.post("/posts",status_code=201)
    def create_post(payload:PostCreate,db:Session=Depends(get_db)):
        post=Post(id=payload.id or str(uuid4()),title=payload.title,body=payload.body)
        if db.get(Post,post.id): raise HTTPException(409,"Post id already exists")
        db.add(post); db.flush(); text=post.title+"\n"+post.body
        try:
            vector=embed_post(db,post,cfg,provider); log_embedding_call(db,post.id,text,vector=vector)
        except Exception as exc:
            db.rollback()
            failed_post=Post(id=post.id,title=payload.title,body=payload.body); db.add(failed_post); db.flush()
            log_embedding_call(db,failed_post.id,text,error=f"{type(exc).__name__}: {str(exc)[:250]}")
            raise HTTPException(503,f"Embedding provider unavailable: {type(exc).__name__}")
        return {"id":post.id,"title":post.title,"embedding_model":cfg.embedding_model}

    def post_images(post_id,limit,db):
        post=db.get(Post,post_id)
        if not post: raise HTTPException(404,"Post not found")
        try: return rank_post(db,post,cfg,limit)
        except ValueError as exc: raise HTTPException(409,str(exc))

    @app.get("/posts/{post_id}/images")
    def get_matches(post_id:str,limit:int=Query(default=5,ge=1,le=20),db:Session=Depends(get_db)):
        result=post_images(post_id,limit,db); db.commit(); return result

    @app.post("/admin/match-check")
    def match_check(post_text:str,image_id:str,db:Session=Depends(get_db)):
        image=db.get(ImageAsset,image_id); meta=db.get(ImageMetadata,image_id)
        if not image or not meta: raise HTTPException(404,"Image or validated metadata not found")
        from .matching import expected_subject,subject_compatible
        expected=expected_subject(post_text)
        if expected and not subject_compatible(expected,meta.subject): return {"decision":"rejected","reason":f"Subject mismatch: article expects {expected}; image is tagged {meta.subject}.","expected_subject":expected,"image_subject":meta.subject}
        return {"decision":"guard_check_required","reason":"Use /posts/{id}/images to evaluate similarity and confidence thresholds.","expected_subject":expected,"image_subject":meta.subject}

    @app.post("/posts/{post_id}/images/{image_id}/review")
    def review(post_id:str,image_id:str,payload:ReviewCreate,idem: str|None=Header(default=None,alias="Idempotency-Key"),db:Session=Depends(get_db)):
        if not idem or len(idem)>100: raise HTTPException(400,"Idempotency-Key header required")
        suggestion=db.scalar(select(MatchSuggestion).where(MatchSuggestion.post_id==post_id,MatchSuggestion.image_id==image_id).order_by(MatchSuggestion.created_at.desc()))
        if not suggestion: raise HTTPException(404,"Suggestion not found")
        old=db.scalar(select(Review).where(Review.suggestion_id==suggestion.id,Review.idempotency_key==idem))
        if old: return {"review_id":old.id,"decision":old.decision,"duplicate":True}
        row=Review(suggestion_id=suggestion.id,idempotency_key=idem,decision=payload.decision,note=payload.note)
        suggestion.review_status=payload.decision; db.add(row); db.commit()
        return {"review_id":row.id,"decision":row.decision,"duplicate":False}

    @app.get("/admin/usage")
    def usage(db:Session=Depends(get_db)):
        rows=db.execute(select(AIUsage.operation,AIUsage.model,func.count(AIUsage.id),func.sum(AIUsage.input_units),func.sum(AIUsage.cost_usd)).group_by(AIUsage.operation,AIUsage.model)).all()
        return {"provider":"ollama","budget_usd":cfg.cost_budget_usd,"estimated_cost_usd":sum(float(x[4] or 0) for x in rows),"calls":[{"operation":a,"model":b,"count":c,"input_units":d or 0,"cost_usd":e or 0.0} for a,b,c,d,e in rows]}

    @app.get("/admin/evaluation")
    def evaluation(db:Session=Depends(get_db)):
        path=ROOT/"dataset"/"eval.json"
        if not path.exists(): raise HTTPException(409,"Evaluation file is missing")
        cases=json.loads(path.read_text(encoding="utf-8")); hits=0; results=[]
        for case in cases:
            post=db.get(Post,case["id"])
            if not post:
                post=Post(id=case["id"],title=case["title"],body=case["body"]); db.add(post); db.flush(); text=post.title+"\n"+post.body
                try: vector=embed_post(db,post,cfg,provider); log_embedding_call(db,post.id,text,vector=vector)
                except Exception as exc: db.rollback(); raise HTTPException(503,f"Embedding provider unavailable: {type(exc).__name__}")
            output=post_images(post.id,5,db); top=(output.get("suggestions") or output.get("candidates") or [])
            first=top[0]["image_id"] if top and output["status"]=="suggestions_available" else None; hit=first==case["correct_image_id"]
            hits+=int(hit); results.append({"post_id":post.id,"expected":case["correct_image_id"],"top1":first,"correct":hit,"status":output["status"]})
        db.commit(); return {"cases":len(cases),"top1_precision":round(hits/len(cases),4),"correct":hits,"results":results}

    return app

app=create_app()
