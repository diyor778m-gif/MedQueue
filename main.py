from fastapi import FastAPI, Depends, HTTPException, Request, Header
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import func, text

from database import engine, Base, get_db
import models
import schemas
import auth


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Емхананың электрондық кезек жүйесі",
    version="1.0"
)

app.mount(
    "/static",
    StaticFiles(directory="static"),
    name="static"
)

templates = Jinja2Templates(directory="templates")


# ==========================
# СТРАНИЦЫ САЙТА
# ==========================

@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


@app.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={}
    )


@app.get("/register")
def register_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={}
    )


@app.get("/patient")
def patient_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="patient.html",
        context={}
    )


@app.get("/doctor")
def doctor_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="doctor.html",
        context={}
    )


@app.get("/admin")
def admin_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context={}
    )


@app.get("/display")
def display_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="display.html",
        context={}
    )


# ==========================
# ПРОВЕРКА АВТОРИЗАЦИИ
# ==========================

def get_current_user(
    authorization: str = Header(default=""),
    db: Session = Depends(get_db)
):
    token = authorization.removeprefix("Bearer ").strip()

    user_id = auth.get_user_id(token)

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Жүйеге қайта кіріңіз"
        )

    user = db.query(models.User).filter(
        models.User.id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Пайдаланушы табылмады"
        )

    return user


def check_role(user, role):
    if user.role != role:
        raise HTTPException(
            status_code=403,
            detail="Рұқсат жоқ"
        )


# ==========================
# РЕГИСТРАЦИЯ
# ==========================

@app.post("/api/register")
def register(
    data: schemas.UserCreate,
    db: Session = Depends(get_db)
):
    email = data.email.strip().lower()

    existing_user = db.query(models.User).filter(
        models.User.email == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Бұл электрондық пошта тіркелген"
        )

    user = models.User(
        full_name=data.full_name.strip(),
        email=email,
        password_hash=auth.hash_password(data.password),
        role="patient"
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "message": "Тіркелу сәтті аяқталды",
        "id": user.id
    }


# ==========================
# ВХОД В СИСТЕМУ
# ==========================

@app.post("/api/login")
def login(
    data: schemas.UserLogin,
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(
        models.User.email == data.email.strip().lower()
    ).first()

    if not user or not auth.verify_password(
        data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Логин немесе құпиясөз қате"
        )

    return {
        "token": auth.create_token(user.id),
        "role": user.role,
        "full_name": user.full_name
    }


@app.post("/api/logout")
def logout(
    authorization: str = Header(default="")
):
    token = authorization.removeprefix("Bearer ").strip()
    auth.remove_token(token)

    return {"message": "Жүйеден шықтыңыз"}


@app.get("/api/me")
def profile(
    user: models.User = Depends(get_current_user)
):
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role
    }


# ==========================
# СПЕЦИАЛЬНОСТИ
# ==========================

@app.get("/api/specialties")
def get_specialties(
    db: Session = Depends(get_db)
):
    return db.query(models.Specialty).order_by(
        models.Specialty.name
    ).all()


# ==========================
# СПИСОК ВРАЧЕЙ
# ==========================

@app.get("/api/doctors")
def get_doctors(
    specialty_id: int = None,
    db: Session = Depends(get_db)
):
    query = db.query(
        models.Doctor,
        models.User,
        models.Specialty
    ).join(
        models.User,
        models.Doctor.user_id == models.User.id
    ).join(
        models.Specialty,
        models.Doctor.specialty_id == models.Specialty.id
    ).filter(
        models.Doctor.is_active == True
    )

    if specialty_id is not None:
        query = query.filter(
            models.Doctor.specialty_id == specialty_id
        )

    result = []

    for doctor, user, specialty in query.all():
        result.append({
            "id": doctor.id,
            "full_name": user.full_name,
            "specialty": specialty.name,
            "specialty_id": specialty.id,
            "room_number": doctor.room_number
        })

    return result


# ==========================
# ИНФОРМАЦИЯ О ТАЛОНЕ
# ==========================

def queue_info(item, db):
    doctor = db.get(models.Doctor, item.doctor_id)
    doctor_user = db.get(models.User, doctor.user_id)

    specialty = db.get(
        models.Specialty,
        doctor.specialty_id
    )

    return {
        "id": item.id,
        "queue_number": item.queue_number,
        "ticket": f"A-{item.queue_number:03d}",
        "doctor_id": doctor.id,
        "doctor_name": doctor_user.full_name,
        "specialty": specialty.name,
        "room_number": doctor.room_number,
        "status": item.status,
        "created_at": item.created_at
    }


# ==========================
# СОЗДАНИЕ ЭЛЕКТРОННОЙ ОЧЕРЕДИ
# ==========================

