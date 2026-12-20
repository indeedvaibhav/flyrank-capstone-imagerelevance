from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .settings import ensure_database_parent

class Base(DeclarativeBase): pass

def make_engine(url):
    ensure_database_parent(url)
    return create_engine(url,connect_args={"check_same_thread":False} if url.startswith("sqlite:") else {},pool_pre_ping=True)

def make_session_factory(engine):
    return sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
