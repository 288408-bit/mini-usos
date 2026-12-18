# zapytania Z1-Z3 z etapu 2
# parametr None = bez filtra
from sqlalchemy import text

# Z1 średnia ważona studenta z przedmiotu
Z1_WEIGHTED_AVG = text("""
    SELECT u.id AS student_id, u.first_name, u.last_name, u.album_number,
           s.id AS subject_id, s.code, s.name AS subject,
           COUNT(g.id) AS grades_count,
           ROUND(SUM(g.value * sc.weight) / SUM(sc.weight), 2) AS weighted_avg
    FROM enrollments e
    JOIN users u                    ON u.id = e.student_id
    JOIN subjects s                 ON s.id = e.subject_id
    LEFT JOIN grades g              ON g.enrollment_id = e.id
    LEFT JOIN subject_categories sc ON sc.id = g.subject_category_id
    WHERE (CAST(:student_id AS integer) IS NULL OR e.student_id = :student_id)
      AND (CAST(:subject_id AS integer) IS NULL OR e.subject_id = :subject_id)
    GROUP BY u.id, u.first_name, u.last_name, u.album_number, s.id, s.code, s.name
    ORDER BY s.code, u.last_name, u.first_name
""")

# Z2 statystyki ocen w kategoriach
Z2_CATEGORY_STATS = text("""
    SELECT s.id AS subject_id, s.code, gc.name AS category, sc.weight,
           COUNT(g.id)            AS grades_count,
           ROUND(AVG(g.value), 2) AS avg_value,
           MIN(g.value)           AS min_value,
           MAX(g.value)           AS max_value
    FROM subject_categories sc
    JOIN subjects s          ON s.id = sc.subject_id
    JOIN grade_categories gc ON gc.id = sc.category_id
    JOIN grades g            ON g.subject_category_id = sc.id
    WHERE (CAST(:subject_id AS integer) IS NULL OR s.id = :subject_id)
    GROUP BY s.id, s.code, gc.name, sc.weight
    HAVING COUNT(g.id) > 0
    ORDER BY s.code, avg_value DESC
""")

# Z3 oceny studenta z komentarzami
Z3_STUDENT_GRADES = text("""
    SELECT g.id, e.subject_id, s.name AS subject, gc.name AS category, sc.weight,
           g.value, CAST(g.created_at AS date) AS graded_at,
           t.first_name || ' ' || t.last_name AS teacher,
           com.comment_text AS feedback
    FROM grades g
    JOIN enrollments e           ON e.id = g.enrollment_id
    JOIN subjects s              ON s.id = e.subject_id
    JOIN subject_categories sc   ON sc.id = g.subject_category_id
    JOIN grade_categories gc     ON gc.id = sc.category_id
    JOIN users t                 ON t.id = g.teacher_id
    LEFT JOIN grade_comments com ON com.grade_id = g.id
    WHERE e.student_id = :student_id
    ORDER BY s.name, g.created_at DESC
""")


def run(db, query, **params) -> list[dict]:
    return [dict(r) for r in db.execute(query, params).mappings().all()]