@app.post("/api/queue")
def create_queue(
    data: schemas.QueueCreate,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_role(user, "patient")
    patient_id = user.id

    # Блокировка записи SQLite при выдаче номера
    db.rollback()
    db.execute(text("BEGIN IMMEDIATE"))

    doctor = db.query(models.Doctor).filter(
        models.Doctor.id == data.doctor_id,
        models.Doctor.is_active == True
    ).first()

    if not doctor:
        raise HTTPException(
            status_code=404,
            detail="Дәрігер табылмады"
        )

    existing = db.query(models.Queue).filter(
        models.Queue.patient_id == patient_id,
        models.Queue.doctor_id == doctor.id,
        models.Queue.status.in_([
            "waiting",
            "called",
            "in_progress"
        ])
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Сіз осы дәрігердің кезегінде тұрсыз"
        )

    last_number = db.query(
        func.max(models.Queue.queue_number)
    ).scalar()

    number = (last_number or 0) + 1

    item = models.Queue(
        patient_id=patient_id,
        doctor_id=doctor.id,
        queue_number=number,
        status="waiting"
    )

    db.add(item)
    db.commit()
    db.refresh(item)

    return queue_info(item, db)


# ==========================
# МОЯ ОЧЕРЕДЬ И ИСТОРИЯ
# ==========================

@app.get("/api/my-queue")
def my_queue(
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_role(user, "patient")

    items = db.query(models.Queue).filter(
        models.Queue.patient_id == user.id
    ).order_by(
        models.Queue.id.desc()
    ).all()

    return [
        queue_info(item, db)
        for item in items
    ]


# ==========================
# ОТМЕНА ЗАПИСИ
# ==========================

@app.delete("/api/queue/{queue_id}")
def cancel_queue(
    queue_id: int,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_role(user, "patient")

    item = db.query(models.Queue).filter(
        models.Queue.id == queue_id,
        models.Queue.patient_id == user.id
    ).first()

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Кезек табылмады"
        )

    if item.status != "waiting":
        raise HTTPException(
            status_code=400,
            detail="Бұл кезекті жою мүмкін емес"
        )

    item.status = "cancelled"
    db.commit()

    return {
        "message": "Кезек жойылды"
    }


# ==========================
# КАБИНЕТ ВРАЧА
# ==========================

@app.get("/api/doctor/queue")
def doctor_queue(
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_role(user, "doctor")

    doctor = db.query(models.Doctor).filter(
        models.Doctor.user_id == user.id
    ).first()

    if not doctor:
        raise HTTPException(
            status_code=404,
            detail="Дәрігер табылмады"
        )

    items = db.query(models.Queue).filter(
        models.Queue.doctor_id == doctor.id
    ).order_by(
        models.Queue.queue_number
    ).all()

    result = []

    for item in items:
        patient = db.get(
            models.User,
            item.patient_id
        )

        info = queue_info(item, db)
        info["patient_name"] = patient.full_name

        result.append(info)

    return result


# ==========================
# ИЗМЕНЕНИЕ СТАТУСА ОЧЕРЕДИ
# ==========================

@app.patch("/api/queue/{queue_id}/status")
def update_status(
    queue_id: int,
    data: schemas.QueueStatusUpdate,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if user.role not in ["doctor", "admin"]:
        raise HTTPException(
            status_code=403,
            detail="Рұқсат жоқ"
        )

    item = db.get(models.Queue, queue_id)

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Кезек табылмады"
        )

    doctor = db.get(models.Doctor, item.doctor_id)

    if user.role == "doctor" and doctor.user_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="Рұқсат жоқ"
        )

    transitions = {
        "waiting": ["called", "cancelled"],
        "called": ["in_progress", "cancelled"],
        "in_progress": ["completed"],
        "completed": [],
        "cancelled": []
    }

    if data.status not in transitions.get(item.status, []):
        raise HTTPException(
            status_code=400,
            detail="Кезек күйін өзгерту мүмкін емес"
        )

    item.status = data.status
    db.commit()

    return queue_info(item, db)


# ==========================
# ЭЛЕКТРОННОЕ ТАБЛО
# ==========================

@app.get("/api/display")
def display_queue(
    db: Session = Depends(get_db)
):
    items = db.query(models.Queue).filter(
        models.Queue.status.in_([
            "waiting",
            "called",
            "in_progress"
        ])
    ).order_by(
        models.Queue.queue_number
    ).all()

    result = []

    for item in items:
        doctor = db.get(models.Doctor, item.doctor_id)

        result.append({
            "ticket": f"A-{item.queue_number:03d}",
            "room_number": doctor.room_number,
            "status": item.status
        })

    return result


# ==========================
# ПАНЕЛЬ АДМИНИСТРАТОРА
# ==========================

@app.get("/api/admin/stats")
def admin_stats(
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_role(user, "admin")

    return {
        "patients": db.query(models.User).filter(
            models.User.role == "patient"
        ).count(),

        "doctors": db.query(models.Doctor).count(),

        "specialties": db.query(
            models.Specialty
        ).count(),

        "waiting": db.query(models.Queue).filter(
            models.Queue.status == "waiting"
        ).count(),

        "completed": db.query(models.Queue).filter(
            models.Queue.status == "completed"
        ).count(),

        "total_queue": db.query(models.Queue).count()
    }


@app.post("/api/admin/specialties")
def add_specialty(
    data: schemas.SpecialtyCreate,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_role(user, "admin")

    name = data.name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Мамандық атауын енгізіңіз"
        )

    existing = db.query(models.Specialty).filter(
        models.Specialty.name == name
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Бұл мамандық бар"
        )

    specialty = models.Specialty(name=name)

    db.add(specialty)
    db.commit()
    db.refresh(specialty)

    return specialty


@app.post("/api/admin/doctors")
def add_doctor(
    data: schemas.DoctorCreate,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    check_role(user, "admin")

    doctor_user = db.get(models.User, data.user_id)
    specialty = db.get(models.Specialty, data.specialty_id)

    if not doctor_user or not specialty:
        raise HTTPException(
            status_code=404,
            detail="Пайдаланушы немесе мамандық табылмады"
        )

    if doctor_user.role == "admin":
        raise HTTPException(
            status_code=400,
            detail="Әкімші рөлін өзгертуге болмайды"
        )

    existing = db.query(models.Doctor).filter(
        models.Doctor.user_id == data.user_id
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Бұл дәрігер тіркелген"
        )

    doctor_user.role = "doctor"

    doctor = models.Doctor(
        user_id=data.user_id,
        specialty_id=data.specialty_id,
        room_number=data.room_number,
        is_active=data.is_active
    )

    db.add(doctor)
    db.commit()
    db.refresh(doctor)

    return {
        "message": "Дәрігер қосылды",
        "id": doctor.id
    }