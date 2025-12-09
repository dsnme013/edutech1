from datetime import date
from calendar import monthrange
from datetime import datetime

from django.http import JsonResponse, Http404
from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.db.models import Count
from django.urls import reverse
from django.template.loader import get_template
from django.template import TemplateDoesNotExist
from django.views.decorators.cache import cache_page

from .models import Topic, Subject, Chapter
from django.contrib.auth.decorators import login_required
from .models import Subject, Topic, Chapter
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from django.db import connection, transaction, IntegrityError
from django.utils.dateparse import parse_date



@never_cache 
@login_required
def student_home_page(request):
    # You can pass user/student info if you want to greet them
    return render(request, "student/home.html", {})


# def student_schedule(request):
#     """
#     Page with calendar (left) + subject cards (right).
#     Frontend calls /api/schedule/?date=YYYY-MM-DD to render.
#     """
#     return render(request, "topics/student_schedule.html")
@never_cache
@login_required
def student_schedule(request):
    today = timezone.localdate()
    
    # Fetch all active subjects
    subjects = Subject.objects.filter(is_active=True).order_by("sort_order")
    
    # Fetch topics scheduled for today or earlier
    topics = Topic.objects.filter(scheduled_date__lte=today).select_related("chapter", "subject")
    
    return render(request, "topics/student_schedule.html", {
        "subjects": subjects,
        "topics": topics,
        "today": today,
    })


# def schedule_for_date(request):
#     qdate = request.GET.get("date")
#     today = timezone.localdate()
#     selected_date = today if not qdate else timezone.datetime.fromisoformat(qdate).date()
#     locked = selected_date > today

#     subjects_payload = []
#     subjects = Subject.objects.filter(is_active=True).order_by("sort_order")

#     for subject in subjects:
#         # Get today's topics for this subject
#         topics_qs = Topic.objects.filter(subject=subject, scheduled_date=selected_date).order_by("scheduled_date")
#         topics_list = []
#         for t in topics_qs:
#             topics_list.append({
#                 "title": t.title,
#                 "chapter": t.chapter.name if t.chapter else None,
#                 "chapter_slug": t.chapter.slug if t.chapter else None,
#                 "html_id": t.html_id,
#                 # "overview_url": reverse("overview", args=[t.pk]),
#                 # "deep_dive_url": reverse("chapter", args=[t.chapter.slug]) + f"?topic_id={t.html_id}" if t.chapter and t.html_id else None,
#                 "deep_dive_url": None,
#                 # "pop_quiz_url": reverse("pop_quiz", args=[t.pk]),
#             })
#             # Generate the direct anchor URL if both chapter and html_id exist
#             if t.chapter and t.html_id:
#                 topics_list[-1]["deep_dive_url"] = f"/chapters/{t.chapter.slug}/#{t.html_id}"

#         subjects_payload.append({
#             "name": subject.name,
#             "topics": topics_list
#         })

#     return JsonResponse({
#         "locked": locked,
#         "today": str(today),
#         "subjects": subjects_payload
#     })

@never_cache
@login_required
def schedule_for_date(request, class_id):
    """
    Returns JSON schedule for the given class and date.
    Each topic includes a deep_dive_url pointing to the correct chapter/topic
    within the class-specific folder structure.
    """
    qdate = request.GET.get("date")
    today = timezone.localdate()
    selected_date = today if not qdate else timezone.datetime.fromisoformat(qdate).date()
    locked = selected_date > today

    student = request.user.student
    class_id = student.school_class_id

    subjects_payload = []

    # subjects = Subject.objects.filter(is_active=True).order_by("sort_order")
     # Get only subjects that have topics for this class
    subjects = Subject.objects.filter(
        is_active=True,
        topics__school_class_id=class_id
    ).distinct().order_by("sort_order")
    # Only include subjects which have topics for this class & date
    # subjects = Subject.objects.filter(
    #     is_active=True,
    #     chapters__topics__school_class_id=class_id,
    #     chapters__topics__scheduled_date=selected_date
    # ).distinct().order_by("sort_order")
    for subject in subjects:
        # Fetch topics for this subject and class
        topics_qs = Topic.objects.filter(
            school_class_id=class_id,
            subject=subject,
            scheduled_date=selected_date
        ).order_by("scheduled_date")
        # ).select_related('chapter').order_by('scheduled_date')

        topics_list = []
        for t in topics_qs:
            deep_url = None
            if t.chapter and t.html_id:
                # Construct deep-dive URL using class_id for folder routing
                # deep_url = f"/chapters/{t.chapter.slug}/{class_id}/#{t.html_id}" if t.chapter and t.html_id else None
                deep_url = f"/chapters/{t.school_class.id}/{t.chapter.slug}/#{t.html_id}" if t.chapter and t.html_id else None


            topics_list.append({
                "title": t.title,
                "chapter": t.chapter.name if t.chapter else None,
                "chapter_slug": t.chapter.slug if t.chapter else None,
                "html_id": t.html_id,
                "deep_dive_url": deep_url
            })

        subjects_payload.append({
            "name": subject.name,
            "topics": topics_list
        })

    return JsonResponse({
        "locked": locked,
        "today": str(today),
        "subjects": subjects_payload
    })



