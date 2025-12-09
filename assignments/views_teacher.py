# assignments/views_teacher.py
from django.contrib.auth.decorators import login_required
from django.db import connection, transaction
from django.http import JsonResponse, HttpResponseBadRequest
from django.views.decorators.http import require_GET, require_POST
import json


def _dictfetchall(cur):
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def _get_teacher_id(user_id):
    with connection.cursor() as cur:
        cur.execute("SELECT id FROM teachers WHERE user_id = %s LIMIT 1", [user_id])
        row = cur.fetchone()
    return row[0] if row else None


# ---------- 1) Class–Subject pairs for this teacher ----------

@login_required
@require_GET
def api_teacher_grade_pairs(request):
    """
    Returns class–subject combos that this teacher teaches.

    {
      "pairs": [
        {
          "school_class_id": 1,
          "school_class_code": "11",
          "subject_id": 3,
          "subject_name": "Physics"
        },
        ...
      ]
    }
    """
    teacher_id = _get_teacher_id(request.user.id)
    if not teacher_id:
        return JsonResponse({"detail": "No teacher profile."}, status=404)

    with connection.cursor() as cur:
        cur.execute("""
            SELECT DISTINCT
              ta.school_class_id,
              sc.code AS school_class_code,
              ta.subject_id,
              s.name AS subject_name
            FROM teaching_assignments ta
            JOIN school_classes sc ON sc.id = ta.school_class_id
            JOIN subjects       s  ON s.id = ta.subject_id
            WHERE ta.teacher_id = %s
            ORDER BY sc.code, s.name
        """, [teacher_id])
        pairs = _dictfetchall(cur)

    return JsonResponse({"pairs": pairs})
    

# ---------- 2) Assignments for a given class+subject ----------

@login_required
@require_GET
def api_teacher_grade_assignments(request):
    """
    GET ?class_id=&subject_id=

    [
      {
        "id": 1,
        "title": "Assignment — Electric Charges and Fields",
        "submitted_count": 7,
        "graded_count": 3
      },
      ...
    ]
    """
    teacher_id = _get_teacher_id(request.user.id)
    if not teacher_id:
        return JsonResponse({"detail": "No teacher profile."}, status=404)

    class_id = request.GET.get("class_id")
    subject_id = request.GET.get("subject_id")
    if not class_id or not subject_id:
        return JsonResponse({"detail": "class_id and subject_id required"}, status=400)

    with connection.cursor() as cur:
        # Check that this teacher actually teaches this combo
        cur.execute("""
            SELECT 1
            FROM teaching_assignments
            WHERE teacher_id = %s
              AND school_class_id = %s
              AND subject_id = %s
            LIMIT 1
        """, [teacher_id, class_id, subject_id])
        if not cur.fetchone():
            return JsonResponse({"detail": "Not authorized for this class/subject."}, status=403)

        cur.execute("""
            SELECT
              a.id,
              a.title,
              COALESCE(SUM(CASE WHEN asub.status = 'submitted' THEN 1 ELSE 0 END), 0) AS submitted_count,
              COALESCE(SUM(CASE WHEN asub.status = 'graded'    THEN 1 ELSE 0 END), 0) AS graded_count
            FROM assignments a
            LEFT JOIN assignment_submissions asub ON asub.assignment_id = a.id
            WHERE a.school_class_id = %s
              AND a.subject_id      = %s
            GROUP BY a.id, a.title
            ORDER BY a.created_at DESC
        """, [class_id, subject_id])
        rows = _dictfetchall(cur)

    return JsonResponse(rows, safe=False)


# ---------- 3) Submissions for an assignment ----------

@login_required
@require_GET
def api_teacher_assignment_submissions(request, assignment_id: int):
    """
    List students who have submitted/graded this assignment for this teacher.

    [
      {
        "submission_id": 10,
        "student_id": 3,
        "student_name": "Arjun Reddy",
        "status": "submitted",
        "total_score": 18.0
      },
      ...
    ]
    """
    teacher_id = _get_teacher_id(request.user.id)
    if not teacher_id:
        return JsonResponse({"detail": "No teacher profile."}, status=404)

    with connection.cursor() as cur:
        # Authorize teacher for this assignment
        cur.execute("""
            SELECT 1
            FROM assignments a
            JOIN teaching_assignments ta
              ON ta.school_class_id = a.school_class_id
             AND ta.subject_id      = a.subject_id
            WHERE a.id = %s AND ta.teacher_id = %s
            LIMIT 1
        """, [assignment_id, teacher_id])
        if not cur.fetchone():
            return JsonResponse({"detail": "Not authorized for this assignment."}, status=403)

        cur.execute("""
            SELECT
              asub.id AS submission_id,
              asub.student_id,
              COALESCE(
                NULLIF(TRIM(CONCAT(au.first_name, ' ', au.last_name)), ''),
                au.username,
                CONCAT('Student ', st.id)
              ) AS student_name,
              asub.status,
              asub.total_score
            FROM assignment_submissions asub
            JOIN students st ON st.id = asub.student_id
            LEFT JOIN auth_user au ON au.id = st.user_id
            WHERE asub.assignment_id = %s
              AND asub.status IN ('submitted','graded')
            ORDER BY student_name
        """, [assignment_id])
        rows = _dictfetchall(cur)

    return JsonResponse(rows, safe=False)


# ---------- 4) Detail for a single submission ----------

