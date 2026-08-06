"""
POST /generate — PDF Generation Endpoint
=========================================
Accepts a task_id, spawns a background task to:
  1. Update backend status → processing
  2. Fetch task detail (parts / recipients) from backend
  3. For each part, fetch rendering data and generate PDF
  4. Compress PDFs
  5. Store generated PDFs on the backend task (status → generated)
  6. Notify the bot with the task id (bot fetches the PDFs itself)

On generation failure the task is returned to ``pending`` with
``retry_count`` incremented (handled by the backend) and processing
simply moves on to the next task.
"""

import asyncio
import base64
import logging
import time

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import JSONResponse

from config import MAX_CONCURRENT_JOBS, PDF_GENERATION_TIMEOUT
from models.schemas import GenerateRequest

logger = logging.getLogger("pdf_service.routes.generate")

router = APIRouter()

# ── Concurrency limiter ────────────────────────────────────────────────
_semaphore = asyncio.Semaphore(MAX_CONCURRENT_JOBS)
_active_jobs: int = 0


# ── POST /generate ─────────────────────────────────────────────────────
@router.post("/generate", status_code=202)
async def start_generation(
    req: GenerateRequest,
    background_tasks: BackgroundTasks,
):
    """
    Accept a PDF generation task and process it in the background.

    Returns 202 Accepted immediately.  The bot is notified via webhook
    callback when generation completes.
    """
    global _active_jobs

    task_id = req.task_id.strip()
    if not task_id or not task_id.startswith("PDF_"):
        raise HTTPException(status_code=400, detail="Invalid task_id format (expected PDF_XXXXXXXX)")

    if _active_jobs >= MAX_CONCURRENT_JOBS:
        raise HTTPException(
            status_code=503,
            detail=f"Service at capacity ({_active_jobs}/{MAX_CONCURRENT_JOBS} active jobs)",
        )

    logger.info("Received generation request for task %s", task_id)
    background_tasks.add_task(_process_task, task_id)

    return JSONResponse(
        status_code=202,
        content={"status": "accepted", "task_id": task_id},
    )


