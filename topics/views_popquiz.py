# topics/views_popquiz.py
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse, HttpResponseBadRequest
from django.utils.dateparse import parse_date
from django.utils import timezone
from django.db import transaction
from django.db.models import Prefetch
import json

from .models_quiz import (
    QuizSession,
    QuizQuestion,
    QuizOption,
    QuizAttempt,
    QuizAttemptAnswer,
)
from .models import Subject  # adjust if your Subject model lives elsewhere


def _get_student(request):
    # assumes you have request.user.student relationship
    stu = getattr(request.user, "student", None)
    if not stu:
        return None
    return stu

def _today_date():
    # compare in local date (no time) – adjust to timezone if needed
    return timezone.localdate()

def _session_to_dict(sess):
    # session_type is optional; fallback to 'teacher' so UI labels look fine
    s_type = getattr(sess, "session_type", None) or "teacher"
    return {
        "id": sess.id,
        "schedule_id": sess.schedule_id,
        "school_class_id": sess.school_class_id,
        "subject_id": sess.subject_id,
        "topic_id": sess.topic_id,
        "date": sess.date.isoformat(),
        "title": sess.title,
        "status": sess.status,
        "session_type": s_type,
    }

def _question_to_dict(q, options=None):
    return {
        "id": q.id,
        "text": q.text,
        "explanation": q.explanation or "",
        "sort_order": q.sort_order,
        "options": [
            {"id": o.id, "text": o.text, "is_correct": o.is_correct}
            for o in (options or [])
        ],
    }

@login_required
@require_GET
def api_popquiz_status(request):
    """
    GET /api/popquiz/status/?date=YYYY-MM-DD
    Returns all published sessions for the student's class on that date
    (both system and teacher), plus whether the student attempted them.
    """
    stu = _get_student(request)
    if not stu:
        return JsonResponse({"detail": "Student not found for user."}, status=400)

    date_str = request.GET.get("date")
    if not date_str:
        return JsonResponse({"detail": "date is required"}, status=400)

    dt = parse_date(date_str)
    if not dt:
        return JsonResponse({"detail": "Invalid date"}, status=400)

    # Only unlock sessions on/after publish when today's date >= session date
    if _today_date() < dt:
        # Future date => nothing unlocked yet
        return JsonResponse({"date": dt.isoformat(), "sessions": []}, status=200)

    # Fetch published sessions for this class and date
    sessions = (
        QuizSession.objects
        .filter(school_class_id=stu.school_class_id, date=dt, status="published")
        .order_by("subject_id", "id")
    )

    # Map subject_id -> subject name (optional)
    subj_names = {
        s.id: s.name for s in Subject.objects.filter(id__in=sessions.values_list("subject_id", flat=True))
    }

    # Did student attempt these sessions?
    attempted_by_id = set(
        QuizAttempt.objects.filter(
            student_id=stu.id,
            session_id__in=sessions.values_list("id", flat=True)
        ).values_list("session_id", flat=True)
    )

    data = []
    for s in sessions:
        obj = _session_to_dict(s)
        obj["subject_name"] = subj_names.get(s.subject_id, "")
        obj["attempted"] = s.id in attempted_by_id
        data.append(obj)

    return JsonResponse({"date": dt.isoformat(), "sessions": data}, status=200)


@login_required
@require_GET
def api_quiz_session_detail(request, session_id: int):
    """
    GET /api/quiz/session/<id>/
    Returns session + questions + options.
    """
    stu = _get_student(request)
    if not stu:
        return JsonResponse({"detail": "Student not found for user."}, status=400)

    try:
        sess = QuizSession.objects.get(id=session_id, school_class_id=stu.school_class_id, status="published")
    except QuizSession.DoesNotExist:
        return JsonResponse({"detail": "Session not found"}, status=404)

    # Lock if in the future
    if _today_date() < sess.date:
        return JsonResponse({"detail": "Session locked until " + sess.date.isoformat()}, status=403)

    questions = list(
        QuizQuestion.objects
        .filter(session=sess)
        .order_by("sort_order", "id")
        .prefetch_related(Prefetch("quizoption_set"))
    )

    # Load options for all questions efficiently
    q_ids = [q.id for q in questions]
    opts = list(QuizOption.objects.filter(question_id__in=q_ids))
    by_q = {}
    for o in opts:
        by_q.setdefault(o.question_id, []).append(o)

    out = {
        "session": _session_to_dict(sess),
        "questions": [_question_to_dict(q, by_q.get(q.id, [])) for q in questions],
    }
    return JsonResponse(out, status=200)


