# teacher/views.py
from datetime import date
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from .models import SchoolClass, Subject


def dictfetchall(cur):
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]

@never_cache
@login_required
def dashboard_page(request):
    """
    Serves: teacher/templates/teacher/dashboard.html
    Your static JS and CSS are already pointed in that file.
    """
    return render(request, "teacher/dashboard.html")


def _get_teacher_and_scope(user_id):
    """
    Resolve teacher_id, and the lists of class_ids and subject_ids
    assigned to this teacher via teaching_assignments.
    Returns (teacher_id, class_ids, subject_ids).
    """
    with connection.cursor() as cur:
        cur.execute("""
            SELECT t.id
            FROM teachers t
            WHERE t.user_id = %s
            LIMIT 1
        """, [user_id])
        row = cur.fetchone()
        if not row:
            return None, [], []

        teacher_id = row[0]

        cur.execute("""
            SELECT school_class_id, subject_id
            FROM teaching_assignments
            WHERE teacher_id = %s
        """, [teacher_id])
        scope = cur.fetchall()

    class_ids = sorted({r[0] for r in scope})
    subject_ids = sorted({r[1] for r in scope})
    return teacher_id, class_ids, subject_ids





@login_required
@require_GET
def api_teacher_dashboard(request):
    """
    Returns one JSON object:

    {
      "metrics": {
        "active_students": 127,
        "classes_today": 6,
        "assignments_to_review": 23,
        "class_average_percent": 94,
        "streak_days": 15
      },
      "today_schedule": [
        {"class_code":"11", "subject_name":"Mathematics", "start_time":"09:00:00", "end_time":"09:50:00", "status":"completed", "room": null, "topic_title": null},
        ...
      ],
      "spotlight": [
        {"student_id": 321, "student_name":"Arjun Reddy", "avg_score": 67.4},
        ...
      ]
    }
    """
    user_id = request.user.id
    teacher_id, class_ids, subject_ids = _get_teacher_and_scope(user_id)
    if not teacher_id:
        return JsonResponse({"detail": "No teacher profile found."}, status=404)

    # Convert Python weekday (Mon=0..Sun=6) → our DB scheme (Sun=0..Sat=6)
    py_weekday = date.today().weekday()      # Mon=0
    db_weekday = (py_weekday + 1) % 7        # Sun=0

    metrics = {
        "active_students": 0,
        "classes_today": 0,
        "assignments_to_review": 0,
        "class_average_percent": None,
        "streak_days": 0,  # TODO: wire your own streak logic later
    }

    today_schedule = []
    spotlight = []

    # If the teacher has no scope, return zeros
    if not class_ids:
        return JsonResponse({"metrics": metrics, "today_schedule": today_schedule, "spotlight": spotlight}, status=200)

    with connection.cursor() as cur:
        # ---- metrics: active students across the teacher's classes
        cur.execute("""
            SELECT COUNT(*)
            FROM students
            WHERE school_class_id = ANY(%s)
        """, [class_ids])
        metrics["active_students"] = cur.fetchone()[0] or 0

        # ---- metrics: classes today (class_periods)
        cur.execute("""
            SELECT COUNT(*)
            FROM class_periods
            WHERE teacher_id = %s AND weekday = %s
        """, [teacher_id, db_weekday])
        metrics["classes_today"] = cur.fetchone()[0] or 0

        # ---- metrics: assignments to review (submitted)
        cur.execute("""
            SELECT COUNT(*)
            FROM assignment_submissions asub
            JOIN assignments a ON a.id = asub.assignment_id
            WHERE asub.status = 'submitted'
              AND a.school_class_id = ANY(%s)
              AND a.subject_id      = ANY(%s)
        """, [class_ids, subject_ids])
        metrics["assignments_to_review"] = cur.fetchone()[0] or 0

        # ---- metrics: class average (graded total_score). Treat total_score as percentage if you already store as 0..100.
        cur.execute("""
            SELECT AVG(asub.total_score)
            FROM assignment_submissions asub
            JOIN assignments a ON a.id = asub.assignment_id
            WHERE asub.status = 'graded'
              AND asub.total_score IS NOT NULL
              AND a.school_class_id = ANY(%s)
              AND a.subject_id      = ANY(%s)
        """, [class_ids, subject_ids])
        row = cur.fetchone()
        metrics["class_average_percent"] = float(row[0]) if row and row[0] is not None else None

        # ---- today_schedule (with status completed/ongoing/upcoming by comparing time)
        cur.execute("""
            SELECT
              sc.code AS class_code,
              s.name  AS subject_name,
              cp.start_time,
              cp.end_time,
              CASE
                WHEN CURRENT_TIME > cp.end_time THEN 'completed'
                WHEN CURRENT_TIME >= cp.start_time AND CURRENT_TIME <= cp.end_time THEN 'ongoing'
                ELSE 'upcoming'
              END AS status
            FROM class_periods cp
            JOIN school_classes sc ON sc.id = cp.school_class_id
            JOIN subjects s       ON s.id  = cp.subject_id
            WHERE cp.teacher_id = %s
              AND cp.weekday    = %s
            ORDER BY cp.start_time ASC
        """, [teacher_id, db_weekday])
        for class_code, subject_name, start_t, end_t, status in cur.fetchall():
            today_schedule.append({
                "class_code": class_code,
                "subject_name": subject_name,
                "start_time": start_t.strftime("%H:%M:%S"),
                "end_time": end_t.strftime("%H:%M:%S"),
                "status": status,
                "room": None,          # your design removed room; keep null so the JS is happy
                "topic_title": None,   # optionally join your 'topics' or 'schedule' table later
            })

        # ---- spotlight (students needing support): lowest average over graded submissions in the teacher scope
        # Uses auth_user name via students.user_id. Adjust fields if you store names elsewhere.
        cur.execute("""
            SELECT st.id AS student_id,
                   COALESCE(NULLIF(TRIM(CONCAT(au.first_name,' ',au.last_name)), ''),
                            NULLIF(au.first_name, ''),
                            au.username,
                            CONCAT('Student ', st.id)) AS student_name,
                   AVG(asub.total_score) AS avg_score
            FROM assignment_submissions asub
            JOIN assignments a   ON a.id = asub.assignment_id
            JOIN students st     ON st.id = asub.student_id
            LEFT JOIN auth_user au ON au.id = st.user_id
            WHERE asub.status = 'graded'
              AND asub.total_score IS NOT NULL
              AND a.school_class_id = ANY(%s)
              AND a.subject_id      = ANY(%s)
            GROUP BY st.id, au.first_name, au.last_name, au.username
            HAVING COUNT(*) >= 1
            ORDER BY AVG(asub.total_score) ASC
            LIMIT 3
        """, [class_ids, subject_ids])
        for sid, sname, avgscore in cur.fetchall():
            spotlight.append({
                "student_id": sid,
                "student_name": sname,
                "avg_score": float(avgscore) if avgscore is not None else None
            })

    return JsonResponse({
        "metrics": metrics,
        "today_schedule": today_schedule,
        "spotlight": spotlight
    }, status=200)