# ── Background processing ─────────────────────────────────────────────
async def _process_task(task_id: str) -> None:
    """
    Core background worker for PDF generation.

    Flow:
      1. status → processing
      2. Fetch task detail (parts list)
      3. For each part: fetch data → generate PDF → compress
      4. Store results on the backend (status → generated)
      5. Notify the bot with the task id only

    On any failure the task is returned to ``pending`` (backend increments
    ``retry_count``) and processing simply moves on to the next task —
    the same task is never retried in this cycle.
    """
    global _active_jobs
    _active_jobs += 1
    start = time.time()

    async def _mark_retry(error_message: str) -> None:
        """Return the task to pending so a later cycle can retry it."""
        logger.error("Task %s failed (%s) — resetting to pending", task_id, error_message)
        try:
            await update_task_status(task_id, "pending", error_message)
        except Exception:
            logger.exception("Failed to reset task %s to pending", task_id)

    try:
        # ── 1. Mark as processing ──────────────────────────────────────
        from utils.backend import update_task_status, fetch_task_detail, fetch_task_data
        from utils.cache import refresh_if_expired
        from utils.callback import send_callback

        await update_task_status(task_id, "processing")

        # Refresh logo/watermark cache if expired
        await refresh_if_expired()

        # ── 2. Fetch task detail ───────────────────────────────────────
        detail = await fetch_task_detail(task_id)
        if detail is None:
            logger.error("Could not fetch task detail for %s", task_id)
            await _mark_retry("Could not fetch task detail")
            return

        task_type = detail.task_type
        parts = detail.parts

        if not parts:
            logger.warning("Task %s has no parts — nothing to generate", task_id)
            await _mark_retry("No parts found")
            return

        logger.info(
            "Processing task %s: type=%s, parts=%d",
            task_id, task_type, len(parts),
        )

        # ── 3. Fetch rendering data ONCE per task ─────────────────────
        # The room is the same for every part, so we fetch the data a single
        # time and reuse it for all parts. Agreement PDFs are identical for
        # both recipients: one PDF is generated and copied to every part.
        # Transcripts reuse the same fetched data (transcript_json); each
        # part still renders its own PDF with its own viewer_role so the
        # self/other bubble layout is correct.
        data = await fetch_task_data(task_id)
        if data is None:
            logger.error("No data for task %s", task_id)
            await _mark_retry("No task data could be fetched")
            return

        # ── 4. Generate PDFs for each part ────────────────────────────
        results = []

        # Agreements: generate a single PDF once, reuse it for all parts.
        if task_type in ("agreement", "signed_agreement"):
            try:
                pdf_bytes = await _generate_pdf(task_type, data)
                if pdf_bytes is None:
                    logger.error("PDF generation returned None for task %s", task_id)
                    await _mark_retry("PDF generation failed")
                    return

                from utils.compressor import compress_pdf
                compressed = await asyncio.get_event_loop().run_in_executor(
                    None, compress_pdf, pdf_bytes
                )
                pdf_b64 = base64.b64encode(compressed).decode("ascii")

                for part in parts:
                    results.append({
                        "part_id": part.part_id,
                        "pdf_bytes": pdf_b64,
                    })

                logger.info(
                    "Generated %d agreement PDF(s) for task %s: %d bytes (compressed from %d)",
                    len(parts), task_id, len(compressed), len(pdf_bytes),
                )
            except Exception:
                logger.exception("Failed to generate agreement PDF for task %s", task_id)
                await _mark_retry("PDF generation failed")
                return
        else:
            # Transcript: one PDF per part (per viewer role).  Each part gets
            # its own role-filtered transcript data built from the shared
            # transcript_json/transcript_data.  Parts are rendered in parallel
            # because each part is fully independent.
            async def _render_transcript_part(part) -> dict | None:
                part_id = part.part_id
                viewer_role = part.viewer_role
                try:
                    part_data = data.model_copy(update={"viewer_role": viewer_role})
                    # Step 1: filter the FULL json by `show_to` →
                    # <role>_transcript_json.
                    role_json = _filter_transcript_json(
                        data.transcript_json, viewer_role,
                    )
                    # Step 2: forge <role>_transcript_data from the filtered
                    # json by id+type.  From here on ONLY the filtered pair
                    # is used — the originals are never passed to the
                    # generator.
                    part_data.transcript_json = role_json
                    part_data.transcript_data = _forge_transcript_data(
                        role_json, data.transcript_data,
                    )
                    pdf_bytes = await _generate_pdf(task_type, part_data)
                    if pdf_bytes is None:
                        logger.error(
                            "PDF generation returned None for task %s part %s",
                            task_id, part_id,
                        )
                        return None

                    from utils.compressor import compress_pdf
                    compressed = await asyncio.get_event_loop().run_in_executor(
                        None, compress_pdf, pdf_bytes
                    )
                    pdf_b64 = base64.b64encode(compressed).decode("ascii")
                    logger.info(
                        "Generated PDF for task %s part %s: %d bytes (compressed from %d)",
                        task_id, part_id, len(compressed), len(pdf_bytes),
                    )
                    return {"part_id": part_id, "pdf_bytes": pdf_b64}
                except Exception:
                    logger.exception(
                        "Failed to generate PDF for task %s part %s",
                        task_id, part_id,
                    )
                    return None

            part_results = await asyncio.gather(
                *(_render_transcript_part(part) for part in parts),
                return_exceptions=True,
            )
            # Atomicity: if ANY part failed, the WHOLE task is failed —
            # nothing is saved (the successful PDFs are discarded too).
            failed = False
            results = []
            for outcome in part_results:
                if isinstance(outcome, Exception) or outcome is None:
                    failed = True
                    continue
                results.append(outcome)
            if failed:
                logger.error(
                    "One or more transcript parts failed for task %s — "
                    "discarding all %d part(s)",
                    task_id, len(results),
                )
                await _mark_retry("One or more transcript parts failed")
                return

        if not results:
            logger.error("No PDFs generated for task %s", task_id)
            await _mark_retry("No PDFs could be generated")
            return

        # ── 5. Store results on the backend (status → generated) ──────
        generated = await update_task_status(task_id, "generated", results=results)
        if not generated:
            logger.error("Failed to store results for task %s", task_id)
            await _mark_retry("Failed to store generated PDFs")
            return

        # ── 6. Notify the bot with the task id only ───────────────────
        # The bot fetches task_type, room_id, parts and results from the
        # backend itself before delivering.
        notified = await send_callback(task_id)
        if not notified:
            logger.error("Bot notification failed for task %s", task_id)
            await _mark_retry("Bot notification failed")
            return

        elapsed = time.time() - start
        logger.info(
            "Task %s completed: %d PDFs stored and bot notified in %.2fs",
            task_id, len(results), elapsed,
        )

    except Exception:
        logger.exception("Unhandled error processing task %s", task_id)
        await _mark_retry("Internal processing error")

    finally:
        _active_jobs -= 1


