from dataclasses import dataclass
import os
from pathlib import Path
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///./data/image_matching.db"
    ollama_base_url: str = "http://127.0.0.1:11434"
    vision_model: str = "moondream"
    embedding_model: str = "all-minilm"
    min_confidence: float = 0.70
    min_similarity: float = 0.45
    max_retries: int = 3
    batch_size: int = 5
    cost_budget_usd: float = 0.0
    auto_create_schema: bool = True

    @classmethod
    def from_env(cls):
        d=cls()
        if os.getenv("MODEL_PROVIDER","ollama") != "ollama":
            raise ValueError("This build uses the local Ollama provider")
        return cls(database_url=os.getenv("DATABASE_URL",d.database_url),ollama_base_url=os.getenv("OLLAMA_BASE_URL",d.ollama_base_url).rstrip("/"),vision_model=os.getenv("OLLAMA_VISION_MODEL",d.vision_model),embedding_model=os.getenv("OLLAMA_EMBEDDING_MODEL",d.embedding_model),min_confidence=float(os.getenv("MIN_CONFIDENCE",str(d.min_confidence))),min_similarity=float(os.getenv("MIN_SIMILARITY",str(d.min_similarity))),max_retries=int(os.getenv("MAX_RETRIES",str(d.max_retries))),batch_size=int(os.getenv("BATCH_SIZE",str(d.batch_size))),cost_budget_usd=float(os.getenv("COST_BUDGET_USD",str(d.cost_budget_usd))),auto_create_schema=os.getenv("AUTO_CREATE_SCHEMA","true").lower()=="true")

def ensure_database_parent(url):
    if url.startswith("sqlite:///") and not url.endswith(":memory:"):
        Path(url.removeprefix("sqlite:///" )).parent.mkdir(parents=True,exist_ok=True)
