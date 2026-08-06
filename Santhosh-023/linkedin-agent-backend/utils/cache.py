import json
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from database import SearchCache

CACHE_HOURS = 24


def get_cached(db: Session, key: str):
    row = db.query(SearchCache).filter(SearchCache.cache_key == key).first()
    if row and row.expires_at > datetime.utcnow():
        return json.loads(row.data)
    return None


def set_cache(db: Session, key: str, data):
    expires = datetime.utcnow() + timedelta(hours=CACHE_HOURS)
    row = db.query(SearchCache).filter(SearchCache.cache_key == key).first()
    if row:
        row.data = json.dumps(data, default=str)
        row.expires_at = expires
    else:
        row = SearchCache(cache_key=key, data=json.dumps(data, default=str), expires_at=expires)
        db.add(row)
    db.commit()


def clear_cache(db: Session, company_name: str):
    prefix = company_name.lower().replace(" ", "_")
    db.query(SearchCache).filter(SearchCache.cache_key.like(f"%{prefix}%")).delete(synchronize_session=False)
    db.commit()
