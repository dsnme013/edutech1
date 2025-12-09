# assignments/views.py
from datetime import datetime
from datetime import date
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.files.storage import FileSystemStorage
from django.db import connection, transaction
from django.http import JsonResponse, Http404
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .services.ocr import extract_text_unified
from .services.llm import get_feedback_for_question

# ---------- Small helpers ----------
def dictfetchall(cur):
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]



def get_student_id_and_class(user_id):
    with connection.cursor() as cur:
        cur.execute("""
            SELECT id, school_class_id
            FROM students
            WHERE user_id = %s
            LIMIT 1
        """, [user_id])
        row = cur.fetchone()
    return (row[0], row[1]) if row else (None, None)

# ---------- Pages ----------
@login_required
def assignments_page(request):
    """Landing page with subject-wise assignment tiles + status."""
    return render(request, "assignments/list.html")

@login_required
def assignment_detail_page(request, assignment_id: int):
    """Single assignment page with questions + upload UI."""
    return render(request, "assignments/detail.html", {"assignment_id": assignment_id})

# ---------- APIs ----------
# @login_required
# @require_GET
# def api_assignments_for_student(request):
#     """
#     Returns a subject-wise list of assignments with dynamic dates and status flags
#     for the logged-in student.
#     """
#     user_id = request.user.id
#     student_id, class_id = get_student_id_and_class(user_id)
#     if not student_id:
#         return JsonResponse({"detail": "Student record not found."}, status=404)

#     with connection.cursor() as cur:
#         # Pull the per-student dynamic view, grouped by subject/chapter
#         cur.execute("""
#             SELECT
#               sas.assignment_id,
#               sas.subject_id,
#               subj.name AS subject_name,
#               ch.name   AS chapter_name,
#               sas.title,
#               sas.effective_unlock_date AS unlock_date,
#               sas.effective_due_date    AS due_date,
#               sas.is_unlocked,
#               sas.is_open,
#               sas.is_submitted,
#               COALESCE(asub.id, 0)      AS submission_id,
#               COALESCE(asub.status, 'none') AS submission_status
#             FROM student_assignments_status sas
#             JOIN subjects subj ON subj.id = sas.subject_id
#             JOIN chapters ch   ON ch.id = sas.chapter_id
#             LEFT JOIN assignment_submissions asub
#                    ON asub.assignment_id = sas.assignment_id AND asub.student_id = sas.student_id
#             WHERE sas.student_id = %s
#             ORDER BY unlock_date NULLS LAST, due_date NULLS LAST, sas.assignment_id DESC
#         """, [student_id])
#         rows = dictfetchall(cur)

#         # include question count
#         assignment_ids = [r["assignment_id"] for r in rows]
#         qcounts = {}
#         if assignment_ids:
#             cur.execute("""
#                 SELECT assignment_id, COUNT(*) AS cnt
#                 FROM assignment_questions
#                 WHERE assignment_id = ANY(%s)
#                 GROUP BY assignment_id
#             """, [assignment_ids])
#             for rec in dictfetchall(cur):
#                 qcounts[rec["assignment_id"]] = int(rec["cnt"])

#     for r in rows:
#         r["questions_count"] = qcounts.get(r["assignment_id"], 0)
#     return JsonResponse({"assignments": rows}, status=200)



# @login_required
# @require_GET
# def api_assignment_detail(request, assignment_id: int):
#     """
#     Returns:
#     - metadata (title, subject, chapter, effective dates, status flags for this student)
#     - questions
#     - if submitted: previous answers (file path omitted here for privacy), feedback, extracted_text
#     """
#     user_id = request.user.id
#     student_id, class_id = get_student_id_and_class(user_id)
#     if not student_id:
#         return JsonResponse({"detail": "Student record not found."}, status=404)

#     with connection.cursor() as cur:
#         # Pull assignment meta with dynamic dates for this student's class
#         cur.execute("""
#             SELECT
#               awd.id AS assignment_id,
#               awd.title,
#               awd.subject_id,
#               subj.name AS subject_name,
#               awd.chapter_id,
#               ch.name   AS chapter_name,
#               awd.effective_unlock_date AS unlock_date,
#               awd.effective_due_date    AS due_date
#             FROM assignments_with_dates awd
#             JOIN subjects subj ON subj.id = awd.subject_id
#             JOIN chapters ch   ON ch.id = awd.chapter_id
#             WHERE awd.id = %s
#             LIMIT 1
#         """, [assignment_id])
#         meta = dictfetchall(cur)
#         if not meta:
#             return JsonResponse({"detail": "Assignment not found."}, status=404)
#         meta = meta[0]

