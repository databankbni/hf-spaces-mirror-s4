import re
import traceback
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from database import get_db, Company, Person, SearchHistory
from agents import search_agent, scraper_agent
from agents.aggregator import merge_people
from agents.email_agent import find_and_verify_email
from utils.cache import get_cached, set_cache

router = APIRouter(prefix="/search", tags=["search"])


class CompanyRequest(BaseModel):
    company_name: str


class PeopleRequest(BaseModel):
    company_name: str
    role: str
    limit: int = 20


@router.post("/company")
def search_company(req: CompanyRequest, db: Session = Depends(get_db)):
    company_name = req.company_name.strip()
    if not company_name:
        raise HTTPException(status_code=400, detail="company_name required")

    cache_key = f"company_{_slug(company_name)}"
    cached = get_cached(db, cache_key)
    if cached:
        return {**cached, "cached": True}

    try:
        result = search_agent.search_company(company_name)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

    # Persist to DB
    try:
        db_company = db.query(Company).filter(
            Company.name.ilike(f"%{company_name}%")
        ).first()
        if not db_company:
            db_company = Company(
                name=result.get("company_name", company_name),
                linkedin_url=result.get("linkedin_url"),
                website=result.get("website"),
                description=result.get("description"),
            )
            db.add(db_company)
            db.commit()
    except Exception:
        traceback.print_exc()

    payload = {
        "company_name": result.get("company_name", company_name),
        "linkedin_url": result.get("linkedin_url"),
        "website": result.get("website"),
        "industry": result.get("industry"),
        "description": result.get("description"),
        "cached": False,
    }
    set_cache(db, cache_key, payload)
    return payload


@router.post("/people")
def search_people(req: PeopleRequest, db: Session = Depends(get_db)):
    company_name = req.company_name.strip()
    role         = req.role.strip()
    if not company_name or not role:
        raise HTTPException(status_code=400, detail="company_name and role required")

    cache_key = f"people_{_slug(company_name)}_{_slug(role)}"
    cached = get_cached(db, cache_key)
    if cached:
        return {**cached, "cached": True}

    try:
        db_company = db.query(Company).filter(
            Company.name.ilike(f"%{company_name}%")
        ).first()
        domain = db_company.website if db_company else None

        ddg_people = search_agent.search_people(company_name, role)
        print(f"[search] DDG found {len(ddg_people)} people")

        website_people = []
        if domain:
            try:
                role_keywords = role.split() + [role]
                website_people = scraper_agent.scrape_company_website(domain, role_keywords)
                print(f"[search] Website found {len(website_people)} people")
            except Exception:
                traceback.print_exc()

        people = merge_people(ddg_people, website_people, domain)
        people = people[:req.limit]

        # Find + verify email for each person
        for person in people:
            if not person.get("email") and person.get("name") and domain:
                try:
                    email_result = find_and_verify_email(
                        person["name"], company_name, domain
                    )
                    if email_result.get("email"):
                        person["email"]          = email_result["email"]
                        person["email_source"]   = email_result["source"]
                        person["email_status"]   = email_result["status"]
                        person["email_confidence"] = email_result["confidence"]
                except Exception:
                    traceback.print_exc()

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"People search failed: {str(e)}")

    # Persist
    try:
        if db_company:
            for p in people:
                if p.get("linkedin_url"):
                    exists = db.query(Person).filter(
                        Person.linkedin_url == p["linkedin_url"]
                    ).first()
                    if not exists:
                        db.add(Person(
                            company_id=db_company.id,
                            name=p.get("name", ""),
                            title=p.get("title", ""),
                            linkedin_url=p.get("linkedin_url"),
                            email=p.get("email"),
                            email_source=p.get("email_source"),
                            phone=p.get("phone"),
                            snippet=p.get("snippet"),
                            source=p.get("source"),
                        ))
            db.commit()
        db.add(SearchHistory(
            company_name=company_name,
            role_searched=role,
            results_count=len(people),
        ))
        db.commit()
    except Exception:
        traceback.print_exc()

    payload = {
        "company_name": company_name,
        "role": role,
        "total_found": len(people),
        "people": people,
        "cached": False,
    }
    set_cache(db, cache_key, payload)
    return payload


@router.post("/full")
def search_full(req: PeopleRequest, db: Session = Depends(get_db)):
    company_result = search_company(CompanyRequest(company_name=req.company_name), db)
    people_result  = search_people(req, db)
    return {**company_result, **people_result}


class VerifyEmailRequest(BaseModel):
    name: str
    company_name: str
    domain: str


@router.post("/verify-email")
def verify_email_endpoint(req: VerifyEmailRequest):
    """Re-verify a single person's email on demand."""
    from agents.email_agent import find_and_verify_email
    result = find_and_verify_email(req.name, req.company_name, req.domain)
    return result


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "_", text.lower())
