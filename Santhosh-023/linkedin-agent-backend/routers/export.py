from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from database import get_db, Person, Company, Export
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
import io
from datetime import datetime

router = APIRouter(prefix="/export", tags=["export"])


@router.get("/excel")
def export_excel(
    company_name: str = Query(...),
    role: str = Query(None),
    db: Session = Depends(get_db),
):
    company = db.query(Company).filter(Company.name.ilike(f"%{company_name}%")).first()
    if not company:
        return {"error": "Company not found"}

    query = db.query(Person).filter(Person.company_id == company.id)
    if role:
        query = query.filter(Person.title.ilike(f"%{role}%"))

    people = query.all()

    wb = Workbook()
    ws = wb.active
    ws.title = "People"

    # Header style
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="0284C7")
    headers = ["Name", "Title", "LinkedIn URL", "Email", "Email Source", "Phone", "Location", "Source", "Scraped At"]

    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    # Data rows
    for row, p in enumerate(people, 2):
        ws.cell(row=row, column=1, value=p.name)
        ws.cell(row=row, column=2, value=p.title)
        ws.cell(row=row, column=3, value=p.linkedin_url)
        ws.cell(row=row, column=4, value=p.email)
        ws.cell(row=row, column=5, value=p.email_source or "")
        ws.cell(row=row, column=6, value=p.phone or "")
        ws.cell(row=row, column=7, value="")
        ws.cell(row=row, column=8, value=p.source or "")
        ws.cell(row=row, column=9, value=str(p.created_at)[:10] if p.created_at else "")

    # Auto-size columns
    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 50)

    # Save log
    filename = f"{company_name}_{role or 'all'}_{datetime.now().strftime('%Y%m%d')}.xlsx"
    db.add(Export(filename=filename, company=company_name, role=role, row_count=len(people)))
    db.commit()

    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)

    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