#         # Status row for the student
#         cur.execute("""
#             SELECT
#               sas.is_unlocked, sas.is_open, sas.is_submitted,
#               COALESCE(asub.id, 0) AS submission_id,
#               asub.status AS submission_status,
#               asub.submitted_at
#             FROM student_assignments_status sas
#             LEFT JOIN assignment_submissions asub
#               ON asub.assignment_id = sas.assignment_id AND asub.student_id = sas.student_id
#             WHERE sas.assignment_id = %s AND sas.student_id = %s
#             LIMIT 1
#         """, [assignment_id, student_id])
#         srow = dictfetchall(cur)
#         status = srow[0] if srow else {
#             "is_unlocked": False, "is_open": False, "is_submitted": False,
#             "submission_id": 0, "submission_status": "none", "submitted_at": None
#         }

#         # Questions
#         cur.execute("""
#             SELECT id, sort_order, question_text, max_points
#             FROM assignment_questions
#             WHERE assignment_id = %s
#             ORDER BY sort_order ASC, id ASC
#         """, [assignment_id])
#         questions = dictfetchall(cur)

#         # Previous answers if any
#         prev_answers = []
#         if status["submission_id"]:
#             cur.execute("""
#                 SELECT aa.question_id, aa.extracted_text, aa.feedback, aa.is_correct, aa.score, aa.created_at
#                 FROM assignment_answers aa
#                 WHERE aa.submission_id = %s
#                 ORDER BY aa.question_id
#             """, [status["submission_id"]])
#             prev_answers = dictfetchall(cur)

#     return JsonResponse({
#         "meta": meta,
#         "status": status,
#         "questions": questions,
#         "previous_answers": prev_answers,
#     }, status=200)




@login_required
@require_GET
def api_assignments_for_student(request):
    """
    Returns the list of assignments for the current student's class
    with dynamic dates and status flags.
    """
    user_id = request.user.id
    with connection.cursor() as cur:
        # Resolve student + class
        cur.execute("""
            SELECT s.id, s.school_class_id, sc.code AS class_code
            FROM students s
            JOIN school_classes sc ON sc.id = s.school_class_id
            WHERE s.user_id = %s
            LIMIT 1
        """, [user_id])
        row = cur.fetchone()
        if not row:
            return JsonResponse({"detail": "Student record not found."}, status=404)
        student_id, school_class_id, class_code = row

        # Pull assignments with dynamic dates (from the view), names, and per-student submission info
        cur.execute("""
            SELECT
              a.id                           AS assignment_id,
              a.title                        AS title,
              sc.code                        AS school_class_code,
              subj.name                      AS subject_name,
              chap.name                      AS chapter_name,

              awd.effective_unlock_date      AS effective_unlock_date,
              awd.effective_due_date         AS effective_due_date,

              -- flags
              (CURRENT_DATE >= awd.effective_unlock_date) AS is_unlocked,
              (CURRENT_DATE >= awd.effective_unlock_date
               AND CURRENT_DATE <= awd.effective_due_date) AS is_open,
              (asub.id IS NOT NULL AND asub.status IN ('submitted','graded')) AS is_submitted,
              asub.status                    AS submission_status,
              asub.submitted_at              AS submitted_at,
              asub.total_score               AS total_score

            FROM assignments a
            JOIN assignments_with_dates awd ON awd.id = a.id
            JOIN subjects   subj            ON subj.id = a.subject_id
            JOIN chapters   chap            ON chap.id = a.chapter_id
            JOIN school_classes sc          ON sc.id   = a.school_class_id
            LEFT JOIN assignment_submissions asub
              ON asub.assignment_id = a.id
             AND asub.student_id    = %s

            WHERE a.school_class_id = %s
            ORDER BY awd.effective_unlock_date DESC NULLS LAST, a.id DESC
        """, [student_id, school_class_id])

        items = dictfetchall(cur)

    # JsonResponse uses DjangoJSONEncoder, dates -> "YYYY-MM-DD"
    return JsonResponse(items, safe=False, status=200)








