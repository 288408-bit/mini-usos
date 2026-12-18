from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..auth import require_role
from ..database import get_db
from ..models import User
from ..queries import Z1_WEIGHTED_AVG, Z3_STUDENT_GRADES, run

router = APIRouter(prefix="/student", tags=["student"])
student_dep = require_role("student")


@router.get("/subjects", summary="Moje przedmioty (H.2)")
def my_subjects(user: User = Depends(student_dep), db: Session = Depends(get_db)):
    rows = db.execute(text("""
        SELECT s.id, s.code, s.name
        FROM enrollments e JOIN subjects s ON s.id = e.subject_id
        WHERE e.student_id = :sid ORDER BY s.name"""), {"sid": user.id}).mappings().all()
    return [dict(r) for r in rows]


@router.get("/grades", summary="Moje oceny, średnie ważone i komentarze (H.2, H.6)")
def my_grades(user: User = Depends(student_dep), db: Session = Depends(get_db)):
    """weighted_avg = null gdy brak ocen"""
    subjects = run(db, Z1_WEIGHTED_AVG, student_id=user.id, subject_id=None)
    grades = run(db, Z3_STUDENT_GRADES, student_id=user.id)

    by_subject: dict[int, list] = {}
    for g in grades:
        by_subject.setdefault(g["subject_id"], []).append({
            "id": g["id"], "category": g["category"], "weight": g["weight"],
            "value": g["value"], "graded_at": g["graded_at"],
            "teacher": g["teacher"],
            "has_comment": g["feedback"] is not None,
            "feedback": g["feedback"],
        })

    return [{
        "subject_id": s["subject_id"], "code": s["code"], "name": s["subject"],
        "weighted_avg": s["weighted_avg"],
        "grades": by_subject.get(s["subject_id"], []),
    } for s in subjects]
