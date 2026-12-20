from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.matching import cosine,guard
from app.models import Embedding,ImageAsset,ImageMetadata,MatchSuggestion,Post
from app.providers import OllamaProvider

def embed_post(db:Session,post:Post,settings,provider=None):
    provider=provider or OllamaProvider(settings.ollama_base_url,settings.vision_model,settings.embedding_model)
    vector=provider.embed(post.title+"\n"+post.body)
    existing=db.scalar(select(Embedding).where(Embedding.owner_type=="post",Embedding.owner_id==post.id,Embedding.model==settings.embedding_model))
    if existing: existing.vector=vector
    else: db.add(Embedding(owner_type="post",owner_id=post.id,model=settings.embedding_model,vector=vector))
    return vector

def rank_post(db,post,settings,limit=5):
    post_embedding=db.scalar(select(Embedding).where(Embedding.owner_type=="post",Embedding.owner_id==post.id,Embedding.model==settings.embedding_model))
    if not post_embedding: raise ValueError("Post embedding is missing")
    results=[]
    rows=db.execute(select(ImageAsset,ImageMetadata,Embedding).join(ImageMetadata,ImageMetadata.image_id==ImageAsset.id).join(Embedding,(Embedding.owner_type=="image")&(Embedding.owner_id==ImageAsset.id)&(Embedding.model==settings.embedding_model)).where(ImageAsset.status=="tagged",ImageMetadata.needs_review.is_(False))).all()
    for asset,meta,vector in rows:
        score=cosine(post_embedding.vector,vector.vector)
        accepted,reason=guard(post.title+" "+post.body,meta,score,settings.min_confidence,settings.min_similarity)
        results.append((asset,meta,score,accepted,reason))
    results.sort(key=lambda r:r[2],reverse=True)
    response=[]
    for asset,meta,score,accepted,reason in results[:limit]:
        suggestion=MatchSuggestion(id=str(uuid4()),post_id=post.id,image_id=asset.id,similarity=score,accepted=accepted,reason=reason,review_status="pending")
        db.add(suggestion); response.append({"suggestion_id":suggestion.id,"image_id":asset.id,"caption":meta.caption,"score":round(score,4),"decision":"suggested" if accepted else "rejected","reason":reason,"source_url":asset.source_url,"license":asset.license_name})
    if not any(r[3] for r in results): return {"status":"no_confident_match","reasons":[r[4] for r in results[:3]] or ["No processed images are available."],"candidates":response}
    db.flush()
    return {"status":"suggestions_available","suggestions":[x for x in response if x["decision"]=="suggested"],"rejected_candidates":[x for x in response if x["decision"]=="rejected"]}