@login_required
def api_assignment_detail(request, assignment_id: int):
    """
    Returns JSON:

    {
      "assignment": {
        "id": ...,
        "title": ...,
        "school_class_code": ...,
        "subject_name": ...,
        "chapter_name": ...,
        "effective_unlock_date": null,
        "effective_due_date": null,
        "is_unlocked": true/false,
        "is_open": true/false,
        "is_submitted": true/false,
        "submitted_at": "2025-11-28T..." | null
      },
      "questions": [
        {
          "id": ...,
          "sort_order": ...,
          "question_text": ...,
          "max_points": ...,
          "answer": {
            "id": ...,
            "file_path": "...",
            "extracted_text": "...",
            "feedback": "...",
            "score": ...
          } | null
        },
        ...
      ]
    }

    This matches the shape used by detail.js.
    """
    user_id = request.user.id
    student_id, class_id = get_student_id_and_class(user_id)
    if not student_id:
        return JsonResponse({"detail": "Student record not found."}, status=404)

    # ---------- 1) Load assignment + submission info ----------
    with connection.cursor() as cur:
        cur.execute("""
            SELECT
                a.id,
                a.title,
                sc.code        AS school_class_code,
                subj.name      AS subject_name,
                ch.name        AS chapter_name,
                COALESCE(sub.status, 'not_started') AS submission_status,
                sub.submitted_at
            FROM assignments a
            JOIN school_classes sc ON sc.id = a.school_class_id
            JOIN subjects      subj ON subj.id = a.subject_id
            LEFT JOIN chapters ch   ON ch.id = a.chapter_id
            LEFT JOIN assignment_submissions sub
              ON sub.assignment_id = a.id AND sub.student_id = %s
            WHERE a.id = %s
            LIMIT 1
        """, [student_id, assignment_id])
        row = cur.fetchone()

    if not row:
        return JsonResponse({"detail": "Assignment not found."}, status=404)

    (
        a_id,
        a_title,
        class_code,
        subject_name,
        chapter_name,
        sub_status,
        submitted_at,
    ) = row

    # We are not using unlock/due from DB anymore (your table has no unlock_date),
    # so just expose them as None for now.
    unlock_date = None
    due_date = None

    is_submitted = sub_status in ("submitted", "graded")
    # For now: always "unlocked" (no date restrictions in code)
    is_unlocked = True
    # "open" means the student can still work on it (not submitted)
    is_open = not is_submitted

    assignment_data = {
        "id": a_id,
        "title": a_title,
        "school_class_code": class_code,
        "subject_name": subject_name,
        "chapter_name": chapter_name,
        "effective_unlock_date": unlock_date,  # null in JSON
        "effective_due_date": due_date,        # null in JSON
        "is_unlocked": is_unlocked,
        "is_open": is_open,
        "is_submitted": is_submitted,
        "submitted_at": submitted_at.isoformat() if submitted_at else None,
    }

    # ---------- 2) Load questions + any existing answers for THIS student ----------
    with connection.cursor() as cur:
        cur.execute("""
            SELECT
                q.id,
                q.sort_order,
                q.question_text,
                q.max_points,
                ans.id          AS answer_id,
                ans.file_path,
                ans.extracted_text,
                ans.feedback,
                ans.score
            FROM assignment_questions q
            LEFT JOIN assignment_submissions sub
              ON sub.assignment_id = q.assignment_id
             AND sub.student_id    = %s
            LEFT JOIN assignment_answers ans
              ON ans.submission_id = sub.id
             AND ans.question_id   = q.id
            WHERE q.assignment_id = %s
            ORDER BY q.sort_order, q.id
        """, [student_id, assignment_id])
        qrows = cur.fetchall()

    questions = []
    for (
        q_id,
        sort_order,
        question_text,
        max_points,
        answer_id,
        file_path,
        extracted_text,
        feedback,
        score,
    ) in qrows:
        if answer_id:
            answer_obj = {
                "id": answer_id,
                "file_path": file_path,
                "extracted_text": extracted_text,
                "feedback": feedback,
                "score": score,
            }
        else:
            answer_obj = None

        questions.append({
            "id": q_id,
            "sort_order": sort_order,
            "question_text": question_text,
            "max_points": max_points,
            "answer": answer_obj,
        })

    return JsonResponse({
        "assignment": assignment_data,
        "questions": questions,
    })


# @login_required
# @require_GET
# def api_assignment_detail(request, assignment_id: int):
#     """
#     Returns one assignment header (with dynamic dates & flags) + questions
#     + any existing answers for the current student.
#     """
#     user_id = request.user.id
#     with connection.cursor() as cur:
#         # Resolve student
#         cur.execute("""
#             SELECT s.id, s.school_class_id, sc.code AS class_code
#             FROM students s
#             JOIN school_classes sc ON sc.id = s.school_class_id
#             WHERE s.user_id = %s
#             LIMIT 1
#         """, [user_id])
#         row = cur.fetchone()
#         if not row:
#             return JsonResponse({"detail": "Student record not found."}, status=404)
#         student_id, school_class_id, class_code = row

