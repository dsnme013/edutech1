# teacher/templatetags/teacher_extras.py
from django import template
from django.db import connection

register = template.Library()

@register.filter
def has_teacher(user):
    if not user.is_authenticated:
        return False
    with connection.cursor() as cur:
        cur.execute("SELECT 1 FROM teachers WHERE user_id=%s AND is_active=TRUE LIMIT 1", [user.id])
        return cur.fetchone() is not None
