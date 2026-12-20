import logging,time,os
from datetime import datetime,timezone
from sqlalchemy import select
from app.models import AIUsage,BatchJob,Embedding,ImageAsset,ImageMetadata
from app.providers import OllamaProvider
log=logging.getLogger("image-batch")

def utcnow(): return datetime.now(timezone.utc)

def process_batch(job_id,Sessions,settings,provider=None):
    provider=provider or OllamaProvider(settings.ollama_base_url,settings.vision_model,settings.embedding_model)
    with Sessions() as db:
        job=db.get(BatchJob,job_id)
        if not job or job.status=="complete": return
        assets=list(db.scalars(select(ImageAsset).where(ImageAsset.status.in_(["pending","retry"])).order_by(ImageAsset.id)))
        job.status="running"; job.total=len(assets); job.updated_at=utcnow(); db.commit()
    for asset in assets:
        last_error=None; tags=None
        for attempt in range(1,settings.max_retries+1):
            succeeded=False
            try:
                tags=provider.tag_image(asset.path,asset.category); succeeded=True
            except Exception as exc:
                last_error=f"{type(exc).__name__}: {str(exc)[:250]}"
            with Sessions() as db:
                db.add(AIUsage(job_id=job_id,owner_type="image",owner_id=asset.id,operation="vision",model=settings.vision_model,input_units=os.path.getsize(asset.path) if os.path.exists(asset.path) else 0,cost_usd=0.0,succeeded=succeeded,error=last_error if not succeeded else None))
                job=db.get(BatchJob,job_id); job.retries+=0 if succeeded else 1; job.updated_at=utcnow(); db.commit()
            if succeeded: break
            time.sleep(min(0.05*(2**(attempt-1)),0.4))
        if tags is None:
            with Sessions() as db:
                current=db.get(ImageAsset,asset.id); current.status="needs_review"
                job=db.get(BatchJob,job_id); job.completed+=1; job.last_error=f"{asset.id}: {last_error}"; job.updated_at=utcnow(); db.commit()
            continue
        with Sessions() as db:
            db.merge(ImageMetadata(image_id=asset.id,subject=tags.subject,category=tags.category,attributes=tags.attributes,caption=tags.caption,confidence=tags.confidence,needs_review=tags.confidence<settings.min_confidence,model=settings.vision_model,updated_at=utcnow()))
            row=db.get(ImageAsset,asset.id); row.status="tagged" if tags.confidence>=settings.min_confidence else "needs_review"; db.commit()
        # Low-confidence tags remain visible for review and are not embedded as trusted matches.
        if tags.confidence>=settings.min_confidence:
            error=None
            for attempt in range(1,settings.max_retries+1):
                success=False
                try: vector=provider.embed(tags.caption); success=True
                except Exception as exc: error=f"{type(exc).__name__}: {str(exc)[:250]}"
                with Sessions() as db:
                    db.add(AIUsage(job_id=job_id,owner_type="image",owner_id=asset.id,operation="embedding",model=settings.embedding_model,input_units=len(tags.caption),cost_usd=0.0,succeeded=success,error=error if not success else None)); db.commit()
                if success:
                    with Sessions() as db:
                        old=db.scalar(select(Embedding).where(Embedding.owner_type=="image",Embedding.owner_id==asset.id,Embedding.model==settings.embedding_model))
                        if old: old.vector=vector
                        else: db.add(Embedding(owner_type="image",owner_id=asset.id,model=settings.embedding_model,vector=vector))
                        db.commit()
                    error=None; break
                time.sleep(min(0.05*(2**(attempt-1)),0.4))
            if error:
                with Sessions() as db:
                    row=db.get(ImageAsset,asset.id); row.status="needs_review"; job=db.get(BatchJob,job_id); job.last_error=f"{asset.id} embedding: {error}"; db.commit()
        with Sessions() as db:
            job=db.get(BatchJob,job_id); job.completed+=1; job.updated_at=utcnow(); db.commit()
    with Sessions() as db:
        job=db.get(BatchJob,job_id)
        failures=db.scalar(select(ImageAsset.id).join(AIUsage,AIUsage.owner_id==ImageAsset.id).where(AIUsage.job_id==job_id,ImageAsset.status=="needs_review").limit(1))
        job.status="complete" if not failures else "complete_with_flags"; job.updated_at=utcnow(); db.commit()
        if failures: log.error("ALERT: batch %s finished with images flagged for review",job_id)