# def schedule_for_date(request):
#     qdate = request.GET.get("date")
#     today = timezone.localdate()
#     selected = date.fromisoformat(qdate) if qdate else today

#     topics = Topic.objects.filter(scheduled_date=selected).select_related("chapter")

#     subjects = {}
#     for t in topics:
#         subj = t.subject.name if t.subject else "No Subject"
#         if subj not in subjects:
#             subjects[subj] = {"name": subj, "topics": []}

#         subjects[subj]["topics"].append({
#             "title": t.title,
#             "chapter_slug": t.chapter.slug if t.chapter else None,
#             "html_id": t.html_id if hasattr(t, "html_id") else None,
#             "scheduled_date": str(t.scheduled_date),
#         })

#     return JsonResponse({
#         "locked": selected > today,
#         "today": str(today),
#         "subjects": list(subjects.values()),
#     })

@never_cache
@login_required
def topics_for_date(request):
    """
    GET /api/topics/?date=YYYY-MM-DD
    (Kept for backward compatibility; returns a flat list of topics for that date.)
    - Future dates => {"locked": True, "topics": []}
    - Today/past   => {"locked": False, "topics": [{"title": "...", "deep_dive_url": "..."}]}
    """
    qdate = request.GET.get("date")
    try:
        selected = date.fromisoformat(qdate) if qdate else timezone.localdate()
    except Exception:
        selected = timezone.localdate()

    today = timezone.localdate()
    if selected > today:
        return JsonResponse({"date": str(selected), "topics": [], "locked": True})

    topics = (
        Topic.objects
        .select_related("chapter")
        .filter(scheduled_date=selected)
        .order_by("title")
    )

    payload = []
    for t in topics:
        deep_url = None
        if t.chapter and t.chapter.is_active:
            tpl = (t.chapter.template_path or "").strip()
            if tpl.startswith("chapters/") and ".." not in tpl and not tpl.endswith("/"):
                try:
                    get_template(tpl)
                    deep_url = reverse("chapter", args=[t.chapter.slug])
                except TemplateDoesNotExist:
                    deep_url = None
        # payload.append({"title": (t.title or "").strip(), "deep_dive_url": deep_url})
        payload.append({
            "title": t.title,
            "deep_dive_url": reverse("chapter", args=[t.chapter.slug]) + f"?topic_id={t.html_id}" if t.chapter else None
        })


    return JsonResponse({"date": str(selected), "topics": payload, "locked": False})

@never_cache
@login_required
def calendar_for_month(request):
    """
    GET /api/calendar/?year=YYYY&month=MM
    Returns { day: count } for dates in that month that have topics.
    Used to render small dots under days on the calendar.
    """
    try:
        year = int(request.GET.get("year"))
        month = int(request.GET.get("month"))
    except (TypeError, ValueError):
        today = timezone.localdate()
        year, month = today.year, today.month

    first_day = date(year, month, 1)
    last_day = date(year, month, monthrange(year, month)[1])

    counts = (
        Topic.objects
        .filter(scheduled_date__range=(first_day, last_day))
        .values("scheduled_date")
        .annotate(n=Count("id"))
    )

    return JsonResponse({
        "year": year,
        "month": month,
        "days": {row["scheduled_date"].day: row["n"] for row in counts},
    })


# @cache_page(60 * 5)  # cache the rendered chapter for 5 minutes
# def chapter(request, slug):
#     """
#     /chapters/<slug>/
#     Render a chapter only if active and its template path is safe & exists.
#     """
#     try:
#         ch = Chapter.objects.get(slug=slug, is_active=True)
#     except Chapter.DoesNotExist:
#         raise Http404("Chapter not found.")

#     tpl = (ch.template_path or "").strip()
#     if not tpl.startswith("chapters/") or ".." in tpl or tpl.endswith("/"):
#         raise Http404("Invalid chapter template path.")
#     try:
#         get_template(tpl)
#     except TemplateDoesNotExist:
#         raise Http404("Chapter template missing.")

#     # Get optional topic anchor
#     topic_id = request.GET.get("topic_id")  # e.g., "intro", "repr", "empty"

#     # Pass topic_id to template to scroll on page load
#     return render(request, tpl, {"chapter": ch, "topic_id": topic_id})

