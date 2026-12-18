-- grades
CREATE INDEX IF NOT EXISTS ix_grades_enrollment_id ON grades (enrollment_id);
CREATE INDEX IF NOT EXISTS ix_grades_subject_category_id ON grades (subject_category_id);
-- panel studenta
CREATE INDEX IF NOT EXISTS ix_enrollments_student_id ON enrollments (student_id);
-- panel nauczyciela
CREATE INDEX IF NOT EXISTS ix_teaching_assignments_teacher_id ON teaching_assignments (teacher_id);
-- historia zmian jednego rekordu w audit_log
CREATE INDEX IF NOT EXISTS ix_audit_log_record ON audit_log (table_name, record_id);
