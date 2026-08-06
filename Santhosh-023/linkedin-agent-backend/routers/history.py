from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from database import get_db, SearchHistory, SearchCache
import re

router = APIRouter(prefix="/history", tags=["history"])


@router.get("/")
def get_history(limit: int = Query(20), db: Session = Depends(get_db)):
    rows = db.query(SearchHistory).order_by(SearchHistory.searched_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "company_name": r.company_name,
            "role_searched": r.role_searched,
            "results_count": r.results_count,
            "searched_at": str(r.searched_at),
        }
        for r in rows
    ]


@router.delete("/cache/{company_name}")
def clear_company_cache(company_name: str, db: Session = Depends(get_db)):
    slug = re.sub(r"[^a-z0-9]", "_", company_name.lower())
    deleted = db.query(SearchCache).filter(SearchCache.cache_key.like(f"%{slug}%")).delete(synchronize_session=False)
    db.commit()
    return {"deleted_entries": deleted}


@router.get("/stats")
def get_stats(db: Session = Depends(get_db)):
    from database import Company, Person, Export
    return {
        "total_companies": db.query(Company).count(),
        "total_people": db.query(Person).count(),
        "total_searches": db.query(SearchHistory).count(),
        "total_exports": db.query(Export).count(),
    }
