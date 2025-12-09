from django.urls import path
from . import views
from . import views_quiz  # new student-facing quiz APIs
from . import views_teacher

urlpatterns = [
    # Pages
    path("", views.assignments_page, name="assignments_page"),
    path("<int:assignment_id>/", views.assignment_detail_page, name="assignment_detail_page"),

    # APIs
    path("api/", views.api_assignments_for_student, name="api_assignments_for_student"),
    path("api/<int:assignment_id>/", views.api_assignment_detail, name="api_assignment_detail"),
    path("api/<int:assignment_id>/answers/<int:question_id>/upload/", views.api_upload_answer, name="api_upload_answer"),
    path("api/<int:assignment_id>/finalize/", views.api_finalize_assignment, name="api_finalize_assignment"),

    path("api/quiz/exists/", views_quiz.api_quiz_exists_for_date_subject, name="api_quiz_exists_for_date_subject"),
    path("api/quiz/session/<int:session_id>/", views_quiz.api_quiz_session_detail, name="api_quiz_session_detail"),
    path("api/quiz/session/<int:session_id>/submit/", views_quiz.api_quiz_session_submit, name="api_quiz_session_submit"),
    path("api/assignments/<int:assignment_id>/finalize/", views.api_finalize_assignment, name="api_finalize_assignment"),


    # Teacher grading APIs
    path(
        "api/teacher/grade/pairs/",
        views_teacher.api_teacher_grade_pairs,
        name="api_teacher_grade_pairs",
    ),
    path(
        "api/teacher/grade/assignments/",
        views_teacher.api_teacher_grade_assignments,
        name="api_teacher_grade_assignments",
    ),
    path(
        "api/teacher/grade/assignment/<int:assignment_id>/submissions/",
        views_teacher.api_teacher_assignment_submissions,
        name="api_teacher_assignment_submissions",
    ),
    path(
        "api/teacher/grade/submission/<int:submission_id>/",
        views_teacher.api_teacher_submission_detail,
        name="api_teacher_submission_detail",
    ),
    path(
        "api/teacher/grade/answer/<int:answer_id>/",
        views_teacher.api_teacher_save_answer_feedback,
        name="api_teacher_save_answer_feedback",
    ),
    path(
        "api/teacher/grade/submission/<int:submission_id>/finalize/",
        views_teacher.api_teacher_finalize_submission,
        name="api_teacher_finalize_submission",
    ),
]

