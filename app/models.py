from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Integer,
    JSON, Numeric, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuditMixin:
    # created/updated at/by, są wszędzie oprócz audit_log
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    @declared_attr
    def created_by(cls) -> Mapped[int | None]:
        return mapped_column(ForeignKey("users.id"), nullable=True)

    @declared_attr
    def updated_by(cls) -> Mapped[int | None]:
        return mapped_column(ForeignKey("users.id"), nullable=True)


class Role(AuditMixin, Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)  # admin / teacher / student


class User(AuditMixin, Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False)
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    first_name: Mapped[str] = mapped_column(String(50), nullable=False)
    last_name: Mapped[str] = mapped_column(String(50), nullable=False)
    album_number: Mapped[str | None] = mapped_column(String(10), unique=True, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Subject(AuditMixin, Base):
    __tablename__ = "subjects"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


class TeachingAssignment(AuditMixin, Base):
    __tablename__ = "teaching_assignments"
    __table_args__ = (UniqueConstraint("subject_id", "teacher_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"), nullable=False)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)


class Enrollment(AuditMixin, Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("subject_id", "student_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"), nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)


class GradeCategory(AuditMixin, Base):
    __tablename__ = "grade_categories"
    __table_args__ = (CheckConstraint("default_weight > 0"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    default_weight: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)


class SubjectCategory(AuditMixin, Base):
    __tablename__ = "subject_categories"
    __table_args__ = (
        UniqueConstraint("subject_id", "category_id"),
        CheckConstraint("weight > 0"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"), nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("grade_categories.id"), nullable=False)
    weight: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)


class Grade(AuditMixin, Base):
    __tablename__ = "grades"
    __table_args__ = (CheckConstraint("value >= 2.0 AND value <= 5.0"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"), nullable=False)
    subject_category_id: Mapped[int] = mapped_column(ForeignKey("subject_categories.id"), nullable=False)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(2, 1), nullable=False)


class GradeComment(AuditMixin, Base):
    __tablename__ = "grade_comments"
    grade_id: Mapped[int] = mapped_column(ForeignKey("grades.id"), primary_key=True)
    comment_text: Mapped[str] = mapped_column(Text, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (CheckConstraint("action IN ('I', 'U', 'D')"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)    
    table_name: Mapped[str] = mapped_column(String(50), nullable=False)
    record_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(1), nullable=False)
    old_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    new_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    changed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
