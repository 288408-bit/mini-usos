from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..audit import add_row, remove_row, save_change
from ..auth import ph, require_role
from ..database import get_db
from ..models import (Enrollment, GradeCategory, Role, Subject, SubjectCategory,
                      TeachingAssignment, User)
from ..queries import Z1_WEIGHTED_AVG, Z2_CATEGORY_STATS, run
from ..schemas import (CategoryCreate, CategoryUpdate, SubjectCategoryCreate,
                       SubjectCategoryUpdate, SubjectCreate, UserCreate, UserRef,
                       UserUpdate)

router = APIRouter(prefix="/admin", tags=["admin"])
admin_dep = require_role("admin")


def role_name(db: Session, user: User) -> str:
    return db.get(Role, user.role_id).name


def get_or_404(db: Session, model, id_: int, what: str):
    obj = db.get(model, id_)
    if not obj:
        raise HTTPException(404, f"Nie znaleziono: {what}")
    return obj


def user_out(db: Session, u: User) -> dict:
    return {"id": u.id, "email": u.email, "first_name": u.first_name,
            "last_name": u.last_name, "album_number": u.album_number,
            "is_active": u.is_active, "role": role_name(db, u)}


# użytkownicy
@router.get("/users", summary="Lista użytkowników (filtr ?role=student)")
def list_users(role: str | None = None, a: User = Depends(admin_dep),
               db: Session = Depends(get_db)):
    q = db.query(User).join(Role, Role.id == User.role_id)
    if role:
        q = q.filter(Role.name == role)
    return [user_out(db, u) for u in q.order_by(User.last_name, User.first_name).all()]


@router.post("/users", status_code=201, summary="Utworzenie konta (TR5)")
def create_user(body: UserCreate, a: User = Depends(admin_dep),
                db: Session = Depends(get_db)):
    role = db.query(Role).filter_by(name=body.role).first()
    if not role:
        raise HTTPException(400, "Nieznana rola")
    if body.role == "student" and not body.album_number:
        raise HTTPException(400, "Student musi mieć numer albumu")
    if body.role != "student" and body.album_number:
        raise HTTPException(400, "Numer albumu tylko dla studentów")
    u = add_row(db, User(email=body.email, password_hash=ph.hash(body.password),
                         first_name=body.first_name, last_name=body.last_name,
                         role_id=role.id, album_number=body.album_number,
                         is_active=True), a.id)
    db.commit()
    return user_out(db, u)


@router.put("/users/{user_id}", summary="Edycja, dezaktywacja, zmiana hasła")
def update_user(user_id: int, body: UserUpdate, a: User = Depends(admin_dep),
                db: Session = Depends(get_db)):
    u = get_or_404(db, User, user_id, "użytkownik")
    if u.id == a.id and body.is_active is False:
        raise HTTPException(400, "Nie możesz dezaktywować własnego konta")
    if body.first_name is not None:
        u.first_name = body.first_name
    if body.last_name is not None:
        u.last_name = body.last_name
    if body.is_active is not None:
        u.is_active = body.is_active
    if body.password is not None:
        u.password_hash = ph.hash(body.password)
    save_change(db, u, a.id)
    db.commit()
    return user_out(db, u)


# przedmioty
@router.get("/subjects", summary="Lista przedmiotów")
def list_subjects(a: User = Depends(admin_dep), db: Session = Depends(get_db)):
    rows = db.execute(text("SELECT id, code, name FROM subjects ORDER BY code")).mappings().all()
    return [dict(r) for r in rows]


@router.post("/subjects", status_code=201, summary="Utworzenie przedmiotu (TR6)")
def create_subject(body: SubjectCreate, a: User = Depends(admin_dep),
                   db: Session = Depends(get_db)):
    s = add_row(db, Subject(code=body.code, name=body.name), a.id)
    db.commit()
    return {"id": s.id, "code": s.code, "name": s.name}


