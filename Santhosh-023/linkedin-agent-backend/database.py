from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.pool import NullPool
from datetime import datetime

DATABASE_URL = "sqlite:///./linkedin_agent.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=NullPool,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Company(Base):
    __tablename__ = "companies"
    id             = Column(Integer, primary_key=True, index=True)
    name           = Column(String, nullable=False, index=True)
    linkedin_url   = Column(String)
    website        = Column(String)
    industry       = Column(String)
    description    = Column(Text)
    employee_count = Column(String)
    headquarters   = Column(String)
    founded_year   = Column(String)
    created_at     = Column(DateTime, default=datetime.utcnow)
    updated_at     = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    people         = relationship("Person", back_populates="company")


class Person(Base):
    __tablename__ = "people"
    id             = Column(Integer, primary_key=True, index=True)
    company_id     = Column(Integer, ForeignKey("companies.id"))
    name           = Column(String, nullable=False)
    title          = Column(String)
    linkedin_url   = Column(String, unique=True)
    email          = Column(String)
    email_verified = Column(Boolean, default=False)
    email_source   = Column(String)   # 'guessed' | 'scraped' | 'directory'
    phone          = Column(String)
    location       = Column(String)
    snippet        = Column(Text)
    source         = Column(String)   # 'duckduckgo' | 'website' | 'directory'
    created_at     = Column(DateTime, default=datetime.utcnow)
    company        = relationship("Company", back_populates="people")


class SearchCache(Base):
    __tablename__ = "search_cache"
    id         = Column(Integer, primary_key=True, index=True)
    cache_key  = Column(String, unique=True, nullable=False, index=True)
    data       = Column(Text, nullable=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class SearchHistory(Base):
    __tablename__ = "search_history"
    id            = Column(Integer, primary_key=True, index=True)
    company_name  = Column(String)
    role_searched = Column(String)
    results_count = Column(Integer)
    searched_at   = Column(DateTime, default=datetime.utcnow)


class Export(Base):
    __tablename__ = "exports"
    id          = Column(Integer, primary_key=True, index=True)
    filename    = Column(String)
    company     = Column(String)
    role        = Column(String)
    row_count   = Column(Integer)
    exported_at = Column(DateTime, default=datetime.utcnow)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    Base.metadata.create_all(bind=engine)