# @never_cache
@cache_page(60 * 5)  # cache the rendered chapter for 5 minutes
@login_required
def chapter(request, slug, class_id):
    """
    Renders a chapter page.
    If 'topic_id' is provided and valid, redirects to the same page with anchor (#html_id)
    so the browser jumps directly to that topic.
    """
    # Ensure chapter exists and is active
    ch = get_object_or_404(Chapter, slug=slug,school_class_id=class_id, is_active=True)

    # Get topic_id from query params
    topic_id = request.GET.get("topic_id")
    
    # If topic_id exists and belongs to this chapter, redirect to anchor
    if topic_id and Topic.objects.filter(chapter=ch, html_id=topic_id).exists():
        return redirect(f"/chapters/{ch.slug}/{class_id}/#{topic_id}")

    template_path = ch.template_path
    # css_path = ch.css_path 

    # Otherwise, render normally
    return render(request, ch.template_path, {"chapter": ch})
    # return render(request, ch.template_path, {"chapter": ch, "css_path": ch.css_path,})






def _dictfetchall(cur):
    cols = [col[0] for col in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


# @login_required
# @require_GET
# def api_popquiz(request):
#     """
#     GET /api/popquiz/?date=YYYY-MM-DD[&subject_id=N]
#     Returns the quiz session + 5 questions for the student's class on that date.
#     If subject_id is omitted, we'll use the scheduled topic's subject for that class/date.
#     """
#     date_str = request.GET.get("date")
#     subject_id = request.GET.get("subject_id")  # optional

#     # Default: "today" in server timezone if not provided
#     if not date_str:
#         date_str = timezone.localdate().isoformat()

#     try:
#         quiz_date = datetime.strptime(date_str, "%Y-%m-%d").date()
#     except ValueError:
#         return JsonResponse({"detail": "Invalid 'date' (YYYY-MM-DD)."}, status=400)

#     user_id = request.user.id

#     with connection.cursor() as cur:
#         # 1) find student's class
#         cur.execute("""
#             SELECT school_class_id
#             FROM students
#             WHERE user_id = %s
#             LIMIT 1
#         """, [user_id])
#         row = cur.fetchone()
#         if not row:
#             return JsonResponse({"detail": "Student record not found for current user."}, status=404)
#         school_class_id = row[0]

#         # 2) choose the session
#         # If subject_id is supplied, constrain on it; otherwise, use any subject for the scheduled topic that day.
#         if subject_id:
#             cur.execute("""
#                 SELECT qs.id AS session_id, qs.title, qs.date, qs.topic_id, qs.subject_id
#                 FROM quiz_sessions qs
#                 WHERE qs.school_class_id = %s
#                   AND qs.date = %s
#                   AND qs.subject_id = %s
#                 ORDER BY qs.id ASC
#                 LIMIT 1
#             """, [school_class_id, quiz_date, subject_id])
#         else:
#             # fall back: pick session for that class/date (any subject scheduled that day)
#             cur.execute("""
#                 SELECT qs.id AS session_id, qs.title, qs.date, qs.topic_id, qs.subject_id
#                 FROM quiz_sessions qs
#                 WHERE qs.school_class_id = %s
#                   AND qs.date = %s
#                 ORDER BY qs.id ASC
#                 LIMIT 1
#             """, [school_class_id, quiz_date])

#         sess = cur.fetchone()
#         if not sess:
#             return JsonResponse({"detail": "No quiz session for your class on this date."}, status=404)

#         session_id, session_title, session_date, topic_id, session_subject_id = sess

#         # 3) fetch questions + options (sorted)
#         cur.execute("""
#             SELECT q.id, q.text, q.explanation, q.sort_order
#             FROM quiz_questions q
#             WHERE q.session_id = %s
#             ORDER BY q.sort_order ASC, q.id ASC
#         """, [session_id])
#         questions = _dictfetchall(cur)

#         if not questions:
#             return JsonResponse({"detail": "Quiz session has no questions."}, status=404)

#         # options per question
#         q_ids = [q["id"] for q in questions]
#         cur.execute("""
#             SELECT o.id, o.question_id, o.text
#             FROM quiz_options o
#             WHERE o.question_id = ANY(%s)
#             ORDER BY o.id ASC
#         """, [q_ids])
#         options = _dictfetchall(cur)

#     # Pack options into questions
#     opts_by_q = {}
#     for o in options:
#         opts_by_q.setdefault(o["question_id"], []).append({
#             "id": o["id"],
#             "text": o["text"]
#         })

#     payload_questions = []
#     for q in questions:
#         payload_questions.append({
#             "id": q["id"],
#             "text": q["text"],
#             "sort_order": q["sort_order"],
#             "options": opts_by_q.get(q["id"], [])
#         })

#     return JsonResponse({
#         "session": {
#             "id": session_id,
#             "title": session_title,
#             "date": session_date.isoformat(),
#             "topic_id": topic_id,
#             "subject_id": session_subject_id,
#         },
#         "questions": payload_questions
#     }, status=200)



@login_required
@require_GET
def api_popquiz(request):
    """
    GET /api/popquiz/?date=YYYY-MM-DD[&subject_id=N]
    If the student already submitted, returns:
      {
        "locked": true,
        "session": {...},
        "attempt": {attempt_id, total, correct, score_percent, submitted_at},
        "results": [ {question, chosen_text, correct_text, is_correct, ...}, ... ]
      }
    Otherwise returns:
      { "locked": false, "session": {...}, "questions":[{id,text,sort_order,options:[...]}, ...] }
    """
    date_str = request.GET.get("date")
    subject_id = request.GET.get("subject_id")
    if not date_str:
        date_str = timezone.localdate().isoformat()
    try:
        quiz_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return JsonResponse({"detail": "Invalid 'date' (YYYY-MM-DD)."}, status=400)

    user_id = request.user.id

    with connection.cursor() as cur:
        # student -> class
        cur.execute("SELECT id, school_class_id FROM students WHERE user_id=%s LIMIT 1", [user_id])
        r = cur.fetchone()
        if not r:
            return JsonResponse({"detail":"Student record not found."}, status=404)
        student_id, school_class_id = r

        # session
        if subject_id:
            cur.execute("""
                SELECT qs.id, qs.title, qs.date, qs.topic_id, qs.subject_id
                FROM quiz_sessions qs
                WHERE qs.school_class_id=%s AND qs.date=%s AND qs.subject_id=%s
                ORDER BY qs.id ASC LIMIT 1
            """, [school_class_id, quiz_date, subject_id])
        else:
            cur.execute("""
                SELECT qs.id, qs.title, qs.date, qs.topic_id, qs.subject_id
                FROM quiz_sessions qs
                WHERE qs.school_class_id=%s AND qs.date=%s
                ORDER BY qs.id ASC LIMIT 1
            """, [school_class_id, quiz_date])

        sess = cur.fetchone()
        if not sess:
            return JsonResponse({"detail":"No quiz session for your class on this date."}, status=404)
        session_id, session_title, session_date, topic_id, session_subject_id = sess

        # 🔒 check existing attempt
        cur.execute("""
            SELECT id, submitted_at, total_questions, correct_count, score_percent
            FROM quiz_attempts
            WHERE session_id=%s AND student_id=%s
            LIMIT 1
        """, [session_id, student_id])
        already = cur.fetchone()
        if already:
            attempt_id, submitted_at, total_q, correct_cnt, pct = already

            # Build graded review from stored answers
            cur.execute("""
                SELECT q.id, q.text, q.explanation, q.sort_order,
                       aa.chosen_option_id, aa.is_correct
                FROM quiz_questions q
                JOIN quiz_attempt_answers aa ON aa.question_id=q.id
                WHERE q.session_id=%s AND aa.attempt_id=%s
                ORDER BY q.sort_order ASC, q.id ASC
            """, [session_id, attempt_id])
            qrows = _dictfetchall(cur)

            q_ids = [q["id"] for q in qrows] or [-1]
            cur.execute("""
                SELECT o.id, o.question_id, o.text, o.is_correct
                FROM quiz_options o
                WHERE o.question_id = ANY(%s)
            """, [q_ids])
            orows = _dictfetchall(cur)

            # map for texts
            options_by_q = {}
            for o in orows:
                options_by_q.setdefault(o["question_id"], []).append(o)

            results = []
            for q in qrows:
                opts = options_by_q.get(q["id"], [])
                correct_opt = next((o for o in opts if o["is_correct"]), None)
                chosen_opt  = next((o for o in opts if o["id"] == q["chosen_option_id"]), None)
                results.append({
                    "question_id": q["id"],
                    "sort_order": q["sort_order"],
                    "question": q["text"],
                    "chosen_option_id": q["chosen_option_id"],
                    "chosen_text": (chosen_opt["text"] if chosen_opt else ""),
                    "is_correct": bool(q["is_correct"]),
                    "correct_option_id": (correct_opt["id"] if correct_opt else None),
                    "correct_text": (correct_opt["text"] if correct_opt else ""),
                    "explanation": q["explanation"] or ""
                })

            return JsonResponse({
                "locked": True,
                "session": {
                    "id": session_id,
                    "title": session_title,
                    "date": session_date.isoformat(),
                    "topic_id": topic_id,
                    "subject_id": session_subject_id,
                },
                "attempt": {
                    "attempt_id": attempt_id,
                    "submitted_at": submitted_at.isoformat(),
                    "total": int(total_q),
                    "correct": int(correct_cnt),
                    "score_percent": float(pct),
                },
                "results": results
            }, status=200)

        # Not attempted yet: return questions to take the quiz
        cur.execute("""
            SELECT q.id, q.text, q.explanation, q.sort_order
            FROM quiz_questions q
            WHERE q.session_id=%s
            ORDER BY q.sort_order ASC, q.id ASC
        """, [session_id])
        questions = _dictfetchall(cur)
        if not questions:
            return JsonResponse({"detail": "Quiz session has no questions."}, status=404)

        q_ids = [q["id"] for q in questions]
        cur.execute("""
            SELECT o.id, o.question_id, o.text
            FROM quiz_options o
            WHERE o.question_id = ANY(%s)
            ORDER BY o.id ASC
        """, [q_ids])
        options = _dictfetchall(cur)

    # pack options
    opts_by_q = {}
    for o in options:
        opts_by_q.setdefault(o["question_id"], []).append({
            "id": o["id"], "text": o["text"]
        })
    payload_questions = []
    for q in questions:
        payload_questions.append({
            "id": q["id"],
            "text": q["text"],
            "sort_order": q["sort_order"],
            "options": opts_by_q.get(q["id"], [])
        })

    return JsonResponse({
        "locked": False,
        "session": {
            "id": session_id,
            "title": session_title,
            "date": session_date.isoformat(),
            "topic_id": topic_id,
            "subject_id": session_subject_id,
        },
        "questions": payload_questions
    }, status=200)





# @login_required
# @require_POST
# @transaction.atomic
# def api_popquiz_submit(request):
#     """
#     POST /api/popquiz/submit/
#     {
#       "session_id": 123,
#       "answers": [
#         {"question_id": 11, "option_id": 101},
#         ...
#       ]
#     }
#     Returns per-question correctness and explanations, plus total score.
#     """
#     import json
#     try:
#         body = json.loads(request.body.decode("utf-8"))
#     except Exception:
#         return JsonResponse({"detail": "Invalid JSON."}, status=400)

#     for k in ("session_id", "answers"):
#         if k not in body:
#             return JsonResponse({"detail": f"Missing '{k}'"}, status=400)

#     session_id = body["session_id"]
#     answers = body["answers"]  # list of {question_id, option_id}

#     if not isinstance(answers, list) or not answers:
#         return JsonResponse({"detail": "answers must be a non-empty list."}, status=400)

#     # build quick lookup from submitted answers
#     pick_by_q = {}
#     for a in answers:
#         qid = a.get("question_id")
#         oid = a.get("option_id")
#         if not qid or not oid:
#             return JsonResponse({"detail": "Each answer needs question_id and option_id."}, status=400)
#         pick_by_q[qid] = oid

#     with connection.cursor() as cur:
#         # get all questions for this session
#         cur.execute("""
#             SELECT q.id, q.text, q.explanation, q.sort_order
#             FROM quiz_questions q
#             WHERE q.session_id = %s
#             ORDER BY q.sort_order ASC, q.id ASC
#         """, [session_id])
#         qrows = _dictfetchall(cur)

#         if not qrows:
#             return JsonResponse({"detail": "No questions for this session."}, status=404)

#         # fetch options including which is correct
#         q_ids = [q["id"] for q in qrows]
#         cur.execute("""
#             SELECT o.id, o.question_id, o.text, o.is_correct
#             FROM quiz_options o
#             WHERE o.question_id = ANY(%s)
#         """, [q_ids])
#         orows = _dictfetchall(cur)

#     # Map options + find correct for each question
#     options_by_q = {}
#     correct_by_q = {}
#     for o in orows:
#         options_by_q.setdefault(o["question_id"], []).append(o)
#         if o["is_correct"]:
#             correct_by_q[o["question_id"]] = o["id"]

#     # Grade
#     results = []
#     correct_count = 0

#     for q in qrows:
#         qid = q["id"]
#         chosen = pick_by_q.get(qid)
#         correct = correct_by_q.get(qid)
#         is_right = (chosen == correct)
#         if is_right:
#             correct_count += 1

#         # include explanation + correct option text
#         opts = options_by_q.get(qid, [])
#         correct_text = next((o["text"] for o in opts if o["id"] == correct), "")
#         chosen_text = next((o["text"] for o in opts if o["id"] == chosen), "")

#         results.append({
#             "question_id": qid,
#             "sort_order": q["sort_order"],
#             "question": q["text"],
#             "chosen_option_id": chosen,
#             "chosen_text": chosen_text,
#             "is_correct": bool(is_right),
#             "correct_option_id": correct,
#             "correct_text": correct_text,
#             "explanation": q["explanation"] or ""
#         })

#     return JsonResponse({
#         "session_id": session_id,
#         "total": len(qrows),
#         "correct": correct_count,
#         "score_percent": round(100.0 * correct_count / max(1, len(qrows)), 2),
#         "results": results
#     }, status=200)




@login_required
@require_POST
@transaction.atomic
def api_popquiz_submit(request):
    """
    POST /api/popquiz/submit/
    {
      "session_id": 123,
      "answers": [
        {"question_id": 11, "option_id": 101},
        ...
      ],
      "started_at_ms": 1730352000000   # optional (epoch ms when opened)
    }

    Responses:
      200 OK   -> first (and only) successful submission stored
      409 CONFLICT -> already submitted earlier (no retake allowed)
    """
    import json
    try:
        body = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"detail": "Invalid JSON."}, status=400)

    for k in ("session_id", "answers"):
        if k not in body:
            return JsonResponse({"detail": f"Missing '{k}'"}, status=400)

    session_id = body["session_id"]
    answers = body["answers"]
    started_at_ms = body.get("started_at_ms")

    if not isinstance(answers, list) or not answers:
        return JsonResponse({"detail": "answers must be a non-empty list."}, status=400)

    # Validate answers payload quickly
    pick_by_q = {}
    for a in answers:
        qid = a.get("question_id")
        oid = a.get("option_id")
        if not qid or not oid:
            return JsonResponse({"detail": "Each answer needs question_id and option_id."}, status=400)
        pick_by_q[qid] = oid

    with connection.cursor() as cur:
        # Resolve student_id
        cur.execute("SELECT id FROM students WHERE user_id = %s LIMIT 1", [request.user.id])
        row = cur.fetchone()
        if not row:
            return JsonResponse({"detail": "Student record not found for current user."}, status=404)
        student_id = row[0]

        # 🚫 Check if already submitted (lock — no retakes)
        cur.execute("""
            SELECT id, submitted_at, total_questions, correct_count, score_percent
            FROM quiz_attempts
            WHERE session_id = %s AND student_id = %s
            LIMIT 1
        """, [session_id, student_id])
        already = cur.fetchone()
        if already:
            attempt_id, submitted_at, total_q, correct_cnt, pct = already
            return JsonResponse({
                "detail": "Already submitted. Retakes are not allowed for this quiz.",
                "attempt": {
                    "attempt_id": attempt_id,
                    "submitted_at": submitted_at.isoformat(),
                    "total": int(total_q),
                    "correct": int(correct_cnt),
                    "score_percent": float(pct),
                }
            }, status=409)

        # Load questions for grading
        cur.execute("""
            SELECT q.id, q.text, q.explanation, q.sort_order
            FROM quiz_questions q
            WHERE q.session_id = %s
            ORDER BY q.sort_order ASC, q.id ASC
        """, [session_id])
        qrows = _dictfetchall(cur)
        if not qrows:
            return JsonResponse({"detail": "No questions for this session."}, status=404)

        q_ids = [q["id"] for q in qrows]
        cur.execute("""
            SELECT o.id, o.question_id, o.text, o.is_correct
            FROM quiz_options o
            WHERE o.question_id = ANY(%s)
        """, [q_ids])
        orows = _dictfetchall(cur)

    # Build options/correct maps
    options_by_q = {}
    correct_by_q = {}
    for o in orows:
        options_by_q.setdefault(o["question_id"], []).append(o)
        if o["is_correct"]:
            correct_by_q[o["question_id"]] = o["id"]

    # Grade
    total = len(qrows)
    correct_count = 0
    answered_qids = set(pick_by_q.keys())
    results = []

    for q in qrows:
        qid = q["id"]
        chosen = pick_by_q.get(qid)
        correct = correct_by_q.get(qid)
        is_right = (chosen == correct)
        if is_right:
            correct_count += 1

        opts = options_by_q.get(qid, [])
        correct_text = next((o["text"] for o in opts if o["id"] == correct), "")
        chosen_text  = next((o["text"] for o in opts if o["id"] == chosen), "")

        results.append({
            "question_id": qid,
            "sort_order": q["sort_order"],
            "question": q["text"],
            "chosen_option_id": chosen,
            "chosen_text": chosen_text,
            "is_correct": bool(is_right),
            "correct_option_id": correct,
            "correct_text": correct_text,
            "explanation": q["explanation"] or ""
        })

    wrong_count       = sum(1 for r in results if r["chosen_option_id"] and not r["is_correct"])
    unanswered_count  = total - len(answered_qids)
    score_percent     = round(100.0 * correct_count / max(1, total), 2)

    # Optional duration
    now = timezone.now()
    started_at = None
    duration_seconds = None
    if isinstance(started_at_ms, (int, float)):
        try:
            started_at = timezone.datetime.fromtimestamp(started_at_ms / 1000.0, tz=timezone.utc)
            duration_seconds = int(max(0, (now - started_at).total_seconds()))
        except Exception:
            started_at = None
            duration_seconds = None

    # Insert attempt + answers (guarded by UNIQUE)
    try:
        with connection.cursor() as cur:
            cur.execute("""
                INSERT INTO quiz_attempts
                  (session_id, student_id, started_at, submitted_at, duration_seconds,
                   total_questions, correct_count, wrong_count, unanswered_count, score_percent)
                VALUES
                  (%s, %s, COALESCE(%s, NOW()), %s, %s,
                   %s, %s, %s, %s, %s)
                RETURNING id
            """, [
                session_id, student_id, started_at, now, duration_seconds,
                total, correct_count, wrong_count, unanswered_count, score_percent
            ])
            attempt_id = cur.fetchone()[0]

            for r in results:
                cur.execute("""
                    INSERT INTO quiz_attempt_answers
                      (attempt_id, question_id, chosen_option_id, is_correct)
                    VALUES
                      (%s, %s, %s, %s)
                """, [attempt_id, r["question_id"], r["chosen_option_id"], r["is_correct"]])

    except IntegrityError:
        # Another request snuck in first; treat as already submitted
        with connection.cursor() as cur:
            cur.execute("""
                SELECT id, submitted_at, total_questions, correct_count, score_percent
                FROM quiz_attempts
                WHERE session_id = %s AND student_id = %s
                LIMIT 1
            """, [session_id, student_id])
            a = cur.fetchone()
        return JsonResponse({
            "detail": "Already submitted. Retakes are not allowed for this quiz.",
            "attempt": {
                "attempt_id": a[0],
                "submitted_at": a[1].isoformat(),
                "total": int(a[2]),
                "correct": int(a[3]),
                "score_percent": float(a[4]),
            }
        }, status=409)

    # First submission: return success
    return JsonResponse({
        "session_id": session_id,
        "attempt": {
            "attempt_id": attempt_id,
            "submitted_at": now.isoformat(),
            "duration_seconds": duration_seconds,
        },
        "total": total,
        "correct": correct_count,
        "score_percent": score_percent,
        "results": results
    }, status=200)







