-- zwraca rolę usera
CREATE OR REPLACE FUNCTION user_role(p_user_id integer) RETURNS varchar AS $$
    SELECT r.name
    FROM users u JOIN roles r ON r.id = u.role_id
    WHERE u.id = p_user_id;
$$ LANGUAGE sql STABLE;

-- imię i nazwisko do komunikatów
CREATE OR REPLACE FUNCTION user_name(p_user_id integer) RETURNS varchar AS $$
    SELECT first_name || ' ' || last_name FROM users WHERE id = p_user_id;
$$ LANGUAGE sql STABLE;


-- prowadzący musi być nauczycielem
CREATE OR REPLACE FUNCTION check_teaching_assignment() RETURNS trigger AS $$
BEGIN
    IF user_role(NEW.teacher_id) IS DISTINCT FROM 'teacher' THEN
        RAISE EXCEPTION '% nie jest nauczycielem', user_name(NEW.teacher_id)
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_check_teaching_assignment ON teaching_assignments;
CREATE TRIGGER trg_check_teaching_assignment
    BEFORE INSERT OR UPDATE ON teaching_assignments
    FOR EACH ROW EXECUTE FUNCTION check_teaching_assignment();


-- zapisać można tylko studenta
CREATE OR REPLACE FUNCTION check_enrollment() RETURNS trigger AS $$
BEGIN
    IF user_role(NEW.student_id) IS DISTINCT FROM 'student' THEN
        RAISE EXCEPTION '% nie jest studentem', user_name(NEW.student_id)
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_check_enrollment ON enrollments;
CREATE TRIGGER trg_check_enrollment
    BEFORE INSERT OR UPDATE ON enrollments
    FOR EACH ROW EXECUTE FUNCTION check_enrollment();


-- nauczyciel ocenia tylko swój przedmiot, kategoria z tego samego przedmiotu
CREATE OR REPLACE FUNCTION check_grade() RETURNS trigger AS $$
DECLARE
    v_enrollment_subject integer;   -- przedmiot zapisu
    v_category_subject   integer;   -- przedmiot kategorii
BEGIN
    SELECT subject_id INTO v_enrollment_subject
    FROM enrollments WHERE id = NEW.enrollment_id;

    SELECT subject_id INTO v_category_subject
    FROM subject_categories WHERE id = NEW.subject_category_id;

    IF NOT EXISTS (SELECT 1 FROM teaching_assignments
                   WHERE teacher_id = NEW.teacher_id
                     AND subject_id = v_enrollment_subject) THEN
        RAISE EXCEPTION '% nie prowadzi przedmiotu %', user_name(NEW.teacher_id),
                        (SELECT code FROM subjects WHERE id = v_enrollment_subject)
            USING ERRCODE = 'check_violation';
    END IF;

    IF v_category_subject IS DISTINCT FROM v_enrollment_subject THEN
        RAISE EXCEPTION 'Kategoria oceny jest z innego przedmiotu niż zapis studenta'
            USING ERRCODE = 'check_violation';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_check_grade ON grades;
CREATE TRIGGER trg_check_grade
    BEFORE INSERT OR UPDATE OF enrollment_id, subject_category_id, teacher_id ON grades
    FOR EACH ROW EXECUTE FUNCTION check_grade();