#         # Header with dynamic dates
#         cur.execute("""
#             SELECT
#               a.id                        AS assignment_id,
#               a.title                     AS title,
#               sc.code                     AS school_class_code,
#               subj.name                   AS subject_name,
#               chap.name                   AS chapter_name,

#               awd.effective_unlock_date   AS effective_unlock_date,
#               awd.effective_due_date      AS effective_due_date,

#               -- flags
#               (CURRENT_DATE >= awd.effective_unlock_date) AS is_unlocked,
#               (CURRENT_DATE >= awd.effective_unlock_date
#                AND CURRENT_DATE <= awd.effective_due_date) AS is_open,

#               (asub.id IS NOT NULL AND asub.status IN ('submitted','graded')) AS is_submitted,
#               asub.status                AS submission_status,
#               asub.submitted_at          AS submitted_at,
#               asub.total_score           AS total_score

#             FROM assignments a
#             JOIN assignments_with_dates awd ON awd.id = a.id
#             JOIN subjects subj              ON subj.id = a.subject_id
#             JOIN chapters chap              ON chap.id = a.chapter_id
#             JOIN school_classes sc          ON sc.id   = a.school_class_id

#             LEFT JOIN assignment_submissions asub
#               ON asub.assignment_id = a.id
#              AND asub.student_id    = %s

#             WHERE a.id = %s
#               AND a.school_class_id = %s
#             LIMIT 1
#         """, [student_id, assignment_id, school_class_id])
#         header = cur.fetchone()
#         if not header:
#             return JsonResponse({"detail": "Assignment not found."}, status=404)

#         header_cols = [c[0] for c in cur.description]
#         assignment = dict(zip(header_cols, header))

#         # Questions
#         cur.execute("""
#             SELECT id, assignment_id, sort_order, question_text, max_points
#             FROM assignment_questions
#             WHERE assignment_id = %s
#             ORDER BY sort_order ASC, id ASC
#         """, [assignment_id])
#         questions = dictfetchall(cur)

#         # Existing answers (if any) for this student
#         cur.execute("""
#             SELECT aa.question_id,
#                    aa.file_path,
#                    aa.extracted_text,
#                    aa.feedback,
#                    aa.is_correct,
#                    aa.score,
#                    aa.created_at
#             FROM assignment_answers aa
#             JOIN assignment_submissions asub
#               ON asub.id = aa.submission_id
#             WHERE asub.assignment_id = %s
#               AND asub.student_id    = %s
#         """, [assignment_id, student_id])
#         ans_rows = dictfetchall(cur)
#         answers_by_q = {r["question_id"]: r for r in ans_rows}

#     # Attach answers to questions (if any)
#     for q in questions:
#         q["answer"] = answers_by_q.get(q["id"])

#     return JsonResponse({
#         "assignment": assignment,
#         "questions": questions
#     }, status=200)



