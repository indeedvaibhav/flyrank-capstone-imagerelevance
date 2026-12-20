import json
from pathlib import Path
from pydantic import BaseModel,ConfigDict,Field,HttpUrl
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import ImageAsset

class CorpusItem(BaseModel):
    model_config=ConfigDict(extra="forbid")
    id:str=Field(pattern=r"^[a-z]+-[0-9]{2}$")
    path:str
    source_url:HttpUrl
    license:str
    attribution:str=Field(min_length=1,max_length=300)
    category:str=Field(pattern=r"^(fox|wolf|dog|bear|deer)$")

def load_manifest(path:Path):
    data=json.loads(path.read_text(encoding="utf-8"))
    if len(data)<40: raise ValueError("Corpus manifest must contain at least 40 images")
    items=[CorpusItem.model_validate(x) for x in data]
    for item in items:
        image=(path.parent/item.path).resolve()
        if path.parent.resolve() not in image.parents or not image.is_file(): raise ValueError(f"Missing or unsafe image path: {item.path}")
    return items

def ingest_manifest(db:Session,path:Path):
    items=load_manifest(path); count=0
    for item in items:
        old=db.get(ImageAsset,item.id)
        if old: continue
        db.add(ImageAsset(id=item.id,path=str((path.parent/item.path).resolve()),source_url=str(item.source_url),license_name=item.license,attribution=item.attribution,category=item.category,status="pending")); count+=1
    db.commit(); return {"manifest_images":len(items),"inserted":count,"unchanged":len(items)-count}