@login_required
@require_POST
@transaction.atomic
def api_quiz_session_submit(request, session_id: int):
    """
    POST /api/quiz/session/<id>/submit/
    Body: { "answers": [ {"question_id":..., "option_id":...}, ... ] }
    Creates exactly one attempt per (session, student). 409 on repeat.
    """
    stu = _get_student(request)
    if not stu:
        return JsonResponse({"detail": "Student not found for user."}, status=400)

    try:
        sess = QuizSession.objects.get(id=session_id, school_class_id=stu.school_class_id, status="published")
    except QuizSession.DoesNotExist:
        return JsonResponse({"detail": "Session not found"}, status=404)

    # Future-locked
    if _today_date() < sess.date:
        return JsonResponse({"detail": "Session locked until " + sess.date.isoformat()}, status=403)

    # Already attempted?
    if QuizAttempt.objects.filter(session=sess, student_id=stu.id).exists():
        return JsonResponse({"detail": "You already submitted this quiz."}, status=409)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"detail": "Invalid JSON"}, status=400)

    answers_in = payload.get("answers", [])
    if not isinstance(answers_in, list) or not answers_in:
        return JsonResponse({"detail": "answers required"}, status=400)

    # Build helpers
    questions = list(QuizQuestion.objects.filter(session=sess))
    q_by_id = {q.id: q for q in questions}

    opts = list(QuizOption.objects.filter(question_id__in=q_by_id.keys()))
    opt_by_id = {o.id: o for o in opts}

    total = len(questions)
    chosen_map = {}  # question_id -> option
    for a in answers_in:
        qid = int(a.get("question_id", 0))
        oid = int(a.get("option_id", 0))
        if qid in q_by_id and oid in opt_by_id and opt_by_id[oid].question_id == qid:
            chosen_map[qid] = opt_by_id[oid]

    correct = 0
    wrong = 0
    for q in questions:
        o = chosen_map.get(q.id)
        if not o:
            continue
        if o.is_correct:
            correct += 1
        else:
            wrong += 1

    unanswered = total - (correct + wrong)
    score_percent = round((correct / total) * 100.0, 2) if total else 0.0

    # Create attempt
    attempt = QuizAttempt.objects.create(
        session=sess,
        student_id=stu.id,
        total_questions=total,
        correct_count=correct,
        wrong_count=wrong,
        unanswered_count=unanswered,
        score_percent=score_percent,
        duration_seconds=None,  # you can compute from front-end timestamps if desired
        started_at=timezone.now(),
        submitted_at=timezone.now(),
    )

    # Save answers
    to_create = []
    for q in questions:
        picked = chosen_map.get(q.id)
        to_create.append(QuizAttemptAnswer(
            attempt=attempt,
            question=q,
            chosen_option_id=(picked.id if picked else None),
            is_correct=(picked.is_correct if picked else False),
        ))
    QuizAttemptAnswer.objects.bulk_create(to_create)

    # Build review
    # We’ll also include correct option text and chosen option text
    opts_by_q = {}
    for o in opts:
        opts_by_q.setdefault(o.question_id, []).append(o)

    results = []
    for q in sorted(questions, key=lambda x: (x.sort_order, x.id)):
        qopts = opts_by_q.get(q.id, [])
        correct_opt = next((o for o in qopts if o.is_correct), None)
        chosen_opt = chosen_map.get(q.id)
        results.append({
            "question_id": q.id,
            "sort_order": q.sort_order,
            "question": q.text,
            "chosen_text": (chosen_opt.text if chosen_opt else None),
            "correct_text": (correct_opt.text if correct_opt else None),
            "is_correct": bool(chosen_opt and chosen_opt.is_correct),
            "explanation": q.explanation or "",
        })

    return JsonResponse({
        "attempt": {
            "id": attempt.id,
            "correct": correct,
            "wrong": wrong,
            "unanswered": unanswered,
            "total": total,
            "score_percent": float(score_percent),
            "submitted_at": attempt.submitted_at.isoformat(),
        },
        "results": results,
    }, status=200)

























