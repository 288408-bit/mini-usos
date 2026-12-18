-- demo bazy w psql, najpierw python -m app.seed
-- docker exec -i usos-pg psql -U postgres -d mini_usos < db/04_demo.sql

\set QUIET on
\set VERBOSITY terse
\pset footer off


\echo
\echo 'Z1. Srednia wazona kazdego studenta z kazdego przedmiotu'
\echo
SELECT u.first_name || ' ' || u.last_name AS student,
       s.code AS przedmiot,
       COUNT(g.id) AS ile_ocen,
       ROUND(SUM(g.value * sc.weight) / SUM(sc.weight), 2) AS srednia
FROM enrollments e
JOIN users u                    ON u.id = e.student_id
JOIN subjects s                 ON s.id = e.subject_id
LEFT JOIN grades g              ON g.enrollment_id = e.id
LEFT JOIN subject_categories sc ON sc.id = g.subject_category_id
GROUP BY u.id, u.first_name, u.last_name, s.code
ORDER BY s.code, student;


\echo
\echo 'Z2. Statystyki ocen w kategoriach'
\echo
SELECT s.code AS przedmiot, gc.name AS kategoria, sc.weight AS waga,
       COUNT(g.id) AS ile_ocen,
       ROUND(AVG(g.value), 2) AS srednia,
       MIN(g.value) AS min,
       MAX(g.value) AS max
FROM subject_categories sc
JOIN subjects s          ON s.id = sc.subject_id
JOIN grade_categories gc ON gc.id = sc.category_id
JOIN grades g            ON g.subject_category_id = sc.id
GROUP BY s.code, gc.name, sc.weight
HAVING COUNT(g.id) > 0
ORDER BY s.code, srednia DESC;


\echo
\echo 'Z3. Oceny Anny Nowak razem z komentarzami'
\echo
SELECT s.code AS przedmiot, gc.name AS kategoria, sc.weight AS waga, g.value AS ocena,
       t.first_name || ' ' || t.last_name AS wystawil,
       COALESCE(com.comment_text, '') AS komentarz
FROM grades g
JOIN enrollments e           ON e.id = g.enrollment_id
JOIN subjects s              ON s.id = e.subject_id
JOIN subject_categories sc   ON sc.id = g.subject_category_id
JOIN grade_categories gc     ON gc.id = sc.category_id
JOIN users t                 ON t.id = g.teacher_id
LEFT JOIN grade_comments com ON com.grade_id = g.id
WHERE e.student_id = (SELECT id FROM users WHERE email = 'anna.nowak@student.pwr.pl')
ORDER BY s.code, g.created_at DESC;


-- testy
\echo
\echo 'Test 1. Ocena 6.0 (dozwolone 2.0 - 5.0), powinien byc blad CHECK:'
BEGIN;
UPDATE grades SET value = 6.0 WHERE id = 1;
ROLLBACK;

\echo
\echo 'Test 2. Jan Kowalski wystawia ocene z PO, ktorego nie prowadzi:'
BEGIN;
INSERT INTO grades (enrollment_id, subject_category_id, teacher_id, value, created_at, updated_at)
SELECT e.id, sc.id, (SELECT id FROM users WHERE email = 'jan.kowalski@pwr.pl'), 4.0, now(), now()
FROM enrollments e
JOIN subject_categories sc ON sc.subject_id = e.subject_id
WHERE e.subject_id = (SELECT id FROM subjects WHERE code = 'PO')
LIMIT 1;
ROLLBACK;

\echo
\echo 'Test 3. Ocena z BD w kategorii, ktora nalezy do PO:'
BEGIN;
INSERT INTO grades (enrollment_id, subject_category_id, teacher_id, value, created_at, updated_at)
SELECT e.id,
       (SELECT id FROM subject_categories
        WHERE subject_id = (SELECT id FROM subjects WHERE code = 'PO') LIMIT 1),
       (SELECT id FROM users WHERE email = 'jan.kowalski@pwr.pl'), 4.0, now(), now()
FROM enrollments e
WHERE e.subject_id = (SELECT id FROM subjects WHERE code = 'BD')
LIMIT 1;
ROLLBACK;

\echo
\echo 'Test 4. Zapisanie nauczycielki Ewy Zielinskiej na przedmiot jako studentki:'
BEGIN;
INSERT INTO enrollments (subject_id, student_id, created_at, updated_at)
VALUES ((SELECT id FROM subjects WHERE code = 'BD'),
        (SELECT id FROM users WHERE email = 'ewa.zielinska@pwr.pl'), now(), now());
ROLLBACK;


\echo
\echo 'Test 5. Admin zmienia ocene 5.0 na 2.0 bezposrednio w bazie.'
\echo 'Trigger sam dopisuje to do audit_log:'
\echo
SELECT id AS admin_id FROM users WHERE email = 'admin@pwr.pl' \gset
BEGIN;
SET LOCAL app.user_id = :'admin_id';
UPDATE grades SET value = 2.0 WHERE id = 1;

SELECT l.table_name AS tabela, l.record_id AS id_oceny, l.action AS operacja,
       l.old_values ->> 'value' AS bylo, l.new_values ->> 'value' AS jest,
       u.email AS kto
FROM audit_log l LEFT JOIN users u ON u.id = l.changed_by
ORDER BY l.id DESC
LIMIT 1;
ROLLBACK;


\echo
\echo 'Indeksy, ktore dodalismy:'
\echo
SELECT tablename AS tabela, indexname AS indeks
FROM pg_indexes
WHERE schemaname = 'public' AND indexname LIKE 'ix_%'
ORDER BY tablename;

\echo
\echo 'Plan zapytania o oceny jednego zapisu (powinien uzyc ix_grades_enrollment_id):'
\echo
SET enable_seqscan = off;
EXPLAIN SELECT * FROM grades WHERE enrollment_id = 1;
RESET enable_seqscan;