@router.get("/subjects/{subject_id}", summary="Szczegóły przedmiotu: nauczyciele, studenci, kategorie")
def subject_details(subject_id: int, a: User = Depends(admin_dep),
                    db: Session = Depends(get_db)):
    s = get_or_404(db, Subject, subject_id, "przedmiot")
    p = {"sid": subject_id}
    teachers = db.execute(text("""
        SELECT ta.id AS assignment_id, u.id AS user_id, u.first_name, u.last_name
        FROM teaching_assignments ta JOIN users u ON u.id = ta.teacher_id
        WHERE ta.subject_id = :sid"""), p).mappings().all()
    students = db.execute(text("""
        SELECT e.id AS enrollment_id, u.id AS user_id, u.first_name, u.last_name, u.album_number
        FROM enrollments e JOIN users u ON u.id = e.student_id
        WHERE e.subject_id = :sid"""), p).mappings().all()
    cats = db.execute(text("""
        SELECT sc.id AS subject_category_id, gc.id AS category_id, gc.name, sc.weight
        FROM subject_categories sc JOIN grade_categories gc ON gc.id = sc.category_id
        WHERE sc.subject_id = :sid"""), p).mappings().all()
    return {"id": s.id, "code": s.code, "name": s.name,
            "teachers": [dict(r) for r in teachers],
            "students": [dict(r) for r in students],
            "categories": [dict(r) for r in cats]}


@router.post("/subjects/{subject_id}/teachers", status_code=201, summary="Przypisanie nauczyciela (TR6)")
def assign_teacher(subject_id: int, body: UserRef, a: User = Depends(admin_dep),
                   db: Session = Depends(get_db)):
    get_or_404(db, Subject, subject_id, "przedmiot")
    u = get_or_404(db, User, body.user_id, "użytkownik")
    if role_name(db, u) != "teacher":
        raise HTTPException(400, "Użytkownik nie jest nauczycielem")
    ta = add_row(db, TeachingAssignment(subject_id=subject_id, teacher_id=u.id), a.id)
    db.commit()
    return {"id": ta.id}


@router.delete("/teaching-assignments/{ta_id}", summary="Usunięcie przypisania nauczyciela")
def unassign_teacher(ta_id: int, a: User = Depends(admin_dep), db: Session = Depends(get_db)):
    remove_row(db, get_or_404(db, TeachingAssignment, ta_id, "przypisanie"), a.id)
    db.commit()
    return {"deleted": True}


@router.post("/subjects/{subject_id}/students", status_code=201, summary="Zapis studenta na przedmiot (TR6)")
def enroll_student(subject_id: int, body: UserRef, a: User = Depends(admin_dep),
                   db: Session = Depends(get_db)):
    get_or_404(db, Subject, subject_id, "przedmiot")
    u = get_or_404(db, User, body.user_id, "użytkownik")
    if role_name(db, u) != "student":
        raise HTTPException(400, "Użytkownik nie jest studentem")
    e = add_row(db, Enrollment(subject_id=subject_id, student_id=u.id), a.id)
    db.commit()
    return {"id": e.id}


@router.delete("/enrollments/{enrollment_id}", summary="Wypisanie studenta (409 gdy ma oceny)")
def unenroll(enrollment_id: int, a: User = Depends(admin_dep), db: Session = Depends(get_db)):
    remove_row(db, get_or_404(db, Enrollment, enrollment_id, "zapis"), a.id)
    db.commit()
    return {"deleted": True}


# słownik kategorii
@router.get("/categories", summary="Słownik kategorii ocen (H.7)")
def list_categories(a: User = Depends(admin_dep), db: Session = Depends(get_db)):
    rows = db.execute(text(
        "SELECT id, name, default_weight FROM grade_categories ORDER BY name")).mappings().all()
    return [dict(r) for r in rows]


@router.post("/categories", status_code=201, summary="Dodanie kategorii do słownika (TR7)")
def create_category(body: CategoryCreate, a: User = Depends(admin_dep),
                    db: Session = Depends(get_db)):
    c = add_row(db, GradeCategory(name=body.name, default_weight=body.default_weight), a.id)
    db.commit()
    return {"id": c.id, "name": c.name, "default_weight": c.default_weight}


