# teacher/urls.py
from django.urls import path
from . import views
from . import views_quiz

urlpatterns = [
    # Page
    path("dashboard/", views.dashboard_page, name="teacher_dashboard_page"),

    # API
    # path("api/teacher/dashboard/", views.api_teacher_dashboard, name="api_teacher_dashboard"),
    path("api/dashboard/", views.api_teacher_dashboard, name="api_teacher_dashboard"),

    # existing teacher dashboard endpoints...
    path("quizzes/new/", views_quiz.quiz_create_page, name="teacher_quiz_create_page"),

    # APIs for the Create-Quiz flow
    # path("api/teacher/catalog/", views_quiz.api_teacher_catalog, name="api_teacher_catalog"),
    # path("api/teacher/quizzes/generate/", views_quiz.api_teacher_quiz_generate, name="api_teacher_quiz_generate"),
    # path("api/teacher/quizzes/publish/", views_quiz.api_teacher_quiz_publish, name="api_teacher_quiz_publish"),
    path("api/catalog/", views_quiz.api_teacher_catalog, name="api_teacher_catalog"),
    path("api/quizzes/generate/", views_quiz.api_teacher_quiz_generate, name="api_teacher_quiz_generate"),
    path("api/quizzes/publish/", views_quiz.api_teacher_quiz_publish, name="api_teacher_quiz_publish"),
    

    path('annual-schedule/classes-and-subjects/', views.get_classes_and_subjects, name='get_classes_and_subjects'),

    #  path(
    #     "grade-assignments/",
    #     views.grade_assignments_page,
    #     name="teacher_grade_assignments_page",
    # ),
    # Step A – pick class & subject
    path(
        "grade-assignments/",
        views.grade_pairs_page,
        name="teacher_grade_pairs_page",
    ),

    # Step B – assignments for that class+subject
    path(
        "grade-assignments/class/<int:class_id>/subject/<int:subject_id>/",
        views.grade_assignments_page,
        name="teacher_grade_assignments_page",
    ),

    # Step C – students for one assignment
    path(
        "grade-assignments/assignment/<int:assignment_id>/students/",
        views.grade_students_page,
        name="teacher_grade_students_page",
    ),

    # Step D – one submission detail
    path(
        "grade-assignments/submission/<int:submission_id>/",
        views.grade_submission_page,
        name="teacher_grade_submission_page",
    ),

]


# # teachers/urls.py
# from django.urls import path
# from . import views

# urlpatterns = [
#     path("teacher/", views.teacher_home, name="teacher_home"),

#     # APIs
#     path("api/teacher/dashboard/", views.api_teacher_dashboard, name="api_teacher_dashboard"),
#     path("api/teacher/schedule/", views.api_teacher_schedule_today, name="api_teacher_schedule_today"),
# ]
