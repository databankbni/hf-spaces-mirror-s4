from fastapi import FastAPI, Depends, HTTPException, Form, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List

from database import get_db, engine
import models
import schemas

app = FastAPI()

# السماح لتطبيق الفلاتر بالاتصال
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"status": "سيرفر FastAPI شغال وجاهز للاختبار مع Flutter!"}


# ==========================================
# 1. قسم المستخدمين والصلاحيات (Users & Roles)
# ==========================================

@app.get("/users")
def get_users(db: Session = Depends(get_db)):
    all_users = db.query(models.User).all() 
    return {
        "message": "Success",
        "data": all_users,
        "statusCode": 200
    }

@app.post("/users/")
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="الإيميل ده مسجل بالفعل!")
    
    new_user = models.User(
        full_name=user.full_name,
        email=user.email,
        password_hash=user.password_hash,
        phone=user.phone,
        role_id=user.role_id
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return {
        "message": "Success",
        "data": [new_user],
        "statusCode": 200
    }

@app.post("/login")
def login(
    email: str = Form(...), 
    password_hash: str = Form(...), 
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.email == email).first()
    
    if not user or user.password_hash != password_hash:
        raise HTTPException(
            status_code=401, 
            detail="الإيميل أو كلمة المرور غير صحيحة!"
        )
    
    return {
        "message": "Login Successful",
        "data": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role_id": user.role_id,
            "phone": user.phone
        },
        "statusCode": 200
    }

@app.get("/roles")
def get_roles(db: Session = Depends(get_db)):
    all_roles = db.query(models.Role).all()
    return {
        "message": "Success",
        "data": all_roles,
        "statusCode": 200
    }

