from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from django.db import connection, transaction
import json
from datetime import datetime

def dictfetchall(cur):
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]

@login_required
@require_GET
def api_quiz_exists_for_date_subject(request):
    """
    GET /api/quiz/exists/?date=YYYY-MM-DD&subject_id=#
    Returns all published sessions that day for student's class:
      { "sessions": [ {id, title, session_type}, ... ] }
    """
    date_str   = request.GET.get("date")
    subject_id = request.GET.get("subject_id")
    if not (date_str and subject_id):
        return JsonResponse({"sessions":[]})

    with connection.cursor() as cur:
        cur.execute("SELECT id, school_class_id FROM students WHERE user_id=%s LIMIT 1", [request.user.id])
        stu = cur.fetchone()
        if not stu: return JsonResponse({"sessions":[]})
        student_id, class_id = stu

        cur.execute("""
          SELECT qs.id, qs.title, qs.session_type
          FROM quiz_sessions qs
          WHERE qs.school_class_id=%s
            AND qs.subject_id=%s
            AND qs.date=%s
            AND qs.status='published'
          ORDER BY qs.session_type, qs.id
        """, [class_id, subject_id, date_str])
        rows = dictfetchall(cur)

    return JsonResponse({"sessions": rows})

@login_required
@require_GET
def api_quiz_session_detail(request, session_id: int):
    """
    Get quiz session with questions+options for the current student.
    """
    with connection.cursor() as cur:
        cur.execute("""
          SELECT qs.id, qs.title, qs.date, qs.session_type, qs.subject_id
          FROM quiz_sessions qs
          WHERE qs.id=%s
        """, [session_id])
        h = cur.fetchone()
        if not h:
            return JsonResponse({"detail":"Not found"}, status=404)
        # questions
        cur.execute("""
          SELECT id, text, explanation, sort_order
          FROM quiz_questions
          WHERE session_id=%s
          ORDER BY sort_order, id
        """, [session_id])
        questions = dictfetchall(cur)

        # options
        qids = [q["id"] for q in questions]
        options_by_q = {}
        if qids:
            cur.execute("""
              SELECT id, question_id, text, is_correct
              FROM quiz_options
              WHERE question_id = ANY(%s)
              ORDER BY id
            """, [qids])
            for row in dictfetchall(cur):
                options_by_q.setdefault(row["question_id"], []).append(row)

    # mask is_correct for students (only shown post-submit if you like)
    for q in questions:
        opts = options_by_q.get(q["id"], [])
        q["options"] = [{"id": o["id"], "text": o["text"]} for o in opts]

    return JsonResponse({
        "session": {"id": h[0], "title": h[1], "date": h[2], "session_type": h[3], "subject_id": h[4]},
        "questions": questions
    })

@login_required
@require_POST
def api_quiz_session_submit(request, session_id: int):
    """
    Body:
      { "answers": [ {"question_id":QID, "option_id":OID}, ... ] }
    Computes score and records quiz_attempt + quiz_attempt_answers.
    Enforces 1 attempt per student per session.
    """
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"detail":"Invalid JSON"}, status=400)

    answers = payload.get("answers") or []
    with connection.cursor() as cur, transaction.atomic():
        # student
        cur.execute("SELECT id FROM students WHERE user_id=%s LIMIT 1", [request.user.id])
        r = cur.fetchone()
        if not r: return JsonResponse({"detail":"Student record missing"}, status=400)
        student_id = r[0]

        # fetch Q→correct option map
        cur.execute("""
          SELECT q.id as qid, o.id as oid, o.is_correct
          FROM quiz_questions q
          JOIN quiz_options o ON o.question_id = q.id
          WHERE q.session_id=%s
          ORDER BY q.sort_order, q.id, o.id
        """, [session_id])
        rows = dictfetchall(cur)
        if not rows:
            return JsonResponse({"detail":"Quiz has no questions"}, status=400)

        correct_by_q = {}
        options_by_q = {}
        for r in rows:
            options_by_q.setdefault(r["qid"], set()).add(r["oid"])
            if r["is_correct"]:
                correct_by_q[r["qid"]] = r["oid"]

        # dedupe user answers by qid (take first)
        seen = set()
        cleaned = []
        for a in answers:
            qid = a.get("question_id")
            oid = a.get("option_id")
            if not (isinstance(qid,int) and isinstance(oid,int)): continue
            if qid in seen: continue
            if qid not in options_by_q: continue
            if oid not in options_by_q[qid]: continue
            seen.add(qid)
            cleaned.append((qid, oid))

        total_questions = len(set(correct_by_q.keys()))
        correct = 0
        wrong   = 0
        picked_qids = set()

        for (qid, oid) in cleaned:
            picked_qids.add(qid)
            if correct_by_q.get(qid) == oid:
                correct += 1
            else:
                wrong += 1

        unanswered = total_questions - len(picked_qids)
        score_pct  = round(100.0 * correct / max(1,total_questions), 2)

        # create attempt (one per session per student)
        cur.execute("""
          INSERT INTO quiz_attempts (session_id, student_id, total_questions, correct_count, wrong_count, unanswered_count, score_percent)
          VALUES (%s,%s,%s,%s,%s,%s,%s)
          ON CONFLICT (session_id, student_id) DO UPDATE
            SET total_questions=EXCLUDED.total_questions,
                correct_count=EXCLUDED.correct_count,
                wrong_count=EXCLUDED.wrong_count,
                unanswered_count=EXCLUDED.unanswered_count,
                score_percent=EXCLUDED.score_percent,
                submitted_at=NOW()
          RETURNING id
        """, [session_id, student_id, total_questions, correct, wrong, unanswered, score_pct])
        attempt_id = cur.fetchone()[0]

        # replace attempt answers
        cur.execute("DELETE FROM quiz_attempt_answers WHERE attempt_id=%s", [attempt_id])
        for (qid, oid) in cleaned:
            cur.execute("""
              INSERT INTO quiz_attempt_answers (attempt_id, question_id, chosen_option_id, is_correct)
              VALUES (%s,%s,%s,%s)
            """, [attempt_id, qid, oid, correct_by_q.get(qid)==oid])

    return JsonResponse({
        "ok": True,
        "attempt": {
            "total": total_questions,
            "correct": correct,
            "wrong": wrong,
            "unanswered": unanswered,
            "score_percent": score_pct
        }
    }, status=200)