@login_required
@require_POST
@transaction.atomic
def api_upload_answer(request, assignment_id: int, question_id: int):
    """
    Upload for ONE question.

    ✅ Allows uploads even after due date.
    ✅ Disallows uploads only if submission is already SUBMITTED or GRADED.
    ✅ Stores file, extracted_text, and LLM feedback in DB (for teacher),
       but does NOT send feedback back to the student.
    """
    user_id = request.user.id
    student_id, class_id = get_student_id_and_class(user_id)
    if not student_id:
        return JsonResponse({"detail": "Student record not found."}, status=404)

    # 🔹 Accept both "answer_file" and "file"
    uploaded = request.FILES.get("answer_file") or request.FILES.get("file")
    if not uploaded:
        return JsonResponse({"detail": "No file uploaded."}, status=400)

    # Allowed types
    name_lower = uploaded.name.lower()
    if not any(name_lower.endswith(ext) for ext in (".pdf", ".png", ".jpg", ".jpeg", ".webp")):
        return JsonResponse({"detail": "Unsupported type. Use PDF/PNG/JPG/WEBP."}, status=400)

    # ------------ Validate assignment/question & ensure submission row ------------
    with connection.cursor() as cur:
        # 1) Make sure question belongs to assignment
        cur.execute("""
            SELECT 1
            FROM assignment_questions
            WHERE id = %s AND assignment_id = %s
            LIMIT 1
        """, [question_id, assignment_id])
        if not cur.fetchone():
            return JsonResponse({"detail": "Invalid question for this assignment."}, status=400)

        # 2) Fetch any existing submission row (🆕 CORRECT CHECK)
        cur.execute("""
            SELECT id, status
            FROM assignment_submissions
            WHERE assignment_id = %s AND student_id = %s
            LIMIT 1
        """, [assignment_id, student_id])
        sub_row = cur.fetchone()

        if sub_row:
            submission_id, sub_status = sub_row

            # Already finalised: block uploads
            if sub_status in ("submitted", "graded"):
                return JsonResponse(
                    {"detail": "Assignment already submitted; uploads are locked."},
                    status=409
                )
        else:
            # Create new submission (in_progress)
            cur.execute("""
                INSERT INTO assignment_submissions (assignment_id, student_id, status)
                VALUES (%s, %s, 'in_progress')
                RETURNING id
            """, [assignment_id, student_id])
            submission_id = cur.fetchone()[0]

    # ------------ Save file to disk ------------
    storage = FileSystemStorage(location=str(Path(settings.MEDIA_ROOT) / "submissions"))
    saved_name = storage.save(uploaded.name, uploaded)
    rel_path = f"submissions/{saved_name}"

    # ------------ OCR: reopen saved file so it's not empty ------------
    file_path = storage.path(saved_name)
    try:
        with open(file_path, "rb") as f:
            extracted_text = extract_text_unified(f)
    except Exception as e:
        return JsonResponse({"detail": f"OCR failed: {e}"}, status=500)

    # ------------ LLM Feedback (for teacher only) ------------
    with connection.cursor() as cur:
        cur.execute("SELECT question_text FROM assignment_questions WHERE id = %s", [question_id])
        qrow = cur.fetchone()
    question_text = qrow[0] if qrow else ""

    feedback = get_feedback_for_question(question_text, extracted_text)

    # ------------ Upsert answer with extracted_text + feedback ------------
    with connection.cursor() as cur:
        cur.execute("""
            INSERT INTO assignment_answers
                (submission_id, question_id, file_path, extracted_text, feedback, created_at)
            VALUES
                (%s, %s, %s, %s, %s, NOW())
            ON CONFLICT (submission_id, question_id)
            DO UPDATE SET
                file_path      = EXCLUDED.file_path,
                extracted_text = EXCLUDED.extracted_text,
                feedback       = EXCLUDED.feedback,
                created_at     = NOW()
            RETURNING id
        """, [submission_id, question_id, rel_path, extracted_text, feedback])
        answer_id = cur.fetchone()[0]

    # ✅ Student does NOT see feedback here, only success
    return JsonResponse({
        "submission_id": submission_id,
        "answer_id": answer_id,
        "question_id": question_id,
        "uploaded": True,
    }, status=200)


# @login_required
# @require_POST
# @transaction.atomic
# def api_upload_answer(request, assignment_id: int, question_id: int):
#     """
#     Upload for ONE question.

#     ✅ Allows uploads even after due date.
#     ✅ Disallows uploads only if submission is already SUBMITTED or GRADED.
#     ✅ Stores file, extracted_text, and LLM feedback in DB (for teacher),
#        but does NOT send feedback back to the student.
#     """
#     user_id = request.user.id
#     student_id, class_id = get_student_id_and_class(user_id)
#     if not student_id:
#         return JsonResponse({"detail": "Student record not found."}, status=404)

#     # 🔹 Accept both "answer_file" and "file" to be safe
#     uploaded = request.FILES.get("answer_file") or request.FILES.get("file")
#     if not uploaded:
#         return JsonResponse({"detail": "No file uploaded."}, status=400)

#     # Allowed types
#     name_lower = uploaded.name.lower()
#     if not any(name_lower.endswith(ext) for ext in (".pdf", ".png", ".jpg", ".jpeg", ".webp")):
#         return JsonResponse({"detail": "Unsupported type. Use PDF/PNG/JPG/WEBP."}, status=400)

#     # ------------ Validate assignment/question & submission row ------------
#     with connection.cursor() as cur:
#         # Make sure question belongs to assignment
#         cur.execute("""
#             SELECT 1 FROM assignment_questions
#             WHERE id = %s AND assignment_id = %s
#             LIMIT 1
#         """, [question_id, assignment_id])
#         if not cur.fetchone():
#             return JsonResponse({"detail": "Invalid question for this assignment."}, status=400)

#         # Check status for this student
#         cur.execute("""
#             SELECT sas.is_open, asub.id, asub.status
#             FROM student_assignments_status sas
#             LEFT JOIN assignment_submissions asub
#               ON asub.assignment_id = sas.assignment_id
#              AND asub.student_id    = sas.student_id
#             WHERE sas.assignment_id = %s AND sas.student_id = %s
#             LIMIT 1
#         """, [assignment_id, student_id])
#         srow = cur.fetchone()
#         if not srow:
#             return JsonResponse({"detail": "Assignment not available for your class."}, status=404)

#         is_open, submission_id, sub_status = srow