# @login_required
# def get_classes_and_subjects(request):
#     """Fetch all classes and subjects taught by the logged-in teacher."""
#     user = request.user  # Logged-in user
#     teacher_id = user.id  # Assuming the teacher is linked to the user model
    
#     # Fetch classes and subjects for the teacher based on the teacher_id from teaching_assignments
#     with connection.cursor() as cur:
#         # Get the class IDs and codes for this teacher
#         cur.execute("""
#             SELECT sc.id, sc.code
#             FROM teaching_assignments ta
#             JOIN school_classes sc ON sc.id = ta.school_class_id
#             WHERE ta.teacher_id = %s
#         """, [teacher_id])
#         classes = dictfetchall(cur)

#         # Get the subject IDs and names for this teacher
#         cur.execute("""
#             SELECT s.id, s.name, s.school_class_id
#             FROM teaching_assignments ta
#             JOIN subjects s ON s.id = ta.subject_id
#             WHERE ta.teacher_id = %s
#         """, [teacher_id])
#         subjects = dictfetchall(cur)

#     return JsonResponse({'classes': classes, 'subjects': subjects})

# @login_required
# def get_classes_and_subjects(request):
#     user_id = request.user.id
#     teacher_id, class_ids, subject_ids = _get_teacher_and_scope(user_id)

#     if not teacher_id:
#         return JsonResponse({"classes": [], "subjects": []}, status=200)

#     # Filter by IDs from teaching_assignments
#     classes = SchoolClass.objects.filter(id__in=class_ids).order_by("code")
#     subjects = Subject.objects.filter(id__in=subject_ids).order_by("name")