@login_required
@require_GET
def api_popquiz_status(request):
    """
    GET /api/popquiz/status/?date=YYYY-MM-DD
    Returns, for the logged-in student, attempt status for all quiz sessions
    for their class on that day.

    Payload:
    {
      "date": "2025-10-04",
      "sessions": [
        {
          "session_id": 1,
          "subject_id": 2,
          "topic_id": 2,
          "attempted": true,
          "score_percent": 80.0
        },
        ...
      ]
    }
    """
    date_str = request.GET.get("date")
    if not date_str:
        date_str = timezone.localdate().isoformat()

    try:
        quiz_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return JsonResponse({"detail": "Invalid 'date' (YYYY-MM-DD)."}, status=400)

    user_id = request.user.id

    with connection.cursor() as cur:
        # student -> (student_id, class_id)
        cur.execute("""
            SELECT id, school_class_id
            FROM students
            WHERE user_id=%s
            LIMIT 1
        """, [user_id])
        row = cur.fetchone()
        if not row:
            return JsonResponse({"detail": "Student record not found."}, status=404)
        student_id, class_id = row

        # all sessions for this class & date, with attempt (if any)
        cur.execute("""
            SELECT
              qs.id AS session_id,
              qs.subject_id,
              qs.topic_id,
              COALESCE(qa.id IS NOT NULL, FALSE) AS attempted,
              qa.score_percent
            FROM quiz_sessions qs
            LEFT JOIN quiz_attempts qa
              ON qa.session_id = qs.id
             AND qa.student_id = %s
            WHERE qs.school_class_id = %s
              AND qs.date = %s
            ORDER BY qs.id ASC
        """, [student_id, class_id, quiz_date])
        sessions = _dictfetchall(cur)

    return JsonResponse({
        "date": quiz_date.isoformat(),
        "sessions": sessions,
    }, status=200)