@app.put("/users/{user_id}")
def update_user(user_id: int, user_data: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود!")
    
    db_user.full_name = user_data.full_name
    db_user.email = user_data.email
    db_user.password_hash = user_data.password_hash
    db_user.phone = user_data.phone
    db_user.role_id = user_data.role_id
    
    db.commit()
    db.refresh(db_user)
    
    return {
        "message": "User updated successfully",
        "data": [db_user],
        "statusCode": 200
    }

@app.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود!")
    
    db.delete(db_user)
    db.commit()
    
    return {
        "message": "User deleted successfully",
        "data": [],
        "statusCode": 200
    }


# ==========================================
# 2. قسم المرضى (Patients)
# ==========================================

@app.get("/patients")
def get_patients(db: Session = Depends(get_db)):
    patients = db.query(models.Patient).all()
    return {
        "message": "Success",
        "data": patients,
        "statusCode": 200
    }

@app.post("/patients/")
def create_patient(patient: schemas.PatientCreate, db: Session = Depends(get_db)):
    new_patient = models.Patient(
        full_name=patient.full_name,
        phone=patient.phone,
        gender=patient.gender,
        age=patient.age,
        medical_history=patient.medical_history
    )
    db.add(new_patient)
    db.commit()
    db.refresh(new_patient)
    
    return {
        "message": "Patient added successfully",
        "data": [new_patient],
        "statusCode": 200
    }

@app.put("/patients/{patient_id}")
def update_patient(patient_id: int, patient_data: schemas.PatientCreate, db: Session = Depends(get_db)):
    db_patient = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not db_patient:
        raise HTTPException(status_code=404, detail="المريض غير موجود!")
    
    db_patient.full_name = patient_data.full_name
    db_patient.phone = patient_data.phone
    db_patient.gender = patient_data.gender
    db_patient.age = patient_data.age
    db_patient.medical_history = patient_data.medical_history
    
    db.commit()
    db.refresh(db_patient)
    
    return {
        "message": "Patient updated successfully",
        "data": [db_patient],
        "statusCode": 200
    }

@app.delete("/patients/{patient_id}")
def delete_patient(patient_id: int, db: Session = Depends(get_db)):
    db_patient = db.query(models.Patient).filter(models.Patient.id == patient_id).first()
    if not db_patient:
        raise HTTPException(status_code=404, detail="المريض غير موجود!")
    
    db.delete(db_patient)
    db.commit()
    
    return {
        "message": "Patient deleted successfully",
        "data": [],
        "statusCode": 200
    }


# ==========================================
# 3. قسم أنواع الزيارات (Visit Types) - الجديد 🆕
# ==========================================

# جلب جميع أنواع الزيارات
@app.get("/visit-types")
def get_visit_types(db: Session = Depends(get_db)):
    visit_types = db.query(models.VisitType).all()
    return {
        "message": "Success",
        "data": visit_types,
        "statusCode": 200
    }

# إضافة نوع زيارة جديد
@app.post("/visit-types/")
def create_visit_type(visit_type: schemas.VisitTypeCreate, db: Session = Depends(get_db)):
    new_visit_type = models.VisitType(name=visit_type.name)
    db.add(new_visit_type)
    db.commit()
    db.refresh(new_visit_type)
    
    return {
        "message": "Visit type added successfully",
        "data": [new_visit_type],
        "statusCode": 200
    }

# جلب نوع زيارة محدد بواسطة ID
@app.get("/visit-types/{visit_type_id}")
def get_visit_type(visit_type_id: int, db: Session = Depends(get_db)):
    visit_type = db.query(models.VisitType).filter(models.VisitType.id == visit_type_id).first()
    if not visit_type:
        raise HTTPException(status_code=404, detail="نوع الزيارة غير موجود!")
    
    return {
        "message": "Success",
        "data": [visit_type],
        "statusCode": 200
    }

# تعديل نوع زيارة
@app.put("/visit-types/{visit_type_id}")
def update_visit_type(visit_type_id: int, visit_type_data: schemas.VisitTypeCreate, db: Session = Depends(get_db)):
    db_visit_type = db.query(models.VisitType).filter(models.VisitType.id == visit_type_id).first()
    if not db_visit_type:
        raise HTTPException(status_code=404, detail="نوع الزيارة غير موجود!")
    
    db_visit_type.name = visit_type_data.name
    db.commit()
    db.refresh(db_visit_type)
    
    return {
        "message": "Visit type updated successfully",
        "data": [db_visit_type],
        "statusCode": 200
    }

# حذف نوع زيارة
@app.delete("/visit-types/{visit_type_id}")
def delete_visit_type(visit_type_id: int, db: Session = Depends(get_db)):
    db_visit_type = db.query(models.VisitType).filter(models.VisitType.id == visit_type_id).first()
    if not db_visit_type:
        raise HTTPException(status_code=404, detail="نوع الزيارة غير موجود!")
    
    db.delete(db_visit_type)
    db.commit()
    
    return {
        "message": "Visit type deleted successfully",
        "data": [],
        "statusCode": 200
    }

# ==========================================
# قسم الحجوزات والزيارات (Visits / Appointments)
# ==========================================

# 1. جلب جميع الحجوزات
@app.get("/visits")
def get_visits(db: Session = Depends(get_db)):
    visits = db.query(models.Visit).all()
    return {
        "message": "Success",
        "data": visits,
        "statusCode": 200
    }

# 2. إنشاء حجز جديد
@app.post("/visits/")
def create_visit(visit: schemas.VisitCreate, db: Session = Depends(get_db)):
    new_visit = models.Visit(
        patient_id=visit.patient_id,
        doctor_id=visit.doctor_id,
        visit_date=visit.visit_date,
        visit_time=visit.visit_time,
        visit_type_id=visit.visit_type_id,
        status=visit.status,
        notes=visit.notes
    )
    db.add(new_visit)
    db.commit()
    db.refresh(new_visit)
    
    return {
        "message": "Visit created successfully",
        "data": [new_visit],
        "statusCode": 200
    }

# 3. جلب مواعيد طبيب معين (خاصة بواجهة الدكتور)
@app.get("/visits/doctor/{doctor_id}")
def get_doctor_visits(doctor_id: int, db: Session = Depends(get_db)):
    visits = db.query(models.Visit).filter(models.Visit.doctor_id == doctor_id).all()
    return {
        "message": "Success",
        "data": visits,
        "statusCode": 200
    }

# 4. تعديل بيانات حجز أو تغيير حالته (completed, cancelled, confirmed)
@app.put("/visits/{visit_id}")
def update_visit(visit_id: int, visit_data: schemas.VisitCreate, db: Session = Depends(get_db)):
    db_visit = db.query(models.Visit).filter(models.Visit.id == visit_id).first()
    if not db_visit:
        raise HTTPException(status_code=404, detail="الحجز غير موجود!")
    
    db_visit.patient_id = visit_data.patient_id
    db_visit.doctor_id = visit_data.doctor_id
    db_visit.visit_date = visit_data.visit_date
    db_visit.visit_time = visit_data.visit_time
    db_visit.visit_type_id = visit_data.visit_type_id
    db_visit.status = visit_data.status
    db_visit.notes = visit_data.notes
    
    db.commit()
    db.refresh(db_visit)
    
    return {
        "message": "Visit updated successfully",
        "data": [db_visit],
        "statusCode": 200
    }

# 5. حذف حجز
@app.delete("/visits/{visit_id}")
def delete_visit(visit_id: int, db: Session = Depends(get_db)):
    db_visit = db.query(models.Visit).filter(models.Visit.id == visit_id).first()
    if not db_visit:
        raise HTTPException(status_code=404, detail="الحجز غير موجود!")
    
    db.delete(db_visit)
    db.commit()
    
    return {
        "message": "Visit deleted successfully",
        "data": [],
        "statusCode": 200
    }

# ==========================================
# 5. قسم نتائج الكشف والروشتة (Results / Prescriptions)
# ==========================================

# 1. جلب جميع نتائج الكشوفات
@app.get("/results")
def get_results(db: Session = Depends(get_db)):
    results = db.query(models.Result).all()
    return {
        "message": "Success",
        "data": results,
        "statusCode": 200
    }

# 2. إنشاء نتيجة كشف جديدة (تشخيص + أدوية)
@app.post("/results/")
def create_result(result: schemas.ResultCreate, db: Session = Depends(get_db)):
    # التأكد من وجود الزيارة أولاً
    visit = db.query(models.Visit).filter(models.Visit.id == result.visit_id).first()
    if not visit:
        raise HTTPException(status_code=404, detail="رقم الزيارة/الحجز غير موجود!")

    new_result = models.Result(
        visit_id=result.visit_id,
        diagnosis=result.diagnosis,
        medicines=result.medicines
    )
    db.add(new_result)
    db.commit()
    db.refresh(new_result)
    
    return {
        "message": "Diagnosis and prescription added successfully",
        "data": [new_result],
        "statusCode": 200
    }

# 3. جلب نتيجة كشف لزيارة معينة (بواسطة visit_id)
@app.get("/results/visit/{visit_id}")
def get_result_by_visit(visit_id: int, db: Session = Depends(get_db)):
    result = db.query(models.Result).filter(models.Result.visit_id == visit_id).first()
    if not result:
        raise HTTPException(status_code=404, detail="لا توجد نتائج أو روشتة لهذه الزيارة")
    
    return {
        "message": "Success",
        "data": [result],
        "statusCode": 200
    }

# 4. تعديل تشخيص أو أدوية زائر
@app.put("/results/{result_id}")
def update_result(result_id: int, result_data: schemas.ResultCreate, db: Session = Depends(get_db)):
    db_result = db.query(models.Result).filter(models.Result.id == result_id).first()
    if not db_result:
        raise HTTPException(status_code=404, detail="السجل غير موجود!")
    
    db_result.visit_id = result_data.visit_id
    db_result.diagnosis = result_data.diagnosis
    db_result.medicines = result_data.medicines
    
    db.commit()
    db.refresh(db_result)
    
    return {
        "message": "Result updated successfully",
        "data": [db_result],
        "statusCode": 200
    }

# 5. حذف نتيجة كشف
@app.delete("/results/{result_id}")
def delete_result(result_id: int, db: Session = Depends(get_db)):
    db_result = db.query(models.Result).filter(models.Result.id == result_id).first()
    if not db_result:
        raise HTTPException(status_code=404, detail="السجل غير موجود!")
    
    db.delete(db_result)
    db.commit()
    
    return {
        "message": "Result deleted successfully",
        "data": [],
        "statusCode": 200
    }

# --- 1. Endpoints الخاصة بالأقسام (Sections) ---

@app.get("/sections")
def get_sections(db: Session = Depends(get_db)):
    sections = db.query(models.Section).all()
    return {"message": "Success", "data": sections, "statusCode": 200}

@app.post("/sections")
def create_section(section: schemas.SectionCreate, db: Session = Depends(get_db)):
    new_section = models.Section(Name=section.Name)
    db.add(new_section)
    db.commit()
    db.refresh(new_section)
    return {"message": "Section created successfully", "data": [new_section], "statusCode": 201}


# --- 2. Endpoints الخاصة بالدكاترة (Doctors) ---

@app.get("/doctors")
def get_doctors(db: Session = Depends(get_db)):
    doctors = db.query(models.Doctor).all()
    return {"message": "Success", "data": doctors, "statusCode": 200}

@app.post("/doctors")
def create_doctor(doctor: schemas.DoctorCreate, db: Session = Depends(get_db)):
    new_doctor = models.Doctor(name=doctor.name, section_id=doctor.section_id)
    db.add(new_doctor)
    db.commit()
    db.refresh(new_doctor)
    return {"message": "Doctor created successfully", "data": [new_doctor], "statusCode": 201}

@app.put("/doctors/{doctor_id}")
def update_doctor(doctor_id: int, doctor: schemas.DoctorCreate, db: Session = Depends(get_db)):
    doc_query = db.query(models.Doctor).filter(models.Doctor.id == doctor_id)
    existing_doc = doc_query.first()
    if not existing_doc:
        raise HTTPException(status_code=404, detail="Doctor not found")
    
    doc_query.update(doctor.dict())
    db.commit()
    return {"message": "Doctor updated successfully", "data": [doc_query.first()], "statusCode": 200}

# ==========================================
# تشغيل السيرفر (في النهاية تماماً)
# ==========================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=7860)
    