# # topics/views_popquiz.py
# from datetime import date
# from django.http import JsonResponse, HttpResponseBadRequest, HttpResponseForbidden
# from django.contrib.auth.decorators import login_required
# from django.utils import timezone
# from django.db.models import Prefetch

# from .models_quiz import (   # <-- use the unmanaged models
#     QuizSession,
#     QuizQuestion,
#     QuizOption,
#     QuizAttempt,
#     QuizAttemptAnswer,
# )
# from .models import Topic, Subject, Chapter


# def _as_date(value: str) -> date:
#     try:
#         y, m, d = map(int, value.split("-"))
#         return date(y, m, d)
#     except Exception:
#         return None


# @login_required
# def api_extra_sessions(request):
#     """
#     Returns *all* published quiz sessions for the student's class on a given date,
#     even if there are no topics (so we can render a separate 'Teacher Quizzes' section).
#     GET /api/quiz/extra/?date=YYYY-MM-DD
#     """
#     if not hasattr(request.user, "student") or request.user.student is None:
#         return HttpResponseForbidden("Student only.")

#     d_str = request.GET.get("date")
#     if not d_str:
#         return HttpResponseBadRequest("Missing date.")
#     selected = _as_date(d_str)
#     if not selected:
#         return HttpResponseBadRequest("Invalid date.")

#     class_id = request.user.student.school_class_id

#     qs = (
#         QuizSession.objects
#         .filter(
#             school_class_id=class_id,
#             date=selected,                   # unlock date must match selected
#             status="published",
#         )
#         .select_related("subject")
#         .order_by("subject__name", "id")
#     )

#     # Did student attempt already?
#     attempts = {
#         a.session_id: a.id
#         for a in QuizAttempt.objects.filter(session_id__in=qs.values_list("id", flat=True),
#                                             student_id=request.user.student_id)
#     }

#     data = []
#     for s in qs:
#         data.append({
#             "id": s.id,
#             "title": s.title,
#             "subject_id": s.subject_id,
#             "subject_name": s.subject.name if s.subject_id else "",
#             "session_type": getattr(s, "session_type", "teacher"),  # keep if you store it
#             "attempted": s.id in attempts,
#         })
#     return JsonResponse({"date": d_str, "sessions": data})


# @login_required
# def api_quiz_session(request, session_id: int):
#     """
#     Returns the session + its questions/options so the modal can render it.
#     GET /api/quiz/session/<id>/
#     """
#     if not hasattr(request.user, "student") or request.user.student is None:
#         return HttpResponseForbidden("Student only.")

#     # Ensure session belongs to student's class
#     try:
#         s = QuizSession.objects.select_related("subject").get(
#             id=session_id,
#             school_class_id=request.user.student.school_class_id,
#             status="published",
#         )
#     except QuizSession.DoesNotExist:
#         return JsonResponse({"detail": "Not found."}, status=404)

#     # Only open on/after unlock date
#     if s.date and s.date > timezone.localdate():
#         return JsonResponse({"detail": "This quiz unlocks later."}, status=403)

#     qs = (
#         QuizQuestion.objects
#         .filter(session_id=s.id)
#         .order_by("sort_order")
#         .prefetch_related(Prefetch("quizoption_set", queryset=QuizOption.objects.order_by("id")))
#     )

