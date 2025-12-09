from django.db import models
from django.conf import settings

class SchoolClass(models.Model):
    name = models.CharField(max_length=100)  # "11th", "12th"
    code = models.CharField(max_length=20)   # "11", "12"
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "school_classes"

    def __str__(self):
        return self.name


class Student(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="student")
    school_class = models.ForeignKey(SchoolClass, on_delete=models.PROTECT, related_name="students")
    full_name = models.CharField(max_length=150, blank=True)
    roll_no = models.CharField(max_length=50, blank=True)
    admission_number = models.CharField(max_length=50, unique=True)  # ✅ key identifier for login

    class Meta:
        db_table = "students"

    def __str__(self):
        return f"{self.full_name or self.user.username} ({self.admission_number})"