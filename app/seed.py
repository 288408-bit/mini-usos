# dane testowe, odpalać z głównego folderu: python -m app.seed
from decimal import Decimal

from pwdlib import PasswordHash

from .database import SessionLocal
from .db_setup import init_db
from .models import (
    Enrollment, Grade, GradeCategory, GradeComment, Role, Subject,
    SubjectCategory, TeachingAssignment, User,
)

ph = PasswordHash.recommended()


def seed():
    init_db()
    db = SessionLocal()
    try:
        if db.query(Role).first():
            print("Baza jest już wypełniona, pomijam.")
            return

        admin_r, teacher_r, student_r = Role(name="admin"), Role(name="teacher"), Role(name="student")
        db.add_all([admin_r, teacher_r, student_r])
        db.flush()

        pw = ph.hash("haslo123")  # to samo hasło dla wszystkich

        def user(email, first, last, role, album=None):
            return User(email=email, password_hash=pw, first_name=first, last_name=last,
                        role_id=role.id, album_number=album)

        admin = user("admin@pwr.pl", "Admin", "Systemu", admin_r)
        jan = user("jan.kowalski@pwr.pl", "Jan", "Kowalski", teacher_r)
        ewa = user("ewa.zielinska@pwr.pl", "Ewa", "Zielińska", teacher_r)
        anna = user("anna.nowak@student.pwr.pl", "Anna", "Nowak", student_r, "287001")
        piotr = user("piotr.wisniewski@student.pwr.pl", "Piotr", "Wiśniewski", student_r, "287002")
        kasia = user("katarzyna.wojcik@student.pwr.pl", "Katarzyna", "Wójcik", student_r, "287003")
        db.add_all([admin, jan, ewa, anna, piotr, kasia])
        db.flush()

        # Jan prowadzi BD, Ewa PO
        bd = Subject(code="BD", name="Bazy Danych")
        po = Subject(code="PO", name="Programowanie obiektowe")
        db.add_all([bd, po])
        db.flush()
        db.add_all([TeachingAssignment(subject_id=bd.id, teacher_id=jan.id),
                     TeachingAssignment(subject_id=po.id, teacher_id=ewa.id)])

        # Anna i Piotr na BD, Anna i Kasia na PO
        e_anna_bd = Enrollment(subject_id=bd.id, student_id=anna.id)
        e_piotr_bd = Enrollment(subject_id=bd.id, student_id=piotr.id)
        e_anna_po = Enrollment(subject_id=po.id, student_id=anna.id)
        e_kasia_po = Enrollment(subject_id=po.id, student_id=kasia.id)
        db.add_all([e_anna_bd, e_piotr_bd, e_anna_po, e_kasia_po])

        # kategorie
        exam = GradeCategory(name="Egzamin", default_weight=Decimal("3"))
        project = GradeCategory(name="Projekt", default_weight=Decimal("2"))
        quiz = GradeCategory(name="Kartkówka", default_weight=Decimal("1"))
        lab = GradeCategory(name="Laboratorium", default_weight=Decimal("2"))
        db.add_all([exam, project, quiz, lab])
        db.flush()

        # kategorie na przedmiotach
        bd_exam = SubjectCategory(subject_id=bd.id, category_id=exam.id, weight=Decimal("3"))
        bd_proj = SubjectCategory(subject_id=bd.id, category_id=project.id, weight=Decimal("2"))
        bd_quiz = SubjectCategory(subject_id=bd.id, category_id=quiz.id, weight=Decimal("1"))
        po_exam = SubjectCategory(subject_id=po.id, category_id=exam.id, weight=Decimal("2"))
        po_lab = SubjectCategory(subject_id=po.id, category_id=lab.id, weight=Decimal("2"))
        db.add_all([bd_exam, bd_proj, bd_quiz, po_exam, po_lab])
        db.flush()

        def grade(enr, cat, teacher, value):
            return Grade(enrollment_id=enr.id, subject_category_id=cat.id,
                         teacher_id=teacher.id, value=Decimal(value))

        g_anna_proj = grade(e_anna_bd, bd_proj, jan, "4.0")
        g_piotr_exam = grade(e_piotr_bd, bd_exam, jan, "3.5")
        g_kasia_lab = grade(e_kasia_po, po_lab, ewa, "3.0")
        db.add_all([
            grade(e_anna_bd, bd_exam, jan, "5.0"), g_anna_proj,
            grade(e_anna_bd, bd_quiz, jan, "3.0"),
            g_piotr_exam, grade(e_piotr_bd, bd_proj, jan, "4.5"),
            grade(e_anna_po, po_lab, ewa, "4.5"), grade(e_anna_po, po_exam, ewa, "4.0"),
            g_kasia_lab,
        ])
        db.flush()

        db.add_all([
            GradeComment(grade_id=g_anna_proj.id, comment_text="Dobry projekt, brakuje testów."),
            GradeComment(grade_id=g_piotr_exam.id, comment_text="Zadanie 3 do poprawy."),
            GradeComment(grade_id=g_kasia_lab.id, comment_text="Spóźnione oddanie sprawozdania."),
        ])

        db.commit()
        print("Gotowe: baza wypełniona danymi testowymi.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
