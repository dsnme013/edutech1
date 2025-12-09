# core/views.py
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
import json
from django.urls import reverse
from django.db import connection


def _has_row(sql, params):
    with connection.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone() is not None


def login_page(request):
    # If you also serve your fancy landing page as index, you can skip this
    return render(request, "core/login.html")

# def login_api(request):
#     """
#     AJAX endpoint used by your modal.
#     Expects POST: admission_number, password
#     Returns JSON {ok:bool, redirect:str|None, error:str|None}
#     """
#     if request.method != "POST":
#         return HttpResponseBadRequest("POST required")

#     adm = request.POST.get("admission_number", "").strip()
#     pw = request.POST.get("password", "")

#     user = authenticate(request, username=adm, password=pw)
#     if user is None:
#         return JsonResponse({"ok": False, "error": "Invalid admission number or password."}, status=401)

#     login(request, user)
#     return JsonResponse({"ok": True, "redirect": "/schedule/"})


@csrf_exempt
@require_POST
def api_login(request):
    """
    Accepts JSON or form data:
      { "admission_number": "...", "password": "..." }
    Returns JSON and never returns None.
    """
    # Parse body safely
    data = {}
    if request.body:
        try:
            data = json.loads(request.body.decode("utf-8"))
        except Exception:
            # not JSON, will fall back to POST
            pass

    admission_number = data.get("admission_number") or request.POST.get("admission_number") \
                       or data.get("username") or request.POST.get("username")
    password = data.get("password") or request.POST.get("password")

    if not admission_number or not password:
        return JsonResponse({"ok": False, "error": "missing_credentials"}, status=400)

    # Try custom credential first, then fallback to username
    user = authenticate(request, admission_number=admission_number, password=password)
    if user is None:
        user = authenticate(request, username=admission_number, password=password)

    if user is None:
        return JsonResponse({"ok": False, "error": "invalid_credentials"}, status=401)

    login(request, user)
    redirect_to = request.GET.get("next") or "/"
    return JsonResponse({"ok": True, "redirect": redirect_to})

##############################################################################
# @csrf_exempt
# @require_POST
# def api_login(request):
#     if request.method != "POST":
#         return JsonResponse({"error": "POST required"}, status=405)

#     try:
#         payload = json.loads(request.body.decode("utf-8"))
#     except Exception:
#         payload = {}

#     admission_number = payload.get("admission_number")
#     password = payload.get("password")
#     # remember_me = payload.get("remember_me") == "on"

#     user = authenticate(request, admission_number=admission_number, password=password)
#     if user is None:
#         return JsonResponse({"ok": False, "message": "Invalid admission number or password"}, status=401)

#############################################################################################################


# @require_POST
# @csrf_exempt  # keep if you're not sending CSRF; remove if you do
# def api_login(request):
#     import json
#     from django.contrib.auth import authenticate, login
#     from .models import Student

#     data = json.loads(request.body.decode("utf-8"))
#     admission_number = (data.get("admission_number") or "").strip()
#     password = data.get("password") or ""
#     if not admission_number or not password:
#         return JsonResponse({"ok": False, "error": "Missing credentials"}, status=401)

#     try:
#         student = Student.objects.select_related("user", "school_class").get(admission_number=admission_number)
#     except Student.DoesNotExist:
#         return JsonResponse({"ok": False, "error": "Invalid admission number or password"}, status=401)

#     user = authenticate(request, username=student.user.username, password=password)
#     if not user:
#         return JsonResponse({"ok": False, "error": "Invalid admission number or password"}, status=401)

#     login(request, user)
#     return JsonResponse({"ok": True, "redirect": "/"}, status=200)




@login_required
def after_login_redirect(request):
    uid = request.user.id
    if _has_row("SELECT 1 FROM teachers WHERE user_id=%s AND is_active=TRUE LIMIT 1", [uid]):
        return redirect("teacher_dashboard_page")
    if _has_row("SELECT 1 FROM students WHERE user_id=%s LIMIT 1", [uid]):
        return redirect("student-home")   # change to your actual student route name
    return redirect("logout")


@csrf_exempt
def api_logout(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    logout(request)
    return JsonResponse({"ok": True, "redirect": "/login/"})

# def logout_view(request):
#     logout(request)
#     return redirect("/")



@login_required
def whoami(request):
    s = getattr(request.user, "student", None)
    return JsonResponse({
        "username": request.user.username,
        "full_name": s.full_name if s else "",
        "admission_number": s.admission_number if s else "",
        "school_class_id": s.school_class_id if s else None,
    })



@csrf_exempt
def api_teacher_login(request):
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "POST required"}, status=405)

    try:
        data = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"ok": False, "error": "Invalid JSON"}, status=400)

    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username or not password:
        return JsonResponse({"ok": False, "error": "Missing credentials"}, status=400)

    user = authenticate(request, username=username, password=password)
    if not user:
        return JsonResponse({"ok": False, "error": "Invalid credentials"}, status=401)

    login(request, user)
    return JsonResponse({"ok": True})