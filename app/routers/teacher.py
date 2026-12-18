from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..audit import add_row, remove_row, save_change
from ..auth import require_role
from ..database import get_db
from ..models import (Enrollment, Grade, GradeComment, SubjectCategory,
                      TeachingAssignment, User)
from ..queries import Z1_WEIGHTED_AVG, Z2_CATEGORY_STATS, run
from ..schemas import GradeCreate, GradeUpdate

router = APIRouter(prefix="/teacher", tags=["teacher"])
teacher_dep = require_role("teacher")


def ensure_teaches(db: Session, teacher_id: int, subject_id: int):
    ok = db.query(TeachingAssignment).filter_by(
        teacher_id=teacher_id, subject_id=subject_id).first()
    if not ok:
        raise HTTPException(403, "Nie prowadzisz tego przedmiotu")


def check_category(db: Session, sc_id: int, subject_id: int):
    sc = db.get(SubjectCategory, sc_id)
    if not sc or sc.subject_id != subject_id:
        raise HTTPException(400, "Kategoria nie należy do tego przedmiotu")


def get_grade_checked(db: Session, grade_id: int, teacher_id: int):
    # 404 gdy nie ma oceny, 403 gdy cudzy przedmiot
    grade = db.get(Grade, grade_id)
    if not grade:
        raise HTTPException(404, "Nie ma takiej oceny")
    enr = db.get(Enrollment, grade.enrollment_id)
    ensure_teaches(db, teacher_id, enr.subject_id)
    return grade, enr


@router.get("/subjects", summary="Prowadzone przedmioty (WF.08)")
def my_subjects(t: User = Depends(teacher_dep), db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT s.id, s.code, s.name
        FROM teaching_assignments ta JOIN subjects s ON s.id = ta.subject_id
        WHERE ta.teacher_id = :tid ORDER BY s.name"""), {"tid": t.id}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/subjects/{subject_id}/students", summary="Studenci zapisani na przedmiot")
def subject_students(subject_id: int, t: User = Depends(teacher_dep),
                     db: Session = Depends(get_db)):
    """enrollment_id potrzebne do wystawienia oceny"""
    ensure_teaches(db, t.id, subject_id)
    rows = db.execute(text("""
        SELECT e.id AS enrollment_id, u.id AS student_id, u.first_name, u.last_name, u.album_number
        FROM enrollments e JOIN users u ON u.id = e.student_id
        WHERE e.subject_id = :sid ORDER BY u.last_name, u.first_name"""),
        {"sid": subject_id}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/subjects/{subject_id}/categories", summary="Kategorie ocen z wagami na przedmiocie")
def subject_categories(subject_id: int, t: User = Depends(teacher_dep),
                       db: Session = Depends(get_db)):
    """subject_category_id potrzebne do wystawienia oceny"""
    ensure_teaches(db, t.id, subject_id)
    rows = db.execute(text("""
        SELECT sc.id AS subject_category_id, gc.name, sc.weight
        FROM subject_categories sc JOIN grade_categories gc ON gc.id = sc.category_id
        WHERE sc.subject_id = :sid ORDER BY gc.name"""), {"sid": subject_id}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/subjects/{subject_id}/grades", summary="Wszystkie oceny na przedmiocie")
def subject_grades(subject_id: int, t: User = Depends(teacher_dep),
                   db: Session = Depends(get_db)):
    ensure_teaches(db, t.id, subject_id)
    rows = db.execute(text("""
        SELECT g.id, g.enrollment_id, g.subject_category_id,
               u.id AS student_id, u.first_name, u.last_name,
               gc.name AS category, sc.weight, g.value,
               CAST(g.created_at AS date) AS graded_at,
               com.comment_text AS comment
        FROM grades g
        JOIN enrollments e         ON e.id = g.enrollment_id
        JOIN users u               ON u.id = e.student_id
        JOIN subject_categories sc ON sc.id = g.subject_category_id
        JOIN grade_categories gc   ON gc.id = sc.category_id
        LEFT JOIN grade_comments com ON com.grade_id = g.id
        WHERE e.subject_id = :sid
        ORDER BY u.last_name, g.created_at"""), {"sid": subject_id}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/subjects/{subject_id}/averages", summary="Średnie ważone studentów (Z1)")
def subject_averages(subject_id: int, t: User = Depends(teacher_dep),
                     db: Session = Depends(get_db)):
    """null gdy brak ocen"""
    ensure_teaches(db, t.id, subject_id)
    return run(db, Z1_WEIGHTED_AVG, student_id=None, subject_id=subject_id)


@router.get("/subjects/{subject_id}/stats", summary="Statystyki ocen według kategorii (Z2)")
def subject_stats(subject_id: int, t: User = Depends(teacher_dep),
                  db: Session = Depends(get_db)):
    ensure_teaches(db, t.id, subject_id)
    return run(db, Z2_CATEGORY_STATS, subject_id=subject_id)


@router.post("/grades", status_code=201, summary="Wystawienie oceny z komentarzem (TR2)")
def create_grade(body: GradeCreate, t: User = Depends(teacher_dep),
                 db: Session = Depends(get_db)):
    """ocena i komentarz w jednej transakcji"""
    enr = db.get(Enrollment, body.enrollment_id)
    if not enr:
        raise HTTPException(404, "Nie ma takiego zapisu studenta")
    ensure_teaches(db, t.id, enr.subject_id)
    check_category(db, body.subject_category_id, enr.subject_id)

    grade = add_row(db, Grade(enrollment_id=enr.id,
                              subject_category_id=body.subject_category_id,
                              teacher_id=t.id, value=body.value), t.id)
    if body.comment:
        add_row(db, GradeComment(grade_id=grade.id, comment_text=body.comment), t.id)
    db.commit()
    return {"id": grade.id}


@router.put("/grades/{grade_id}", summary="Edycja oceny i komentarza (TR3)")
def update_grade(grade_id: int, body: GradeUpdate, t: User = Depends(teacher_dep),
                 db: Session = Depends(get_db)):
    """zmienia tylko to co przesłane, comment "" usuwa komentarz"""
    if not body.model_fields_set:
        raise HTTPException(400, "Brak danych do zmiany")
    grade, enr = get_grade_checked(db, grade_id, t.id)

    if body.value is not None or body.subject_category_id is not None:
        if body.value is not None:
            grade.value = body.value
        if body.subject_category_id is not None:
            check_category(db, body.subject_category_id, enr.subject_id)
            grade.subject_category_id = body.subject_category_id
        save_change(db, grade, t.id)

    if "comment" in body.model_fields_set:
        com = db.get(GradeComment, grade_id)
        txt = body.comment or ""
        if com and not txt:
            remove_row(db, com, t.id)
        elif com:
            com.comment_text = txt
            save_change(db, com, t.id)
        elif txt:
            add_row(db, GradeComment(grade_id=grade_id, comment_text=txt), t.id)
    db.commit()
    return {"id": grade_id, "updated": True}


@router.delete("/grades/{grade_id}", summary="Usunięcie oceny razem z komentarzem (TR4)")
def delete_grade(grade_id: int, t: User = Depends(teacher_dep),
                 db: Session = Depends(get_db)):
    """stara wartość zostaje w audit_log"""
    grade, _ = get_grade_checked(db, grade_id, t.id)
    com = db.get(GradeComment, grade_id)
    if com:
        remove_row(db, com, t.id)
    remove_row(db, grade, t.id)
    db.commit()
    return {"id": grade_id, "deleted": True}