#         # ❌ DO NOT block on is_open (we allow after due date)
#         # if not is_open:
#         #     return JsonResponse({"detail": "Assignment is not open."}, status=403)

#         # 🔒 Still block if final submitted / graded
#         if submission_id and sub_status in ("submitted", "graded"):
#             return JsonResponse(
#                 {"detail": "Assignment already submitted; uploads are locked."},
#                 status=409
#             )

#         # Ensure submission row exists (in_progress)
#         if not submission_id:
#             cur.execute("""
#                 INSERT INTO assignment_submissions (assignment_id, student_id, status)
#                 VALUES (%s, %s, 'in_progress')
#                 RETURNING id
#             """, [assignment_id, student_id])
#             submission_id = cur.fetchone()[0]

#     # ------------ Save file to disk ------------
#     storage = FileSystemStorage(location=str(Path(settings.MEDIA_ROOT) / "submissions"))
#     saved_name = storage.save(uploaded.name, uploaded)
#     rel_path = f"submissions/{saved_name}"

#     # ------------ OCR: reopen saved file so it's not empty ------------
#     file_path = storage.path(saved_name)
#     try:
#         with open(file_path, "rb") as f:
#             extracted_text = extract_text_unified(f)
#     except Exception as e:
#         return JsonResponse({"detail": f"OCR failed: {e}"}, status=500)

#     # ------------ LLM Feedback (for teacher only) ------------
#     # Fetch question text for prompt
#     with connection.cursor() as cur:
#         cur.execute("SELECT question_text FROM assignment_questions WHERE id = %s", [question_id])
#         qrow = cur.fetchone()
#     question_text = qrow[0] if qrow else ""

#     # Call your existing helper
#     feedback = get_feedback_for_question(question_text, extracted_text)

#     # ------------ Upsert answer with extracted_text + feedback ------------
#     with connection.cursor() as cur:
#         cur.execute("""
#             INSERT INTO assignment_answers
#                 (submission_id, question_id, file_path, extracted_text, feedback, created_at)
#             VALUES
#                 (%s, %s, %s, %s, %s, NOW())
#             ON CONFLICT (submission_id, question_id)
#             DO UPDATE SET
#                 file_path      = EXCLUDED.file_path,
#                 extracted_text = EXCLUDED.extracted_text,
#                 feedback       = EXCLUDED.feedback,
#                 created_at     = NOW()
#             RETURNING id
#         """, [submission_id, question_id, rel_path, extracted_text, feedback])
#         answer_id = cur.fetchone()[0]

#     # ✅ We DO NOT return feedback to the student here
#     return JsonResponse({
#         "submission_id": submission_id,
#         "answer_id": answer_id,
#         "question_id": question_id,
#         "uploaded": True,
#     }, status=200)





# @login_required
# @require_POST
# @transaction.atomic
# def api_upload_answer(request, assignment_id: int, question_id: int):
#     """
#     Upload for ONE question.

#     ✅ Allows uploads even after due date.
#     ✅ Disallows uploads only if submission is already SUBMITTED or GRADED.
#     ✅ Stores file & extracted_text; DOES NOT store LLM feedback here.
#     """
#     user_id = request.user.id
#     student_id, class_id = get_student_id_and_class(user_id)
#     if not student_id:
#         return JsonResponse({"detail": "Student record not found."}, status=404)

#     # 🔹 Accept both "answer_file" and "file" to be safe
#     uploaded = request.FILES.get("answer_file") or request.FILES.get("file")
#     if not uploaded:
#         return JsonResponse({"detail": "No file uploaded."}, status=400)

#     # Allowed types
#     name_lower = uploaded.name.lower()
#     if not any(name_lower.endswith(ext) for ext in (".pdf", ".png", ".jpg", ".jpeg", ".webp")):
#         return JsonResponse({"detail": "Unsupported type. Use PDF/PNG/JPG/WEBP."}, status=400)

#     with connection.cursor() as cur:
#         # Validate assignment + question belongs
#         cur.execute("""
#             SELECT 1 FROM assignment_questions
#             WHERE id = %s AND assignment_id = %s
#             LIMIT 1
#         """, [question_id, assignment_id])
#         if not cur.fetchone():
#             return JsonResponse({"detail": "Invalid question for this assignment."}, status=400)

#         # Check status row for this student
#         cur.execute("""
#             SELECT sas.is_open, asub.id, asub.status
#             FROM student_assignments_status sas
#             LEFT JOIN assignment_submissions asub
#               ON asub.assignment_id = sas.assignment_id AND asub.student_id = sas.student_id
#             WHERE sas.assignment_id = %s AND sas.student_id = %s
#             LIMIT 1
#         """, [assignment_id, student_id])
#         srow = cur.fetchone()
#         if not srow:
#             return JsonResponse({"detail": "Assignment not available for your class."}, status=404)

