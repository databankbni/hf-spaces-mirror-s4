from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker

# بيانات الاتصال بقاعدة البيانات الخاصة بك
DATABASE_URL = "postgresql://postgres.qnwfvvhpnromdurgarci:Azan$Elaf99@aws-0-eu-west-1.pooler.supabase.com:6543/postgres"

# إنشاء محرك الاتصال
engine = create_engine(DATABASE_URL)

# إنشاء جلسة للتعامل مع قاعدة البيانات
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# الأساس اللي هنبني عليه الجداول بعدين
Base = declarative_base()

# دالة لفتح وإغلاق الاتصال مع كل طلب (Request) من الفلاتر
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()