import time
import traceback
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

from agents.email_composer import generate_templates, personalize
from services.gmail_sender import send_single
from services.supabase_client import get_supabase

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


# ── Request models ────────────────────────────────────────────
class Settings(BaseModel):
    senderName: Optional[str] = ""
    senderCompany: Optional[str] = ""
    productName: Optional[str] = ""
    productDescription: Optional[str] = ""
    keyBenefits: Optional[str] = ""
    cta: Optional[str] = ""
    rules: Optional[str] = ""


class GenerateRequest(BaseModel):
    company_name: str
    domain: str
    role: str
    people: List[dict]
    settings: Optional[Settings] = None


class CreateCampaignRequest(BaseModel):
    company_name: str
    domain: str
    role: str
    selected_template: dict
    people: List[dict]


# ── Endpoints ─────────────────────────────────────────────────

@router.post("/generate-templates")
def generate_email_templates(req: GenerateRequest):
    """Step 1 — AI generates 5 templates for admin to choose from."""
    settings_dict = req.settings.dict() if req.settings else {}
    templates = generate_templates(
        req.company_name, req.domain, req.role, req.people,
        settings=settings_dict,
    )
    return {"templates": templates}


@router.post("/create")
def create_campaign(req: CreateCampaignRequest):
    """Step 2 — Admin picks 1 template; create campaign + queue email logs."""
    try:
        sb = get_supabase()

        # Save campaign
        camp = sb.table("email_campaigns").insert({
            "company_name":     req.company_name,
            "domain":           req.domain,
            "role":             req.role,
            "status":           "draft",
            "total_recipients": len(req.people),
        }).execute()

        if not camp.data:
            raise ValueError("email_campaigns insert returned no data — check Supabase RLS/table")

        campaign_id = camp.data[0]["id"]

        # Save selected template
        tmpl = sb.table("email_templates").insert({
            "campaign_id": campaign_id,
            "subject":     req.selected_template["subject"],
            "body":        req.selected_template["body"],
            "tone":        req.selected_template.get("tone", ""),
            "selected":    True,
        }).execute()

        if not tmpl.data:
            raise ValueError("email_templates insert returned no data — check Supabase RLS/table")

        template_id = tmpl.data[0]["id"]

        # Link template to campaign
        sb.table("email_campaigns").update(
            {"selected_template_id": template_id}
        ).eq("id", campaign_id).execute()

        # Queue one log row per person
        logs = []
        for person in req.people:
            p = personalize(req.selected_template, person, req.company_name)
            logs.append({
                "campaign_id":  campaign_id,
                "person_name":  person.get("name"),
                "person_email": person.get("email"),
                "linkedin_url": person.get("linkedin_url"),
                "subject":      p["subject"],
                "body":         p["body"],
                "status":       "queued",
            })
        if logs:
            result = sb.table("email_logs").insert(logs).execute()
            if not result.data:
                raise ValueError(f"email_logs insert returned no data — check Supabase RLS/columns. Error: {getattr(result, 'error', 'unknown')}")

        return {
            "campaign_id": campaign_id,
            "template_id": template_id,
            "queued":      len(logs),
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/send/{campaign_id}")
def send_campaign(campaign_id: str):
    """Step 3 — Send all queued emails for this campaign."""
    try:
        sb = get_supabase()

        queued = sb.table("email_logs") \
                   .select("*") \
                   .eq("campaign_id", campaign_id) \
                   .eq("status", "queued") \
                   .execute()

        if not queued.data:
            return {"sent": 0, "failed": 0, "skipped": 0, "message": "No queued emails found"}

        sb.table("email_campaigns").update({"status": "sending"}).eq("id", campaign_id).execute()

        sent = failed = skipped = 0

        for log in queued.data:
            if not log.get("person_email"):
                sb.table("email_logs").update({"status": "skipped"}).eq("id", log["id"]).execute()
                skipped += 1
                continue

            result = send_single(log["person_email"], log["subject"], log["body"])

            update = {"status": result["status"]}
            if result["status"] == "sent":
                update["sent_at"] = datetime.now(timezone.utc).isoformat()
                sent += 1
            else:
                failed += 1

            sb.table("email_logs").update(update).eq("id", log["id"]).execute()
            time.sleep(2)

        sb.table("email_campaigns").update({"status": "sent"}).eq("id", campaign_id).execute()

        return {"sent": sent, "failed": failed, "skipped": skipped, "campaign_id": campaign_id}

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{campaign_id}/logs")
def get_logs(campaign_id: str):
    sb = get_supabase()
    logs = sb.table("email_logs").select("*").eq("campaign_id", campaign_id).execute()
    return {"logs": logs.data}


@router.get("/")
def list_campaigns():
    sb = get_supabase()
    camps = sb.table("email_campaigns").select("*").order("created_at", desc=True).limit(20).execute()
    return {"campaigns": camps.data}