#         is_open, submission_id, sub_status = srow

#         # ❌ OLD BEHAVIOUR (REMOVE):
#         # if not is_open:
#         #     return JsonResponse({"detail": "Assignment is not open."}, status=403)

#         # 🔒 Still block only if student already final-submitted or graded
#         if submission_id and sub_status in ("submitted", "graded"):
#             return JsonResponse({"detail": "Assignment already submitted; uploads are locked."}, status=409)

#         # Ensure submission row exists (in_progress)
#         if not submission_id:
#             cur.execute("""
#                 INSERT INTO assignment_submissions (assignment_id, student_id, status)
#                 VALUES (%s, %s, 'in_progress')
#                 RETURNING id
#             """, [assignment_id, student_id])
#             submission_id = cur.fetchone()[0]

#     # Save file to disk
#     storage = FileSystemStorage(location=str(Path(settings.MEDIA_ROOT) / "submissions"))
#     saved_name = storage.save(uploaded.name, uploaded)
#     rel_path = f"submissions/{saved_name}"

#     # --- FIX: reopen the saved file for OCR, so it's not empty ---
#     file_path = storage.path(saved_name)
#     try:
#         with open(file_path, "rb") as f:
#             extracted_text = extract_text_unified(f)
#     except Exception as e:
#         return JsonResponse({"detail": f"OCR failed: {e}"}, status=500)

#     # # OCR only – NO LLM FEEDBACK here
#     # try:
#     #     extracted_text = extract_text_unified(uploaded)
#     # except Exception as e:
#     #     return JsonResponse({"detail": f"OCR failed: {e}"}, status=500)

#     # Upsert the per-question answer without feedback
#     with connection.cursor() as cur:
#         cur.execute("""
#             INSERT INTO assignment_answers (submission_id, question_id, file_path, extracted_text, created_at)
#             VALUES (%s, %s, %s, %s, NOW())
#             ON CONFLICT (submission_id, question_id)
#             DO UPDATE SET file_path = EXCLUDED.file_path,
#                           extracted_text = EXCLUDED.extracted_text,
#                           created_at = NOW()
#             RETURNING id
#         """, [submission_id, question_id, rel_path, extracted_text])
#         answer_id = cur.fetchone()[0]

#     # ✅ No feedback returned to student
#     return JsonResponse({
#         "submission_id": submission_id,
#         "answer_id": answer_id,
#         "question_id": question_id,
#         "uploaded": True,
#     }, status=200)





# @login_required
# @require_POST
# @transaction.atomic
# def api_finalize_assignment(request, assignment_id: int):
#     """
#     Finalizes student submission for this assignment.
#     Locks further uploads (status -> submitted, submitted_at = now).
#     If already submitted, return 409.
#     """
#     user_id = request.user.id
#     student_id, class_id = get_student_id_and_class(user_id)
#     if not student_id:
#         return JsonResponse({"detail": "Student record not found."}, status=404)

#     with connection.cursor() as cur:
#         cur.execute("""
#             SELECT asub.id, asub.status, sas.is_open
#             FROM assignment_submissions asub
#             JOIN student_assignments_status sas
#               ON sas.assignment_id = asub.assignment_id
#              AND sas.student_id    = asub.student_id
#             WHERE asub.assignment_id = %s AND asub.student_id = %s
#             LIMIT 1
#         """, [assignment_id, student_id])
#         row = cur.fetchone()

#         if not row:
#             # No submission row yet → create empty and submit (allowed)
#             cur.execute("""
#                 INSERT INTO assignment_submissions (assignment_id, student_id, status, submitted_at)
#                 VALUES (%s, %s, 'submitted', NOW())
#                 RETURNING id
#             """, [assignment_id, student_id])
#             sid = cur.fetchone()[0]
#             return JsonResponse({"submission_id": sid, "finalized": True}, status=200)

#         sid, status, is_open = row
#         if status in ("submitted", "graded"):
#             return JsonResponse({"detail": "Already submitted."}, status=409)
#         if not is_open:
#             return JsonResponse({"detail": "Assignment is closed."}, status=403)

#         cur.execute("""
#             UPDATE assignment_submissions
#             SET status='submitted', submitted_at = NOW()
#             WHERE id = %s
#         """, [sid])

#     return JsonResponse({"submission_id": sid, "finalized": True}, status=200)