@login_required
@require_GET
def api_teacher_submission_detail(request, submission_id: int):
    """
    Full view for grading one student's submission.

    {
      "submission": {...},
      "answers": [
        {
          "answer_id": 1,
          "question_id": 5,
          "sort_order": 1,
          "question_text": "...",
          "max_points": 5,
          "file_path": "submissions/file.png",
          "extracted_text": "...",
          "feedback": "LLM feedback or teacher-edited",
          "score": 4
        },
        ...
      ]
    }
    """
    teacher_id = _get_teacher_id(request.user.id)
    if not teacher_id:
        return JsonResponse({"detail": "No teacher profile."}, status=404)

    with connection.cursor() as cur:
        # Submission + assignment + student metadata, with teacher auth check
        cur.execute("""
            SELECT
              asub.id AS submission_id,
              asub.status,
              asub.total_score,
              a.id   AS assignment_id,
              a.title,
              sc.code AS school_class_code,
              s.name  AS subject_name,
              asub.student_id,
              COALESCE(
                NULLIF(TRIM(CONCAT(au.first_name, ' ', au.last_name)), ''),
                au.username,
                CONCAT('Student ', st.id)
              ) AS student_name
            FROM assignment_submissions asub
            JOIN assignments a ON a.id = asub.assignment_id
            JOIN school_classes sc ON sc.id = a.school_class_id
            JOIN subjects s ON s.id = a.subject_id
            JOIN students st ON st.id = asub.student_id
            LEFT JOIN auth_user au ON au.id = st.user_id
            JOIN teaching_assignments ta
              ON ta.school_class_id = a.school_class_id
             AND ta.subject_id      = a.subject_id
            WHERE asub.id = %s
              AND ta.teacher_id = %s
            LIMIT 1
        """, [submission_id, teacher_id])
        meta = cur.fetchone()
        if not meta:
            return JsonResponse({"detail": "Not found or not authorized."}, status=404)

        cols = [c[0] for c in cur.description]
        submission = dict(zip(cols, meta))

        # Answers + questions
        cur.execute("""
            SELECT
              ans.id   AS answer_id,
              q.id     AS question_id,
              q.sort_order,
              q.question_text,
              q.max_points,
              ans.file_path,
              ans.extracted_text,
              ans.feedback,
              ans.score
            FROM assignment_answers ans
            JOIN assignment_questions q ON q.id = ans.question_id
            WHERE ans.submission_id = %s
            ORDER BY q.sort_order
        """, [submission_id])
        answers = _dictfetchall(cur)

    return JsonResponse({
        "submission": submission,
        "answers": answers,
    })
    

# ---------- 5) Update feedback/score for one answer ----------

@login_required
@require_POST
@transaction.atomic
def api_teacher_save_answer_feedback(request, answer_id: int):
    """
    Body JSON: { "feedback": "text", "score": 4 }
    Overwrites feedback/score for this answer.
    """
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        return HttpResponseBadRequest("Invalid JSON")

    feedback = payload.get("feedback", "")
    score = payload.get("score")
    if score == "":
        score = None

    teacher_id = _get_teacher_id(request.user.id)
    if not teacher_id:
        return JsonResponse({"detail": "No teacher profile."}, status=404)

    with connection.cursor() as cur:
        # Authorize: teacher must own the assignment behind this answer
        cur.execute("""
            SELECT
              ans.id,
              asub.assignment_id
            FROM assignment_answers ans
            JOIN assignment_submissions asub ON asub.id = ans.submission_id
            JOIN assignments a ON a.id = asub.assignment_id
            JOIN teaching_assignments ta
              ON ta.school_class_id = a.school_class_id
             AND ta.subject_id      = a.subject_id
            WHERE ans.id = %s
              AND ta.teacher_id = %s
            LIMIT 1
        """, [answer_id, teacher_id])
        row = cur.fetchone()
        if not row:
            return JsonResponse({"detail": "Not found or not authorized."}, status=404)

        cur.execute("""
            UPDATE assignment_answers
            SET feedback = %s,
                score    = %s
            WHERE id = %s
        """, [feedback, score, answer_id])

    return JsonResponse({"ok": True})
    

# ---------- 6) Finalize grading for a submission ----------

@login_required
@require_POST
@transaction.atomic
def api_teacher_finalize_submission(request, submission_id: int):
    """
    Marks submission as 'graded' and stores total_score as sum of scores.
    """
    teacher_id = _get_teacher_id(request.user.id)
    if not teacher_id:
        return JsonResponse({"detail": "No teacher profile."}, status=404)

    with connection.cursor() as cur:
        # Check auth + get assignment
        cur.execute("""
            SELECT asub.id, asub.assignment_id
            FROM assignment_submissions asub
            JOIN assignments a ON a.id = asub.assignment_id
            JOIN teaching_assignments ta
              ON ta.school_class_id = a.school_class_id
             AND ta.subject_id      = a.subject_id
            WHERE asub.id = %s
              AND ta.teacher_id = %s
            LIMIT 1
        """, [submission_id, teacher_id])
        row = cur.fetchone()
        if not row:
            return JsonResponse({"detail": "Not found or not authorized."}, status=404)

        # Compute total score
        cur.execute("""
            SELECT COALESCE(SUM(score), 0)
            FROM assignment_answers
            WHERE submission_id = %s
        """, [submission_id])
        total_score = cur.fetchone()[0] or 0

        # Update submission
        cur.execute("""
            UPDATE assignment_submissions
            SET status = 'graded',
                total_score = %s
            WHERE id = %s
        """, [total_score, submission_id])

    # TODO: here you can create a notification to the student if you have such a table

    return JsonResponse({"ok": True, "total_score": total_score})
