from django.urls import path, include
from . import views
from . import views_popquiz 

urlpatterns = [
    path("api/popquiz/", views.api_popquiz, name="api-popquiz"),
    path("api/popquiz/submit/", views.api_popquiz_submit, name="api-popquiz-submit"),
    # path("api/quiz/extra/", views_popquiz.api_extra_sessions, name="api_quiz_extra"),
    path("api/popquiz/status/", views_popquiz.api_popquiz_status, name="api_popquiz_status"),
    path("api/quiz/session/<int:session_id>/", views_popquiz.api_quiz_session_detail, name="api_quiz_session_detail"),
    path("api/quiz/session/<int:session_id>/submit/", views_popquiz.api_quiz_session_submit, name="api_quiz_session_submit"),

    # path("api/quiz/session/<int:session_id>/", views_popquiz.api_quiz_session, name="api_quiz_session"),
    # path("api/quiz/session/<int:session_id>/submit/", views_popquiz.api_quiz_submit, name="api_quiz_submit"),
    # path("api/popquiz/status/", views.api_popquiz_status, name="api-popquiz-status"),
    #  path("api/popquiz/status/", views_popquiz.api_popquiz_status, name="api_popquiz_status"),
    path("student/home/", views.student_home_page, name="student-home"),
    # path("", views.student_schedule, name="student-schedule"),
    path("schedule/", views.student_schedule, name="student-schedule"),
    path("api/schedule/", views.schedule_for_date, name="schedule-for-date"),
    path("api/topics/", views.topics_for_date, name="topics-for-date"),
    path("api/calendar/", views.calendar_for_month, name="calendar-for-month"),  # marks days that have topics
    # NEW: chapter pages
    # path("chapters/<slug:slug>/", views.chapter, name="chapter"),
    # path('chapters/<slug:slug>/<int:class_id>/', views.chapter, name='chapter'),
    path('chapters/<int:class_id>/<slug:slug>/', views.chapter, name='chapter'),
    path('api/schedule/<int:class_id>/', views.schedule_for_date, name='schedule_for_date'),


    path('calendar/', include('calendar_app.urls')),

 
    # path('', include('topics.urls')),
    
]
