import os
from database import engine, Base
from sqlalchemy.orm import Session
import models
import auth
from getpass import getpass

Base.metadata.create_all(bind=engine)

db = Session(bind=engine)

doctors = [
    ("Терапевт", "Айдос Нұрланов", "101"),
    ("Кардиолог", "Айнұр Сәрсенова", "102"),
    ("Невролог", "Ерлан Ахметов", "103"),
    ("Педиатр", "Дана Омарова", "104"),
    ("Хирург", "Арман Қасымов", "105"),
    ("Стоматолог", "Әлия Жұмабаева", "106")
]


def get_password(variable, prompt):
    password = os.getenv(variable)

    if not password:
        if os.getenv("RENDER"):
            raise SystemExit(f"Missing variable: {variable}")

        password = getpass(prompt)

    if len(password) < 8:
        raise SystemExit("Minimum 8 characters")

    return password


password = get_password(
    "DOCTOR_PASSWORD",
    "Demo doctor password: "
)

for number, (specialty_name, full_name, room) in enumerate(doctors, 1):

    specialty = db.query(models.Specialty).filter_by(
        name=specialty_name
    ).first()

    if not specialty:
        specialty = models.Specialty(
            name=specialty_name
        )
        db.add(specialty)
        db.flush()

    email = f"doctor{number}@medqueue.kz"

    user = db.query(models.User).filter_by(
        email=email
    ).first()

    if not user:
        user = models.User(
            full_name=full_name,
            email=email,
            password_hash=auth.hash_password(password),
            role="doctor"
        )

        db.add(user)
        db.flush()

    if user.role != "doctor":
        continue

    doctor = db.query(models.Doctor).filter_by(
        user_id=user.id
    ).first()

    if not doctor:
        doctor = models.Doctor(
            user_id=user.id,
            specialty_id=specialty.id,
            room_number=room,
            is_active=True
        )

        db.add(doctor)

    print(f"OK: {full_name} - {email}")

admin = db.query(models.User).filter_by(
    email="admin@medqueue.kz"
).first()

if not admin:
    admin_password = get_password(
        "ADMIN_PASSWORD",
        "Admin password: "
    )

    admin = models.User(
        full_name="Administrator",
        email="admin@medqueue.kz",
        password_hash=auth.hash_password(admin_password),
        role="admin"
    )

    db.add(admin)

    print("OK: Administrator - admin@medqueue.kz")

db.commit()
db.close()

print("Database successfully updated!")