#     out_q = []
#     for q in qs:
#         opts = [{"id": o.id, "text": o.text} for o in q.quizoption_set.all()]
#         out_q.append({
#             "id": q.id,
#             "sort_order": q.sort_order,
#             "text": q.text,
#             "options": opts,
#         })

#     return JsonResponse({
#         "session": {
#             "id": s.id,
#             "title": s.title,
#             "date": s.date.isoformat() if s.date else None,
#             "session_type": getattr(s, "session_type", "teacher"),
#             "subject_name": s.subject.name if s.subject_id else "",
#         },
#         "questions": out_q,
#     })


# @login_required
# def api_quiz_submit(request, session_id: int):
#     """
#     POST {answers: [{question_id, option_id}, ...]}
#     Creates/blocks attempts (single-attempt policy).
#     """
#     if request.method != "POST":
#         return HttpResponseBadRequest("POST only")
#     if not hasattr(request.user, "student") or request.user.student is None:
#         return HttpResponseForbidden("Student only.")

#     import json
#     body = json.loads(request.body or "{}")
#     answers = body.get("answers") or []

#     # Validate session
#     try:
#         s = QuizSession.objects.get(
#             id=session_id,
#             school_class_id=request.user.student.school_class_id,
#             status="published",
#         )
#     except QuizSession.DoesNotExist:
#         return JsonResponse({"detail": "Not found."}, status=404)

#     # Single attempt policy
#     if QuizAttempt.objects.filter(session_id=s.id, student_id=request.user.student_id).exists():
#         return JsonResponse({"detail": "Already attempted."}, status=409)

#     # Build key maps
#     qs = list(QuizQuestion.objects.filter(session_id=s.id).order_by("sort_order"))
#     by_qid = {q.id: q for q in qs}
#     correct_for_q = {}
#     option_text = {}

#     for q in qs:
#         for o in QuizOption.objects.filter(question_id=q.id):
#             option_text[o.id] = o.text
#             if o.is_correct:
#                 correct_for_q[q.id] = o.id

#     # Score
#     picked = {a["question_id"]: a.get("option_id") for a in answers if "question_id" in a}
#     total = len(qs)
#     correct = 0
#     wrong = 0
#     unanswered = 0
#     results = []

#     for q in qs:
#         chosen = picked.get(q.id)
#         corr = correct_for_q.get(q.id)
#         is_ok = (chosen == corr) if chosen else False
#         if chosen is None:
#             unanswered += 1
#         elif is_ok:
#             correct += 1
#         else:
#             wrong += 1

#         results.append({
#             "question": q.text,
#             "sort_order": q.sort_order,
#             "is_correct": is_ok,
#             "chosen_text": option_text.get(chosen),
#             "correct_text": option_text.get(corr),
#             "explanation": q.explanation or "",
#         })

#     score_percent = round((correct / total) * 100.0, 2) if total else 0.0

#     att = QuizAttempt.objects.create(
#         session_id=s.id,
#         student_id=request.user.student_id,
#         total_questions=total,
#         correct_count=correct,
#         wrong_count=wrong,
#         unanswered_count=unanswered,
#         score_percent=score_percent,
#     )
#     # Save per-question answers
#     bulk = []
#     for r in results:
#         qid = [q.id for q in qs if q.sort_order == r["sort_order"]][0]
#         chosen_id = None
#         # reverse lookup chosen option id (optional)
#         for oid, txt in option_text.items():
#             if txt == r["chosen_text"]:
#                 chosen_id = oid
#                 break
#         bulk.append(QuizAttemptAnswer(
#             attempt_id=att.id,
#             question_id=qid,
#             chosen_option_id=chosen_id,
#             is_correct=r["is_correct"],
#         ))
#     QuizAttemptAnswer.objects.bulk_create(bulk, ignore_conflicts=True)

#     return JsonResponse({
#         "attempt": {
#             "correct": correct,
#             "total": total,
#             "score_percent": score_percent,
#         },
#         "results": results,
#     })