#     class_data = [{"id": c.id, "code": c.code} for c in classes]
#     subject_data = [{"id": s.id, "name": s.name} for s in subjects]

#     return JsonResponse({"classes": class_data, "subjects": subject_data}, status=200)

@login_required
def get_classes_and_subjects(request):
    """
    Return all (class, subject) pairs this teacher teaches.

    JSON:
    {
      "pairs": [
        {"class_id": 1, "class_code": "11", "subject_id": 3, "subject_name": "Physics"},
        ...
      ]
    }
    """
    user_id = request.user.id

    # Step 1: find teacher_id from auth user
    with connection.cursor() as cur:
        cur.execute("""
            SELECT t.id
            FROM teachers t
            WHERE t.user_id = %s
            LIMIT 1
        """, [user_id])
        row = cur.fetchone()

    if not row:
        return JsonResponse({"pairs": []})

    teacher_id = row[0]

    # Step 2: fetch class/subject pairs from teaching_assignments
    with connection.cursor() as cur:
        cur.execute("""
            SELECT
                sc.id   AS class_id,
                sc.code AS class_code,
                s.id    AS subject_id,
                s.name  AS subject_name
            FROM teaching_assignments ta
            JOIN school_classes sc ON sc.id = ta.school_class_id
            JOIN subjects      s  ON s.id = ta.subject_id
            WHERE ta.teacher_id = %s
            ORDER BY sc.code, s.name
        """, [teacher_id])
        rows = cur.fetchall()

    pairs = [
        {
            "class_id":    r[0],
            "class_code":  r[1],
            "subject_id":  r[2],
            "subject_name": r[3],
        }
        for r in rows
    ]

    return JsonResponse({"pairs": pairs})




@login_required
def grade_pairs_page(request):
    """Step A – show subject–class buttons."""
    return render(request, "teacher/grade_pairs.html")


@login_required
def grade_assignments_page(request, class_id: int, subject_id: int):
    """Step B – assignments list for a class+subject."""
    context = {
        "class_id": class_id,
        "subject_id": subject_id,
    }
    return render(request, "teacher/grade_assignments_list.html", context)


@login_required
def grade_students_page(request, assignment_id: int):
    """Step C – list students (submissions) for one assignment."""
    return render(
        request,
        "teacher/grade_students_list.html",
        {"assignment_id": assignment_id},
    )


@login_required
def grade_submission_page(request, submission_id: int):
    """Step D – detailed grading for one submission."""
    from django.conf import settings

    return render(
        request,
        "teacher/grade_submission_detail.html",
        {
            "submission_id": submission_id,
            "MEDIA_URL": getattr(settings, "MEDIA_URL", "/media/"),
        },
    )











































# # teachers/views.py
# from datetime import date
# from django.contrib.auth.decorators import login_required
# from django.db import connection
# from django.http import JsonResponse
# from django.shortcuts import render
# from django.views.decorators.http import require_GET

# from .models import Teacher

# def _get_teacher_and_ids(user):
#     """
#     Resolve the Teacher row and the lists of class_ids and subject_ids
#     the teacher teaches (from teaching_assignments).
#     """
#     with connection.cursor() as cur:
#         cur.execute("""
#             SELECT t.id
#             FROM teachers t
#             WHERE t.user_id = %s
#             LIMIT 1
#         """, [user.id])
#         row = cur.fetchone()
#         if not row:
#             return None, [], []
#         teacher_id = row[0]

#         cur.execute("""
#             SELECT school_class_id, subject_id
#             FROM teaching_assignments
#             WHERE teacher_id = %s
#         """, [teacher_id])
#         pairs = cur.fetchall()
#     class_ids = sorted(set(p[0] for p in pairs))
#     subject_ids = sorted(set(p[1] for p in pairs))
#     return teacher_id, class_ids, subject_ids

# @login_required
# def teacher_home(request):
#     """
#     Page shell — the UI loads data via fetch() from our APIs.
#     """
#     # show teacher name in the header if you like
#     teacher = Teacher.objects.filter(user_id=request.user.id).first()
#     ctx = {"teacher_name": (teacher.full_name if teacher else request.user.get_username())}
#     return render(request, "teachers/home.html", ctx)

