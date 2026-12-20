import json
from pathlib import Path
from .database import Base,make_engine,make_session_factory
from .dataset import ingest_manifest
from .models import Post
from .settings import Settings
ROOT=Path(__file__).resolve().parents[1]
def seed():
    cfg=Settings.from_env(); engine=make_engine(cfg.database_url); Base.metadata.create_all(engine); Sessions=make_session_factory(engine)
    with Sessions() as db:
        result=ingest_manifest(db,ROOT/"dataset"/"manifest.json")
        for case in json.loads((ROOT/"dataset"/"eval.json").read_text(encoding="utf-8")):
            if not db.get(Post,case["id"]): db.add(Post(id=case["id"],title=case["title"],body=case["body"]))
        db.commit()
    print(f"Seeded manifest: {result['manifest_images']} images ({result['inserted']} new); 10 labeled eval posts ready.")
if __name__=="__main__": seed()
