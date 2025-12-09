# teachers/models.py
from django.db import models

class AuthUser(models.Model):
    id = models.AutoField(primary_key=True)
    username = models.CharField(max_length=150)
    email = models.CharField(max_length=254)
    password = models.CharField(max_length=128)
    is_active = models.BooleanField()
    is_staff = models.BooleanField()
    is_superuser = models.BooleanField()
    date_joined = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "auth_user"

class SchoolClass(models.Model):
    id = models.AutoField(primary_key=True)
    code = models.CharField(max_length=10)

    class Meta:
        managed = False
        db_table = "school_classes"

class Subject(models.Model):
    id = models.AutoField(primary_key=True)
    school_class = models.ForeignKey(SchoolClass, models.DO_NOTHING, db_column="school_class_id")
    name = models.CharField(max_length=120)

    class Meta:
        managed = False
        db_table = "subjects"

class Teacher(models.Model):
    id = models.AutoField(primary_key=True)
    user = models.OneToOneField(AuthUser, models.CASCADE, db_column="user_id")
    full_name = models.CharField(max_length=120)
    email = models.CharField(max_length=190)
    phone = models.CharField(max_length=30, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "teachers"

class TeachingAssignment(models.Model):
    id = models.AutoField(primary_key=True)
    teacher = models.ForeignKey(Teacher, models.CASCADE, db_column="teacher_id")
    school_class = models.ForeignKey(SchoolClass, models.DO_NOTHING, db_column="school_class_id")
    subject = models.ForeignKey(Subject, models.DO_NOTHING, db_column="subject_id")

    class Meta:
        managed = False
        db_table = "teaching_assignments"
        unique_together = (("teacher", "school_class", "subject"),)

class ClassPeriod(models.Model):
    id = models.AutoField(primary_key=True)
    teacher = models.ForeignKey(Teacher, models.CASCADE, db_column="teacher_id")
    school_class = models.ForeignKey(SchoolClass, models.DO_NOTHING, db_column="school_class_id")
    subject = models.ForeignKey(Subject, models.DO_NOTHING, db_column="subject_id")
    weekday = models.SmallIntegerField()  # 0..6
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        managed = False
        db_table = "class_periods"

# students table for counts
class Student(models.Model):
    id = models.AutoField(primary_key=True)
    user_id = models.IntegerField()
    school_class = models.ForeignKey(SchoolClass, models.DO_NOTHING, db_column="school_class_id")

    class Meta:
        managed = False
        db_table = "students"

# assignment submissions to review
class AssignmentSubmission(models.Model):
    id = models.AutoField(primary_key=True)
    assignment_id = models.IntegerField()
    student = models.ForeignKey(Student, models.CASCADE, db_column="student_id")
    submitted_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20)
    total_score = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "assignment_submissions"
