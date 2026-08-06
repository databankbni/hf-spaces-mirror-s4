from pydantic import BaseModel
from typing import Optional
from datetime import date, time, datetime

# 1. Sections
class SectionCreate(BaseModel):
    Name: str

class SectionResponse(SectionCreate):
    id: int
    class Config:
        from_attributes = True

# 2. Roles
class RoleCreate(BaseModel):
    role_name: str

# 3. Visit Types
class VisitTypeCreate(BaseModel):
    name: str

# 4. Users
class UserCreate(BaseModel):
    full_name: str
    email: str
    password_hash: str
    phone: Optional[str] = None
    role_id: int

# 5. Doctors (محدث بناءً على إضافة section_id)
class DoctorCreate(BaseModel):
    name: str
    section_id: Optional[int] = None

class DoctorResponse(DoctorCreate):
    id: int
    class Config:
        from_attributes = True

# 6. Patients (محدث بناءً على الأعمدة الجديدة Doctor_id و section_id)
class PatientCreate(BaseModel):
    name: str
    Phone: Optional[float] = None
    Age: Optional[float] = None
    gender: Optional[str] = None
    medical_history: Optional[str] = None
    Doctor_id: Optional[int] = None
    section_id: Optional[int] = None

class PatientResponse(PatientCreate):
    id: int
    class Config:
        from_attributes = True

# 7. Visits
class VisitCreate(BaseModel):
    patient_id: int
    doctor_id: int
    visit_date: date
    visit_time: time
    visit_type_id: Optional[int] = None
    status: Optional[str] = "pending"
    notes: Optional[str] = None

# 8. Results (محدث بناءً على إضافة Patient_id و Doctor_id)
class ResultCreate(BaseModel):
    visit_id: int
    diagnosis: str
    medicines: Optional[str] = None
    Patient_id: Optional[int] = None
    Doctor_id: Optional[int] = None

class ResultResponse(ResultCreate):
    id: int
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True