# from datetime import date
# from calendar import monthrange
# from django.http import JsonResponse, Http404
# from django.shortcuts import render
# from django.utils import timezone
# from django.db.models import Count
# from django.urls import reverse
# # from django.utils.text import slugify
# from django.template.loader import get_template
# from django.template import TemplateDoesNotExist
# from django.views.decorators.cache import cache_page

# from .models import Topic, Subject, Chapter

# def student_schedule(request):
#     """
#     Page with calendar (left) + topics list (right).
#     JS fetches data; server enforces lock rules by date.
#     """
#     return render(request, "topics/student_schedule.html")

# def topics_for_date(request):
#     """
#     GET /api/topics/?date=YYYY-MM-DD
#     - Future dates => {"locked": True, "topics": []}
#     - Today/past   => {"locked": False, "topics": [{"title": "..."}]}
#     """
#     qdate = request.GET.get("date")
#     try:
#         selected = date.fromisoformat(qdate) if qdate else timezone.localdate()
#     except Exception:
#         selected = timezone.localdate()

#     today = timezone.localdate()
#     if selected > today:
#         return JsonResponse({"date": str(selected), "topics": [], "locked": True})
    
#     topics = (
#         Topic.objects
#         .select_related("chapter")
#         .filter(scheduled_date=selected)
#         .order_by("title")
#     )

