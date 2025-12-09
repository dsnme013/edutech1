# calendar_app/urls.py
from django.urls import path
from . import views



urlpatterns = [
    # Show calendar view based on class and subject
    # path('calendar/', views.show_calendar, name='show_calendar'),
    path('teacher/annual-schedule/', views.show_calendar, name='show_calendar'),
    
    # Teacher's annual schedule related views (filters based on teacher, class, and subject)
    path('teacher/annual-schedule/', views.show_calendar, name='show_calendar'),
    path('teacher/annual-schedule/get_topics/', views.get_calendar_topics, name='get_topics'),  # Fetch topics for the selected period
    path('teacher/annual-schedule/extend-topic/', views.extend_topic, name='extend_topic'),  # Extend a topic for a few days
    path('teacher/annual-schedule/add-holiday/', views.add_holiday, name='add_holiday'),  # Add holiday for the schedule
    path('teacher/annual-schedule/reschedule/', views.reschedule_topic, name='reschedule_topic'),  # Reschedule a topic
    path('teacher/annual-schedule/delete_topic/<int:topic_id>/', views.delete_topic, name='delete_topic'),  # Delete a topic
    path('teacher/annual-schedule/restore_topic/<int:topic_id>/', views.restore_topic, name='restore_topic'),  # Restore a soft-deleted topic
]

# urlpatterns = [
#     path('calendar/', views.show_calendar, name='show_calendar'),
#     # path('teacher/annual-schedule/', views.show_calendar, name='show_calendar'),
#     path('teacher/annual-schedule/get_topics/', views.get_calendar_topics, name='get_topics'),
#     path('teacher/annual-schedule/extend-topic/', views.extend_topic, name='extend_topic'),
#     path('teacher/annual-schedule/add-holiday/', views.add_holiday, name='add_holiday'),
#     path('teacher/annual-schedule/reschedule/', views.reschedule_topic, name='reschedule_topic'),
#     path('teacher/annual-schedule/delete_topic/<int:topic_id>/', views.delete_topic, name='delete_topic'),
#     path('teacher/annual-schedule/restore_topic/<int:topic_id>/', views.restore_topic, name='restore_topic'),
# ]