# ── Transcript role filtering ──────────────────────────────────────────

def _filter_transcript_json(transcript_json, viewer_role: str):
    """Step 1 — filter the FULL transcript json by ``show_to``.

    Keeps entries whose ``show_to`` equals the part's ``viewer_role`` or is
    ``'both'`` (missing ``show_to`` is kept too), preserving the original
    order.  Entries targeting the opposite role are dropped.  This produces
    ``<role>_transcript_json`` — the single source of truth for which
    records this role may see.
    """
    viewer_role = (viewer_role or "").strip().lower()
    filtered = []
    for entry in (transcript_json or []):
        if not isinstance(entry, dict):
            continue
        show_to = str(entry.get("show_to", "")).strip().lower()
        if show_to == "both" or show_to == viewer_role or not show_to:
            filtered.append(entry)
    return filtered


def _forge_transcript_data(role_json, full_transcript_data):
    """Step 2 — forge ``<role>_transcript_data`` from the filtered json.

    Each entry of ``<role>_transcript_json`` (already filtered by
    ``show_to``) is connected to its full data record by **id + type**, so
    the forged data list matches the filtered json 1:1 and only contains
    this role's records.  The unfiltered ``full_transcript_data`` is only
    used as the record source here — it is never handed to the generator.
    """
    # Index the FULL data records by (type, id).  The backend's data
    # records carry no ``type`` key, so the type is inferred from the id
    # field that is present (``msg_id`` -> message, ``complaint_id`` ->
    # complain).
    data_by_key = {}
    for rec in (full_transcript_data or []):
        if not isinstance(rec, dict):
            continue
        rid = rec.get("msg_id") or rec.get("complaint_id") or rec.get("id")
        if rec.get("msg_id"):
            rtype = "message"
        elif rec.get("complaint_id"):
            rtype = "complain"
        else:
            rtype = rec.get("type", "")
        if rid:
            data_by_key[(rtype, str(rid))] = rec

    forged = []
    for entry in (role_json or []):
        if not isinstance(entry, dict):
            forged.append({})
            continue
        etype = entry.get("type", "")
        eid = entry.get("id")
        rec = data_by_key.get((etype, str(eid))) if eid else None
        if rec is None:
            forged.append({})
        else:
            # Copy + stamp the type so the forged record is self-describing
            # for the generator (it carries ``type`` + all full fields).
            rec = dict(rec)
            rec["type"] = etype
            forged.append(rec)
    return forged


# ── PDF Generation dispatch ────────────────────────────────────────────
async def _generate_pdf(task_type: str, data) -> bytes | None:
    """
    Dispatch to the appropriate generator based on task_type.

    Parameters
    ----------
    task_type:
        One of: transcript, agreement, signed_agreement
    data:
        PDFTaskData model with all rendering information.

    Returns
    -------
    Raw PDF bytes, or None on failure.
    """
    loop = asyncio.get_event_loop()

    if task_type == "transcript":
        from generators.transcript import generate_transcript
        return await loop.run_in_executor(
            None, generate_transcript, data.model_dump()
        )

    elif task_type in ("agreement", "signed_agreement"):
        from generators.agreement import generate_agreement
        # For signed agreements, is_signed=True triggers stamp rendering
        payload = data.model_dump()
        if data.payload:
            # Agreement data is nested inside the payload field
            payload.update(data.payload)
        payload["is_signed"] = (task_type == "signed_agreement")
        # Merge logo/watermark from top-level data into payload
        if data.logo_b64 and not payload.get("logo_b64"):
            payload["logo_b64"] = data.logo_b64
        if data.watermark_b64 and not payload.get("watermark_b64"):
            payload["watermark_b64"] = data.watermark_b64
        return await loop.run_in_executor(
            None, generate_agreement, payload
        )

    else:
        logger.error("Unknown task_type: %s", task_type)
        return None