#     payload = []
#     for t in topics:
#         deep_url = None
#         if t.chapter and t.chapter.is_active:
#             # ensure the template exists & is safe
#             tpl = t.chapter.template_path.strip()
#             if tpl.startswith("chapters/") and ".." not in tpl and not tpl.endswith("/"):
#                 try:
#                     get_template(tpl)
#                     deep_url = reverse("chapter", args=[t.chapter.slug])
#                 except TemplateDoesNotExist:
#                     deep_url = None
#         payload.append({"title": (t.title or "").strip(), "deep_dive_url": deep_url})
    
#     # # Title -> chapter slug map
#     # title_to_slug = {
#     #     "introduction-to-real-numbers": "coordinate-geometry",
#     # }

#     # # qs = Topic.objects.filter(scheduled_date=selected).order_by("title")
#     # # payload = [{"title": t.title} for t in qs]
#     # # return JsonResponse({"date": str(selected), "topics": payload, "locked": False})

#     # # Normalize the title with slugify and allow exact OR prefix match.
#     # This covers "Introduction to Real Numbers", "Introduction to Real Numbers - Part 1", etc.
#     # TARGET = "introduction-to-real-numbers"
#     # payload = []
#     # for t in Topic.objects.filter(scheduled_date=selected).order_by("title"):
#     #     raw_title = (t.title or "").strip()
#     #     norm = slugify(raw_title)