# @login_required
# @require_GET
# def api_teacher_dashboard(request):
#     """
#     Returns key metrics for the teacher's dashboard:
#       - active_students (in the teacher's classes)
#       - classes_today (# periods today)
#       - assignments_to_review (# submissions in 'submitted' state in the teacher's classes/subjects)
#       - class_average (simple average of graded submission total_score; if none, null)
#     """
#     teacher_id, class_ids, subject_ids = _get_teacher_and_ids(request.user)
#     if not teacher_id:
#         return JsonResponse({"detail": "No teacher profile found."}, status=404)

#     # weekday 0..6, like our table spec
#     today = date.today()
#     weekday = today.weekday()  # 0 = Monday; our DB uses 0=Sun, 6=Sat
#     # Convert python weekday (Mon=0..Sun=6) → our 0..6 (Sun..Sat)
#     db_weekday = (weekday + 1) % 7  # Mon(0)->1, ..., Sun(6)->0

#     res = {
#         "active_students": 0,
#         "classes_today": 0,
#         "assignments_to_review": 0,
#         "class_average": None,
#         "streak_days": 0,  # you can extend later
#     }

#     if not class_ids:
#         return JsonResponse(res)

#     with connection.cursor() as cur:
#         # Active students across all the teacher's classes
#         cur.execute("""
#             SELECT COUNT(*) 
#             FROM students 
#             WHERE school_class_id = ANY(%s)
#         """, [class_ids])
#         res["active_students"] = cur.fetchone()[0] or 0

#         # Classes today from class_periods
#         cur.execute("""
#             SELECT COUNT(*)
#             FROM class_periods
#             WHERE teacher_id = %s
#               AND weekday = %s
#         """, [teacher_id, db_weekday])
#         res["classes_today"] = cur.fetchone()[0] or 0

#         # Assignments to review = submissions 'submitted' in teacher's classes/subjects
#         # Join assignments -> subjects+classes to constrain
#         cur.execute("""
#             SELECT COUNT(*)
#             FROM assignment_submissions asub
#             JOIN assignments a ON a.id = asub.assignment_id
#             WHERE asub.status = 'submitted'
#               AND a.school_class_id = ANY(%s)
#               AND a.subject_id      = ANY(%s)
#         """, [class_ids, subject_ids])
#         res["assignments_to_review"] = cur.fetchone()[0] or 0

#         # Simple class average from graded submissions (total_score)
#         # (If you have max_points normalization, adjust accordingly.)
#         cur.execute("""
#             SELECT AVG(asub.total_score)
#             FROM assignment_submissions asub
#             JOIN assignments a ON a.id = asub.assignment_id
#             WHERE asub.status = 'graded'
#               AND asub.total_score IS NOT NULL
#               AND a.school_class_id = ANY(%s)
#               AND a.subject_id      = ANY(%s)
#         """, [class_ids, subject_ids])
#         avg_row = cur.fetchone()
#         res["class_average"] = float(avg_row[0]) if (avg_row and avg_row[0] is not None) else None

#     return JsonResponse(res, status=200)

# @login_required
# @require_GET
# def api_teacher_schedule_today(request):
#     """
#     Returns today's periods (start/end) with class code & subject name.
#     """
#     teacher_id, _, _ = _get_teacher_and_ids(request.user)
#     if not teacher_id:
#         return JsonResponse({"detail": "No teacher profile found."}, status=404)

#     today = date.today()
#     weekday = today.weekday()           # 0..6 (Mon..Sun)
#     db_weekday = (weekday + 1) % 7      # shift to 0..6 (Sun..Sat)

#     with connection.cursor() as cur:
#         cur.execute("""
#             SELECT
#               sc.code AS class_code,
#               sub.name AS subject_name,
#               cp.start_time,
#               cp.end_time
#             FROM class_periods cp
#             JOIN school_classes sc ON sc.id = cp.school_class_id
#             JOIN subjects sub      ON sub.id = cp.subject_id
#             WHERE cp.teacher_id = %s
#               AND cp.weekday = %s
#             ORDER BY cp.start_time
#         """, [teacher_id, db_weekday])
#         rows = cur.fetchall()

#     items = [{
#         "class_code": r[0],
#         "subject_name": r[1],
#         "start_time": r[2].strftime("%H:%M"),
#         "end_time": r[3].strftime("%H:%M"),
#     } for r in rows]

#     return JsonResponse(items, safe=False, status=200)
