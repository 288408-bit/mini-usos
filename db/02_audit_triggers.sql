-- jeden trigger dla wszystkich tabel, zapisuje zmiany do audit_log

CREATE OR REPLACE FUNCTION audit_trigger() RETURNS trigger AS $$
DECLARE
    old_row jsonb;
    new_row jsonb;
    row_id  integer;
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        old_row := to_jsonb(OLD) - 'password_hash';   -- hasła nie zapisujemy
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        new_row := to_jsonb(NEW) - 'password_hash';
    END IF;

    -- w grade_comments klucz to grade_id
    row_id := COALESCE(new_row ->> 'id', new_row ->> 'grade_id',
                       old_row ->> 'id', old_row ->> 'grade_id')::integer;

    INSERT INTO audit_log (table_name, record_id, action, old_values, new_values,
                           changed_by, changed_at)
    VALUES (TG_TABLE_NAME, row_id, left(TG_OP, 1),          -- 'I' / 'U' / 'D'
            old_row::json, new_row::json,
            NULLIF(current_setting('app.user_id', true), '')::integer,
            now());

    RETURN NULL;
END;
$$ LANGUAGE plpgsql;


-- podpinamy trigger do tabel
DO $$
DECLARE
    t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['roles', 'users', 'subjects', 'teaching_assignments',
                             'enrollments', 'grade_categories', 'subject_categories',
                             'grades', 'grade_comments']
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_audit ON %I', t);
        EXECUTE format('CREATE TRIGGER trg_audit
                        AFTER INSERT OR UPDATE OR DELETE ON %I
                        FOR EACH ROW EXECUTE FUNCTION audit_trigger()', t);
    END LOOP;
END;
$$;