# @login_required
# @require_POST
# @transaction.atomic
# def api_finalize_assignment(request, assignment_id: int):
#     user_id = request.user.id
#     student_id, class_id = get_student_id_and_class(user_id)
#     if not student_id:
#         return JsonResponse({"detail": "Student record not found."}, status=404)

#     with connection.cursor() as cur:
#         # 1) Ensure submission exists
#         cur.execute("""
#             SELECT id, status
#             FROM assignment_submissions
#             WHERE assignment_id = %s AND student_id = %s
#             LIMIT 1
#         """, [assignment_id, student_id])
#         row = cur.fetchone()

#         if not row:
#             return JsonResponse({"detail": "No answers uploaded yet."}, status=400)

#         submission_id, status = row

#         # Already submitted/graded → block
#         if status in ("submitted", "graded"):
#             return JsonResponse({"detail": "Assignment already submitted."}, status=409)

#         # 2) Count total questions for this assignment
#         cur.execute("""
#             SELECT COUNT(*)
#             FROM assignment_questions
#             WHERE assignment_id = %s
#         """, [assignment_id])
#         total_questions = cur.fetchone()[0] or 0

#         if total_questions == 0:
#             return JsonResponse({"detail": "This assignment has no questions."}, status=400)

#         # 3) Count how many answers with files exist for this submission
#         cur.execute("""
#             SELECT COUNT(*)
#             FROM assignment_answers
#             WHERE submission_id = %s
#               AND file_path IS NOT NULL
#         """, [submission_id])
#         answered_questions = cur.fetchone()[0] or 0

#         if answered_questions < total_questions:
#             return JsonResponse({
#                 "detail": "Please upload answers for ALL questions before submitting.",
#                 "total_questions": total_questions,
#                 "answered_questions": answered_questions,
#             }, status=400)

#         # 4) Mark the submission as submitted
#         cur.execute("""
#             UPDATE assignment_submissions
#             SET status = 'submitted',
#                 submitted_at = NOW()
#             WHERE id = %s
#         """, [submission_id])

#     # ⏳ LATER: here is where we'll run LLM grading and store draft feedback for teacher
#     # run_llm_on_submission(submission_id)

#     return JsonResponse({"ok": True})


@login_required
@require_POST
@transaction.atomic
def api_finalize_assignment(request, assignment_id: int):
    """
    Finalize a student's assignment submission.

    Rules:
    - Student can submit even after due date (no is_open / window check).
    - Student MUST have uploaded answers for ALL questions.
    - Once status is 'submitted' or 'graded', cannot submit again.
    """
    user_id = request.user.id
    student_id, class_id = get_student_id_and_class(user_id)
    if not student_id:
        return JsonResponse({"detail": "Student record not found."}, status=404)

    with connection.cursor() as cur:
        # 1) Ensure there's a submission row created by uploads
        cur.execute("""
            SELECT id, status
            FROM assignment_submissions
            WHERE assignment_id = %s AND student_id = %s
            LIMIT 1
        """, [assignment_id, student_id])
        row = cur.fetchone()

        if not row:
            # No submission row at all -> they haven't uploaded anything
            return JsonResponse(
                {"detail": "No answers uploaded yet. Please upload answers before submitting."},
                status=400
            )

        submission_id, status = row

        # 2) Block double-submit
        if status in ("submitted", "graded"):
            return JsonResponse({"detail": "Assignment already submitted."}, status=409)

        # 3) Count total questions in this assignment
        cur.execute("""
            SELECT COUNT(*)
            FROM assignment_questions
            WHERE assignment_id = %s
        """, [assignment_id])
        total_questions = cur.fetchone()[0] or 0

        if total_questions == 0:
            return JsonResponse({"detail": "This assignment has no questions."}, status=400)

        # 4) Count how many questions have answers with a file
        cur.execute("""
            SELECT COUNT(*)
            FROM assignment_answers
            WHERE submission_id = %s
              AND file_path IS NOT NULL
        """, [submission_id])
        answered_questions = cur.fetchone()[0] or 0

        if answered_questions < total_questions:
            return JsonResponse(
                {
                    "detail": "Please upload answers for ALL questions before submitting.",
                    "total_questions": total_questions,
                    "answered_questions": answered_questions,
                },
                status=400
            )

        # 5) All good -> mark as submitted
        cur.execute("""
            UPDATE assignment_submissions
            SET status = 'submitted',
                submitted_at = NOW()
            WHERE id = %s
        """, [submission_id])

    # 🔜 Later: here is where you can trigger LLM grading and store draft feedback
    # run_llm_on_submission(submission_id)

    return JsonResponse({"submission_id": submission_id, "finalized": True}, status=200)