#     #     deep_url = None
#     #     if norm == TARGET or norm.startswith(TARGET + "-"):
#     #         # Map to the Coordinate Geometry chapter page
#     #         deep_url = reverse("chapter", args=["coordinate-geometry"])

#     #     payload.append({
#     #         "title": raw_title,
#     #         "deep_dive_url": deep_url,
#     #     })



#     return JsonResponse({"date": str(selected), "topics": payload, "locked": False})

# def calendar_for_month(request):
#     """
#     GET /api/calendar/?year=YYYY&month=MM
#     Returns { day: count } for dates in that month that have topics.
#     Used to render small dots under days on the calendar.
#     """
#     try:
#         year = int(request.GET.get("year"))
#         month = int(request.GET.get("month"))
#     except (TypeError, ValueError):
#         today = timezone.localdate()
#         year, month = today.year, today.month

#     first_day = date(year, month, 1)
#     last_day = date(year, month, monthrange(year, month)[1])

#     counts = (
#         Topic.objects
#         .filter(scheduled_date__range=(first_day, last_day))
#         .values("scheduled_date")
#         .annotate(n=Count("id"))
#     )

#     # result = { d["scheduled_date"].day: d["n"] for d in counts }
#     # return JsonResponse({"year": year, "month": month, "days": result})
#     return JsonResponse({
#         "year": year, "month": month,
#         "days": {row["scheduled_date"].day: row["n"] for row in counts},
#     })




# @cache_page(60 * 5)  # cache the rendered chapter for 5 minutes
# def chapter(request, slug):
#     """
#     /chapters/<slug>/
#     Only renders active chapters; verifies template path is safe and exists.
#     """
#     try:
#         ch = Chapter.objects.get(slug=slug, is_active=True)
#     except Chapter.DoesNotExist:
#         raise Http404("Chapter not found.")

#     tpl = (ch.template_path or "").strip()
#     if not tpl.startswith("chapters/") or ".." in tpl or tpl.endswith("/"):
#         raise Http404("Invalid chapter template path.")
#     try:
#         get_template(tpl)
#     except TemplateDoesNotExist:
#         raise Http404("Chapter template missing.")

#     return render(request, tpl, {"chapter": ch})

# # # NEW: render a chapter page by slug
# # def chapter(request, slug: str):
# #     # Only allow slugs we know about (avoid template path probing)
# #     slug_to_template = {
# #         "coordinate-geometry": "chapters/coordinate_geometry.html",
# #     }
# #     tpl = slug_to_template.get(slug)
# #     if not tpl:
# #         raise Http404("Chapter not found.")
# #     return render(request, tpl)