@router.put("/categories/{category_id}", summary="Zmiana nazwy lub wagi domyślnej (TR7)")
def update_category(category_id: int, body: CategoryUpdate, a: User = Depends(admin_dep),
                    db: Session = Depends(get_db)):
    c = get_or_404(db, GradeCategory, category_id, "kategoria")
    if body.name is not None:
        c.name = body.name
    if body.default_weight is not None:
        c.default_weight = body.default_weight
    save_change(db, c, a.id)
    db.commit()
    return {"id": c.id, "name": c.name, "default_weight": c.default_weight}


@router.delete("/categories/{category_id}", summary="Usunięcie kategorii (409 gdy jest używana)")
def delete_category(category_id: int, a: User = Depends(admin_dep),
                    db: Session = Depends(get_db)):
    remove_row(db, get_or_404(db, GradeCategory, category_id, "kategoria"), a.id)
    db.commit()
    return {"deleted": True}


# kategorie na przedmiocie
@router.post("/subjects/{subject_id}/categories", status_code=201, summary="Dodanie kategorii do przedmiotu (TR7)")
def add_subject_category(subject_id: int, body: SubjectCategoryCreate,
                         a: User = Depends(admin_dep), db: Session = Depends(get_db)):
    get_or_404(db, Subject, subject_id, "przedmiot")
    cat = get_or_404(db, GradeCategory, body.category_id, "kategoria")
    sc = add_row(db, SubjectCategory(subject_id=subject_id, category_id=cat.id,
                                     weight=body.weight or cat.default_weight), a.id)
    db.commit()
    return {"id": sc.id}


@router.put("/subject-categories/{sc_id}", summary="Zmiana wagi kategorii na przedmiocie")
def update_subject_category(sc_id: int, body: SubjectCategoryUpdate,
                            a: User = Depends(admin_dep), db: Session = Depends(get_db)):
    sc = get_or_404(db, SubjectCategory, sc_id, "kategoria przedmiotu")
    sc.weight = body.weight
    save_change(db, sc, a.id)
    db.commit()
    return {"id": sc.id, "weight": sc.weight}


@router.delete("/subject-categories/{sc_id}", summary="Usunięcie kategorii z przedmiotu (409 gdy są oceny)")
def delete_subject_category(sc_id: int, a: User = Depends(admin_dep),
                            db: Session = Depends(get_db)):
    remove_row(db, get_or_404(db, SubjectCategory, sc_id, "kategoria przedmiotu"), a.id)
    db.commit()
    return {"deleted": True}


# raporty i audyt
@router.get("/reports/averages", summary="Średnie ważone wszystkich studentów (Z1)")
def report_averages(subject_id: int | None = None, a: User = Depends(admin_dep),
                    db: Session = Depends(get_db)):
    return run(db, Z1_WEIGHTED_AVG, student_id=None, subject_id=subject_id)


@router.get("/reports/category-stats", summary="Statystyki ocen według kategorii (Z2)")
def report_category_stats(subject_id: int | None = None, a: User = Depends(admin_dep),
                          db: Session = Depends(get_db)):
    return run(db, Z2_CATEGORY_STATS, subject_id=subject_id)


@router.get("/audit-log", summary="Historia zmian z audit_log (WF.11)")
def audit_log(table: str | None = None, record_id: int | None = None,
              limit: int = Query(50, ge=1, le=500),
              a: User = Depends(admin_dep), db: Session = Depends(get_db)):
    """najnowsze na górze, np. ?table=grades&record_id=3"""
    rows = db.execute(text("""
        SELECT l.id, l.table_name, l.record_id, l.action, l.old_values, l.new_values,
               l.changed_at, l.changed_by, u.email AS changed_by_email
        FROM audit_log l LEFT JOIN users u ON u.id = l.changed_by
        WHERE (CAST(:t AS varchar) IS NULL OR l.table_name = :t)
          AND (CAST(:r AS integer) IS NULL OR l.record_id = :r)
        ORDER BY l.id DESC
        LIMIT :lim"""), {"t": table, "r": record_id, "lim": limit}).mappings().all()
    return [dict(r) for r in rows]
