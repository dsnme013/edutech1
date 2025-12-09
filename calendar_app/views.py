from django.shortcuts import render, redirect
from .models import CalendarTopic, Holiday
# from .models import Chapter, Schedule
from django.http import HttpResponse, JsonResponse
import json
from datetime import datetime, timedelta, date
from django.db import connection
import calendar
from calendar import monthrange
from django.contrib import messages
from django.views.decorators.csrf import csrf_protect
from django.contrib.auth.decorators import login_required

from topics.models import Topic        # 🔴 use real Topic here
from .models import Holiday 



# Helper function for fetching results from a cursor
def dictfetchall(cur):
    """Return all rows from a cursor as a list of dictionaries."""
    cols = [col[0] for col in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def get_next_valid_date(start_date, holidays):
    """Skip Sundays and holiday dates."""
    next_date = start_date
    while next_date.weekday() == 6 or next_date in holidays:  # 6 = Sunday
        next_date += timedelta(days=1)
    return next_date





@login_required
def show_calendar(request):

    today = date.today()

    # incoming parameters
    class_id   = request.GET.get("class_id")
    subject_id = request.GET.get("subject_id")
    month_str  = request.GET.get("month")
    year_str   = request.GET.get("year")

    # default month
    month = int(month_str) if month_str else today.month
    year  = int(year_str)  if year_str  else today.year

    # prev / next month logic
    if month == 1:
        prev_month, prev_year = 12, year - 1
    else:
        prev_month, prev_year = month - 1, year

    if month == 12:
        next_month, next_year = 1, year + 1
    else:
        next_month, next_year = month + 1, year

    month_name = datetime(year, month, 1).strftime("%B")
    first_day  = date(year, month, 1)
    last_day   = date(year, month, monthrange(year, month)[1])

    # -------------------------------
    # ⭐ FINAL CORRECT TOPIC FILTER ⭐
    # -------------------------------
    topics = Topic.objects.filter(
        scheduled_date__range=(first_day, last_day),
        school_class_id=class_id,
        subject_id=subject_id
    ).order_by("scheduled_date")
    # -------------------------------

    # holidays
    holidays = Holiday.objects.all()
    holidays_by_date = {h.date: h for h in holidays}

    # map topics by date
    topics_by_date = {}
    for t in topics:
        topics_by_date.setdefault(t.scheduled_date, []).append({
            "title": t.title
        })

    # build calendar grid
    cal = calendar.Calendar(firstweekday=0)
    month_days = list(cal.itermonthdates(year, month))

    calendar_data = []
    for d in month_days:
        calendar_data.append({
            "date": d,
            "day": d.day,
            "in_month": d.month == month,
            "is_holiday": d in holidays_by_date,
            "holiday_name": holidays_by_date[d].name if d in holidays_by_date else "",
            "topics": topics_by_date.get(d, [])
        })

    context = {
        "calendar_data": calendar_data,
        "month": month,
        "year": year,
        "month_name": month_name,
        "prev_month": prev_month,
        "prev_year": prev_year,
        "next_month": next_month,
        "next_year": next_year,
        "class_id": class_id,
        "subject_id": subject_id,
        "topics": topics,               # for modals
        "active_topics": topics,        # for modals
        "deleted_topics": [],           # you don’t use deleted_at
    }

    return render(request, "calendar_app/index.html", context)



# @login_required
# def show_calendar(request):
#     today = date.today()
#     month_str = request.GET.get('month')
#     year_str = request.GET.get('year')
#     class_id = request.GET.get('class_id')
#     subject_id = request.GET.get('subject_id')

#     # Use current month/year if not provided or empty
#     month = int(month_str) if month_str and month_str.isdigit() else today.month
#     year = int(year_str) if year_str and year_str.isdigit() else today.year

#     # Prev / next month
#     if month == 1:
#         prev_month, prev_year = 12, year - 1
#     else:
#         prev_month, prev_year = month - 1, year

#     if month == 12:
#         next_month, next_year = 1, year + 1
#     else:
#         next_month, next_year = month + 1, year

#     month_name = datetime(year, month, 1).strftime('%B')

#     first_day = date(year, month, 1)
#     last_day = date(year, month, monthrange(year, month)[1])

#     # 🔴 Use the main Topic model here
#     topics_qs = Topic.objects.filter(
#         scheduled_date__range=(first_day, last_day),
#     )

#     # if you have soft-delete:
#     if hasattr(Topic, "deleted_at"):
#         topics_qs = topics_qs.filter(deleted_at__isnull=True)

#     # 🔴 Filter by class / subject using the fields that actually exist
#     if class_id:
#         topics_qs = topics_qs.filter(school_class_id=class_id)
#     if subject_id:
#         topics_qs = topics_qs.filter(subject_id=subject_id)

#     topics = list(topics_qs)

#     # holidays
#     holidays = Holiday.objects.all()
#     holiday_dates = {h.date: h for h in holidays}

#     # map topics by date
#     topics_by_date = {}
#     for t in topics:
#         topics_by_date.setdefault(t.scheduled_date, []).append({
#             "title": t.title,
#             "class_type": getattr(t, "class_type", ""),
#             "is_deleted": hasattr(t, "is_deleted") and t.is_deleted() or False,
#         })

#     # build calendar grid
#     cal = calendar.Calendar(firstweekday=0)
#     month_days = list(cal.itermonthdates(year, month))
#     calendar_data = []

#     for d in month_days:
#         is_holiday = d in holiday_dates
#         holiday = holiday_dates.get(d)

#         calendar_data.append({
#             "date": d,
#             "day": d.day,
#             "in_month": d.month == month,
#             "topics": topics_by_date.get(d, []),
#             "is_holiday": is_holiday,
#             "holiday_name": holiday.name if holiday else "",
#             "is_deleted": False,
#         })

#     # if you still want deleted topics separately
#     if hasattr(Topic, "deleted_at"):
#         deleted_topics = Topic.objects.filter(
#             scheduled_date__range=(first_day, last_day),
#             deleted_at__isnull=False,
#         )
#     else:
#         deleted_topics = Topic.objects.none()

#     active_topics = topics_qs  # topics for dropdowns etc.

#     context = {
#         "calendar_data": calendar_data,
#         "month": month,
#         "year": year,
#         "month_name": month_name,
#         "prev_month": prev_month,
#         "prev_year": prev_year,
#         "next_month": next_month,
#         "next_year": next_year,
#         "active_topics": active_topics,
#         "deleted_topics": deleted_topics,
#         "class_id": class_id,
#         "subject_id": subject_id,
#     }
#     return render(request, "calendar_app/index.html", context)





# @login_required
# def show_calendar(request):
#     today = date.today()
#     month_str = request.GET.get('month')
#     year_str = request.GET.get('year')
#     class_id = request.GET.get('class_id')  # Get selected class ID
#     subject_id = request.GET.get('subject_id')  # Get selected subject ID

#     # Use current month/year if not provided or empty
#     month = int(month_str) if month_str and month_str.isdigit() else today.month
#     year = int(year_str) if year_str and year_str.isdigit() else today.year

#     # Calculate previous and next month/year
#     if month == 1:
#         prev_month = 12
#         prev_year = year - 1
#     else:
#         prev_month = month - 1
#         prev_year = year

#     if month == 12:
#         next_month = 1
#         next_year = year + 1
#     else:
#         next_month = month + 1
#         next_year = year

#     # Get month name
#     month_name = datetime(year, month, 1).strftime('%B')

#     # Calculate the first and last day of the selected month
#     first_day = date(year, month, 1)
#     last_day = date(year, month, monthrange(year, month)[1])

#     # Fetch topics scheduled in this month filtered by selected class and subject
#     topics = CalendarTopic.objects.filter(scheduled_date__range=(first_day, last_day), deleted_at__isnull=True, class_id=class_id, subject_id=subject_id)

#     # Fetch all holidays
#     holidays = Holiday.objects.all()

#     # Create a dictionary to store holidays for quick lookup (by date)
#     holiday_dates = {holiday.date: holiday for holiday in holidays}

#     # Fetch all deleted topics
#     deleted_topics = CalendarTopic.objects.filter(scheduled_date__range=(first_day, last_day), deleted_at__isnull=False)

#     # Map topics by scheduled_date
#     topics_by_date = {}
#     for t in topics:
#         topics_by_date.setdefault(t.scheduled_date, []).append({
#             'title': t.title,
#             'class_type': getattr(t, 'class_type', ''),  # Only if you have this field
#             'is_deleted': t.is_deleted(),  # Flag for deleted topics
#         })

#     # Prepare calendar_data for all days in the grid
#     cal = calendar.Calendar(firstweekday=0)
#     month_days = list(cal.itermonthdates(year, month))
#     calendar_data = []

#     for d in month_days:
#         # Check if the day is a holiday
#         is_holiday = d in holiday_dates
#         holiday = holiday_dates.get(d)

#         calendar_data.append({
#             'date': d,
#             'day': d.day,
#             'in_month': d.month == month,
#             'topics': topics_by_date.get(d, []),
#             'is_holiday': is_holiday,
#             'holiday_name': holiday.name if holiday else '',
#             'is_deleted': False,  # Default: not deleted
#         })

#     # Add deleted topics to the calendar (display them separately)
#     for deleted_topic in deleted_topics:
#         if deleted_topic.scheduled_date == d:
#             calendar_data.append({
#                 'date': d,
#                 'day': d.day,
#                 'in_month': d.month == month,
#                 'topics': [{
#                     'title': deleted_topic.title,
#                     'class_type': deleted_topic.class_type,
#                     'is_deleted': True,
#                 }],
#                 'is_holiday': is_holiday,
#                 'holiday_name': holiday.name if holiday else '',
#                 'is_deleted': True,  # Flag for deleted topic
#             })

#     # For topic dropdowns in modals (only active ones)
#     active_topics = CalendarTopic.objects.filter(deleted_at__isnull=True)

#     context = {
#         'calendar_data': calendar_data,
#         'month': month,
#         'year': year,
#         'month_name': month_name,
#         'prev_month': prev_month,
#         'prev_year': prev_year,
#         'next_month': next_month,
#         'next_year': next_year,
#         'active_topics': active_topics,
#         'class_id': class_id,
#         'subject_id': subject_id,
#     }
#     return render(request, 'calendar_app/index.html', context)


@login_required
def get_teacher_classes_and_subjects(request):
    """Fetch all classes and subjects taught by the logged-in teacher."""
    teacher_id = request.user.id  # Assuming the teacher is linked to the user model

    classes = []
    subjects = []

    with connection.cursor() as cur:
        cur.execute("""
            SELECT sc.id, sc.code
            FROM teaching_assignments ta
            JOIN school_classes sc ON sc.id = ta.school_class_id
            WHERE ta.teacher_id = %s
        """, [teacher_id])
        classes = dictfetchall(cur)

        cur.execute("""
            SELECT s.id, s.name, s.school_class_id
            FROM teaching_assignments ta
            JOIN subjects s ON s.id = ta.subject_id
            WHERE ta.teacher_id = %s
        """, [teacher_id])
        subjects = dictfetchall(cur)

    return JsonResponse({'classes': classes, 'subjects': subjects})





# @login_required
# def show_calendar(request):
#     today = date.today()
#     month_str = request.GET.get('month')
#     year_str = request.GET.get('year')

#     # Use current month/year if not provided or empty
#     month = int(month_str) if month_str and month_str.isdigit() else today.month
#     year = int(year_str) if year_str and year_str.isdigit() else today.year

#     # Calculate previous and next month/year
#     if month == 1:
#         prev_month = 12
#         prev_year = year - 1
#     else:
#         prev_month = month - 1
#         prev_year = year

#     if month == 12:
#         next_month = 1
#         next_year = year + 1
#     else:
#         next_month = month + 1
#         next_year = year

#     # Get month name
#     month_name = datetime(year, month, 1).strftime('%B')

#     # Calculate the first and last day of the selected month
#     first_day = date(year, month, 1)
#     last_day = date(year, month, monthrange(year, month)[1])

#     # Fetch topics scheduled in this month
#     topics = Topic.objects.filter(scheduled_date__range=(first_day, last_day), deleted_at__isnull=True)

#     # Fetch all holidays
#     holidays = Holiday.objects.all()

#     # Create a dictionary to store holidays for quick lookup (by date)
#     holiday_dates = {holiday.date: holiday for holiday in holidays}

#     # Fetch all deleted topics
#     deleted_topics = Topic.objects.filter(scheduled_date__range=(first_day, last_day), deleted_at__isnull=False)


#     # Map topics by scheduled_date
#     topics_by_date = {}
#     for t in topics:
#         topics_by_date.setdefault(t.scheduled_date, []).append({
#             'title': t.title,
#             'class_type': getattr(t, 'class_type', ''),  # Only if you have this field
#             'is_deleted': t.is_deleted(),  # Flag for deleted topics
#         })

#     # Prepare calendar_data for all days in the grid
#     cal = calendar.Calendar(firstweekday=0)
#     month_days = list(cal.itermonthdates(year, month))
#     calendar_data = []

#     for d in month_days:
#         # Check if the day is a holiday
#         is_holiday = d in holiday_dates
#         holiday = holiday_dates.get(d)


#         calendar_data.append({
#             'date': d,
#             'day': d.day,
#             'in_month': d.month == month,
#             'topics': topics_by_date.get(d, []),
#             'is_holiday': is_holiday,
#             'holiday_name': holiday.name if holiday else '',
#             'is_deleted': False,  # Default: not deleted
#         })

#     # Add deleted topics to the calendar (display them separately)
#     for deleted_topic in deleted_topics:
#         if deleted_topic.scheduled_date == d:
#             calendar_data.append({
#                 'date': d,
#                 'day': d.day,
#                 'in_month': d.month == month,
#                 'topics': [{
#                     'title': deleted_topic.title,
#                     'class_type': deleted_topic.class_type,
#                     'is_deleted': True,
#                 }],
#                 'is_holiday': is_holiday,
#                 'holiday_name': holiday.name if holiday else '',
#                 'is_deleted': True,  # Flag for deleted topic
#             })

#     # For topic dropdowns in modals (only active ones)
#     active_topics = Topic.objects.filter(deleted_at__isnull=True)

#     # For topic dropdowns in modals
#     topics = Topic.objects.all()
#     print("All topics:", topics)
#     for t in topics:
#         print("Topic:", t.title, "Scheduled date:", t.scheduled_date)
        
#     context = {
#         'calendar_data': calendar_data,
#         'month': month,
#         'year': year,
#         'month_name': month_name,
#         'prev_month': prev_month,
#         'prev_year': prev_year,
#         'next_month': next_month,
#         'next_year': next_year,
#         'topics': topics,
#         'active_topics': active_topics,
#         'deleted_topics': deleted_topics,  # If you want to show deleted topics in the UI
#     }
#     return render(request, 'calendar_app/index.html', context)


@login_required
def get_calendar_topics(request):
    if request.method == "POST":
        # Assuming you're sending the topics data as a JSON response
        topics = CalendarTopic.objects.all().values('id', 'title', 'scheduled_date')  # Modify as needed
        topics_data = list(topics)  # Convert the QuerySet to a list of dictionaries
        return JsonResponse({'topics': topics_data})
    return JsonResponse({"error": "Invalid method"}, status=400)

# # Example View to fetch topics for the calendar
# def get_calendar_topics(request):
#     # Query the database for topics and their associated dates
#     topics = Topic.objects.all().values('id', 'title', 'date')  # Adjust the query as needed
#     topics_data = list(topics)  # Convert the QuerySet to a list of dictionaries

#     return JsonResponse({'topics': topics_data})

def schedule_view(request):
    # Fetch the topics from your database
    topics = CalendarTopic.objects.all()  # Modify based on your actual model
    return render(request, 'schedule.html', {'topics': topics})


@csrf_protect
@login_required
# View to extend a topic
def extend_topic(request):
    if request.method == 'POST':
        topic_id = request.POST.get('topic_id')
        extend_days = int(request.POST.get('extend_days'))

        # Fetch all topics ordered by scheduled_date
        topics = list(CalendarTopic.objects.order_by('scheduled_date', 'id'))
        topic_ids = [t.id for t in topics]

        try:
            idx = topic_ids.index(int(topic_id))
        except ValueError:
            return HttpResponse("Topic not found", status=404)

        # Fetch all holidays as a set of dates
        holidays = set(Holiday.objects.values_list('date', flat=True))

        # Original topic
        original_topic = topics[idx]

        # Create a new topic for the extended date
        new_date = original_topic.scheduled_date + timedelta(days=extend_days)
        new_date = get_next_valid_date(new_date, holidays)

        # Create new Topic instance with same title, class_type, day
        new_topic = CalendarTopic(
            title=original_topic.title,
            class_type=original_topic.class_type,
            scheduled_date=new_date,
            day=original_topic.day
        )
        new_topic.save()

        # Shift subsequent topics (after new_topic) forward
        for i in range(idx + 1, len(topics)):
            current_topic = topics[i]
            next_date = max(current_topic.scheduled_date, new_topic.scheduled_date + timedelta(days=1))
            next_date = get_next_valid_date(next_date, holidays)
            current_topic.scheduled_date = next_date
            current_topic.save()
            new_topic = current_topic  # update reference for next iteration

        return redirect('show_calendar')

    return HttpResponse("Invalid request", status=400)

# @csrf_protect
# # View to extend a topic
# def extend_topic(request):
#     if request.method == 'POST':
#         # Get the form data: selected topic and number of days to extend
#         topic_id = request.POST.get('topic_id')
#         extend_days = int(request.POST.get('extend_days'))

#         # Fetch all topics ordered by scheduled_date
#         topics = list(Topic.objects.order_by('scheduled_date'))
#         # print("All topics111111:", topics)
#         topic_ids = [t.id for t in topics]

#         # Find the index of the topic to extend
#         try:
#             idx = topic_ids.index(int(topic_id))
#         except ValueError:
#             return HttpResponse("Topic not found", status=404)

#         # Fetch all holidays as a set of dates
#         holidays = set(Holiday.objects.values_list('date', flat=True))

#         # Shift the selected topic
#         topics[idx].scheduled_date += timedelta(days=extend_days)
#         topics[idx].scheduled_date = get_next_valid_date(topics[idx].scheduled_date, holidays)
#         topics[idx].save()

#         # Shift all subsequent topics
#         for i in range(idx + 1, len(topics)):
#             prev_date = topics[i-1].scheduled_date
#             next_date = prev_date + timedelta(days=1)
#             next_date = get_next_valid_date(next_date, holidays)
#             topics[i].scheduled_date = next_date
#             topics[i].save()

#         return redirect('show_calendar')
#     return HttpResponse("Invalid request", status=400)

# Helper function (place above your view)



@csrf_protect
@login_required
def add_holiday(request):
    if request.method == 'POST':
        holiday_date = request.POST.get('holiday_date')
        holiday_name = request.POST.get('holiday_name')  # Reason entered by the user

        if holiday_date and holiday_name:
            # Create and save the holiday
            holiday = Holiday.objects.create(date=holiday_date, name=holiday_name)

            # Fetch all topics scheduled on or after the holiday date
            topics = CalendarTopic.objects.filter(scheduled_date__gte=holiday_date).order_by('scheduled_date')

            # Get the list of all holidays (including the newly added holiday)
            holidays = set(Holiday.objects.values_list('date', flat=True))

            # Check if any topic falls on the holiday and shift it
            for topic in topics:
                if topic.scheduled_date == holiday_date:
                    # Topic is scheduled on the holiday, so shift it
                    next_valid_date = get_next_valid_date(topic.scheduled_date, holidays)
                    
                    # Debugging: Print the original and new date
                    print(f"Shifting topic {topic.title} from {topic.scheduled_date} to {next_valid_date}")

                    # Update the topic's scheduled date
                    topic.scheduled_date = next_valid_date
                    topic.save()

                else:
                    # Topic is after the holiday date, so just check if it's on a weekend
                    next_valid_date = get_next_valid_date(topic.scheduled_date, holidays)

                    if next_valid_date != topic.scheduled_date:
                        # If the topic was shifted (i.e., it was on a weekend/holiday), update the topic
                        print(f"Shifting topic {topic.title} from {topic.scheduled_date} to {next_valid_date}")
                        topic.scheduled_date = next_valid_date
                        topic.save()

            messages.success(request, "Holiday added and topics shifted successfully!")
            
            # After shifting topics, redirect to the calendar page to show the updated topics
            return redirect('show_calendar')  # Redirect to the show_calendar view to refresh

        else:
            messages.error(request, "All fields are required!")
            return redirect('add_holiday')  # Redirect back to the form page if fields are missing

    return render(request, 'add_holiday.html')












# @csrf_protect  # Protect this view with CSRF validation
# def add_holiday(request):
#     if request.method == 'POST':
#         holiday_date = request.POST.get('holiday_date')
#         holiday_name = request.POST.get('holiday_name')  # Reason entered by the user

#         if holiday_date and holiday_name:
#             # Create and save the holiday, using the reason as the name
#             holiday = Holiday.objects.create(date=holiday_date, name=holiday_name)
#             messages.success(request, "Holiday added successfully!")
#             return redirect('show_calendar')  # Redirect back to the calendar page or wherever you'd like
#         else:
#             messages.error(request, "All fields are required!")
#             return redirect('add_holiday')  # Redirect back to the form page if fields are missing

#     return render(request, 'add_holiday.html')




@csrf_protect
@login_required
def reschedule_topic(request):
    if request.method == 'POST':
        # Get the reschedule details from the POST data
        from_date = request.POST.get('from_date')
        to_date = request.POST.get('to_date')
        action = request.POST.get('action')  # either 'swap' or 'shift'

        # Convert string date to date objects
        from_date = datetime.strptime(from_date, '%Y-%m-%d').date()
        to_date = datetime.strptime(to_date, '%Y-%m-%d').date()

        # Fetch the topics for the selected dates
        topic_from = CalendarTopic.objects.filter(scheduled_date=from_date).first()
        topic_to = CalendarTopic.objects.filter(scheduled_date=to_date).first()

        # If topics are found
        if topic_from and topic_to:
            # Fetch all holidays (to skip them when shifting later)
            holidays = set(Holiday.objects.values_list('date', flat=True))  # List of all holidays

            # If the action is to swap
            if action == 'swap':
                # Swap topics
                temp_date = topic_from.scheduled_date
                topic_from.scheduled_date = topic_to.scheduled_date
                topic_to.scheduled_date = temp_date
                topic_from.save()
                topic_to.save()

                messages.success(request, f"Topics on {from_date} and {to_date} have been swapped successfully.")

            # If the action is 'shift', but we are only doing the swap for now
            elif action == 'shift':
                messages.error(request, "Shift action is not implemented yet. Please choose 'swap'.")

            else:
                messages.error(request, "Invalid action selected.")

            return redirect('show_calendar')  # Redirect back to the calendar view after rescheduling

        else:
            messages.error(request, "Topics not found for the selected dates.")
            return redirect('show_calendar')  # Redirect to calendar if topics not found

    return render(request, 'reschedule_topic.html')  # Render a template for the reschedule page


# Soft delete a topic
@csrf_protect
@login_required
def delete_topic(request, topic_id):
    # Fetch the topic to be deleted
    try:
        topic = CalendarTopic.objects.get(id=topic_id)
    except CalendarTopic.DoesNotExist:
        messages.error(request, "Topic not found.")
        return redirect('show_calendar')
    
    # Soft delete the topic
    topic.delete()

    messages.success(request, f"Topic '{topic.title}' has been deleted.")
    return redirect('show_calendar')

# Restore a soft deleted topic
@csrf_protect
@login_required
def restore_topic(request, topic_id):
    # Fetch the topic to restore
    try:
        topic = CalendarTopic.objects.get(id=topic_id)
    except CalendarTopic.DoesNotExist:
        messages.error(request, "Topic not found.")
        return redirect('show_calendar')
    
    # Restore the topic
    topic.restore()

    messages.success(request, f"Topic '{topic.title}' has been restored.")
    return redirect('show_calendar')
