from django.contrib import admin
from django.urls import path, include
from django.views.generic import TemplateView
from django.contrib.auth import views as auth_views
from core import views as core_views
from topics import views as topic_views
from core.views import after_login_redirect
# from django.contrib.auth.views import LogoutView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("topics.urls")),

    # Public home (your “main home” page with modal login)
    path("", TemplateView.as_view(template_name="auth/login.html"), name="public-home"),

    # Django auth (username/password pages; used if you hit /accounts/login/)
    path("accounts/", include("django.contrib.auth.urls")),

    # Unified post-login router (decides teacher vs student)
    path("after-login/", core_views.after_login_redirect, name="after_login_redirect"),

    # NEW: student home (post-login landing)
    # path("home/", topic_views.student_home_page, name="student-home"),
    path("student/home/", topic_views.student_home_page, name="student-home"),

    path("login/", auth_views.LoginView.as_view(template_name="auth/login.html"), name="login"),
    # path("logout/", auth_views.LogoutView.as_view(next_page="home"), name="logout"),
    path("logout/", auth_views.LogoutView.as_view(next_page="public-home"), name="logout"),
    path("api/login/", core_views.api_login, name="api_login"),
    path("api/logout/", core_views.api_logout, name="api_logout"),


    # path("api/student/register/", core.views.api_student_register, name="api-student-register"),
    # path("api/teacher/register/", core.views.api_teacher_register, name="api-teacher-register"),

    # Main schedule page after login
    path("schedule/", topic_views.student_schedule, name="student-schedule"),
    path("api/teacher-login/", core_views.api_teacher_login, name="api-teacher-login"),  # teacher (username)


    # APIs (class comes from logged-in student, not URL)
    path("api/schedule/", topic_views.schedule_for_date, name="schedule-for-date"),
    path("api/topics/", topic_views.topics_for_date, name="topics-for-date"),
    path("api/calendar/", topic_views.calendar_for_month, name="calendar-for-month"),

    # Deep dive
    # path("chapters/<int:class_id>/<slug:slug>/", topic_views.chapter, name="chapter"),
    path('chapters/<int:class_id>/<slug:slug>/', topic_views.chapter, name='chapter'),
    path('api/schedule/<int:class_id>/', topic_views.schedule_for_date, name='schedule_for_date'),
    path("", TemplateView.as_view(template_name="landing.html"), name="public-home"),
    # # path("", TemplateView.as_view(template_name="home.html"), name="home"),  # your big landing HTML
    
    path('core/', include('core.urls')),  # Core app with 'core/' prefix
    path('assignments/', include('assignments.urls')),  # Assignments app with 'assignments/' prefix
    path('teacher/', include('teacher.urls')),  # Teacher app with 'teacher/' prefix
    path("", include("calendar_app.urls")), 

    # path("", include("core.urls")),
    # path("", include("assignments.urls")),
    # path("", include("teacher.urls")), 
    # path("calendar/", include("calendar_app.urls")), 
    # path('teacher/', include('calendar_app.urls')),

]


# urlpatterns = [
#     # Public home (main landing with modal logins)
#     path("", TemplateView.as_view(template_name="login.html"), name="public-home"),

#     # Student home (post-login dashboard)
#     path("student/home/", topic_views.student_home_page, name="student-home"),

#     # Schedule page (student)
#     path("schedule/", topic_views.student_schedule, name="student-schedule"),

#     # Auth endpoints (API-driven login; logout via Django auth view)
#     path("api/login/", core_views.api_login, name="api-login"),
#     path("api/logout/", core_views.api_logout, name="api-logout"),
#     path("api/teacher-login/", core_views.api_teacher_login, name="api-teacher-login"),

#     # Optional: expose a template route for /login/ too (same public home)
#     path("login/", TemplateView.as_view(template_name="login.html"), name="login"),

#     # Make sure logout returns to the public landing page
#     path("logout/", auth_views.LogoutView.as_view(next_page="public-home"), name="logout"),

#     # Data APIs (class is inferred from the logged-in student)
#     path("api/schedule/", topic_views.schedule_for_date, name="schedule-for-date"),
#     path("api/topics/", topic_views.topics_for_date, name="topics-for-date"),
#     path("api/calendar/", topic_views.calendar_for_month, name="calendar-for-month"),

#     # Deep dive chapters (kept as-is)
#     path("chapters/<int:class_id>/<slug:slug>/", topic_views.chapter, name="chapter"),

#     # Other app routes (mount under a prefix so they don't capture "/")
#     path("core/", include("core.urls")),
#     path("topics/", include("topics.urls")),

#     # Admin
#     path("admin/", admin.site.urls),
# ]
