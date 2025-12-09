from django.db import models
from datetime import datetime

from topics.models import Chapter


# Chapter Model: Represents a chapter in the curriculum
class Chapter(models.Model):
    name = models.CharField(max_length=255)
    teaching_days = models.IntegerField(default=0)
    practice_days = models.IntegerField(default=0)
    test_days = models.IntegerField(default=0)

    def __str__(self):
        return self.name
    

class CalendarTopic(models.Model):
    """
    Thin wrapper around the existing `topics` table so we can
    filter by Chapter.school_class / Chapter.subject.
    """
    school_class_id = models.IntegerField(db_column="school_class_id", null=True, blank=True)
    subject_id = models.IntegerField(db_column="subject_id", null=True, blank=True)
    chapter = models.ForeignKey(
        Chapter,
        related_name="calendar_topics",
        db_column="chapter_id",
        on_delete=models.DO_NOTHING,   # don't let Django cascade-delete real data
    )
    title = models.CharField(max_length=255)
    class_type = models.CharField(
        max_length=50,
        choices=[
            ("intro", "Introduction"),
            ("practice", "Practice"),
            ("test", "Test"),
        ],
    )
    day = models.IntegerField()
    scheduled_date = models.DateField()
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "topics"   # existing DB table
        managed = False       # DO NOT create/alter this table

    def delete(self, *args, **kwargs):
        self.deleted_at = datetime.now()
        self.save(update_fields=["deleted_at"])

    def restore(self):
        self.deleted_at = None
        self.save(update_fields=["deleted_at"])

    @property
    def is_deleted(self):
        return self.deleted_at is not None

    def __str__(self):
        return self.title


class Holiday(models.Model):
    name = models.CharField(max_length=255)
    date = models.DateField()

    class Meta:
        db_table = "holidays"

    def __str__(self):
        return f"{self.name} ({self.date})"


class Schedule(models.Model):
    topic = models.ForeignKey(CalendarTopic, on_delete=models.CASCADE)
    date = models.DateField(unique=True)
    is_holiday = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.topic.title} on {self.date}"


# # Topic Model: Represents a topic under a chapter
# class CalendarTopic(models.Model):
#     chapter = models.ForeignKey(Chapter, related_name='topics', on_delete=models.CASCADE)
#     title = models.CharField(max_length=255)
#     class_type = models.CharField(max_length=50, choices=[('intro', 'Introduction'), ('practice', 'Practice'), ('test', 'Test')])
#     day = models.IntegerField()  # Day number for the topic (Day 1, Day 2, etc.)
#     scheduled_date = models.DateField()  # The actual date when the topic will be taught
#     deleted_at = models.DateTimeField(null=True, blank=True) # Field to mark soft deletion

#     def delete(self, *args, **kwargs):
#         """Soft delete the topic by setting deleted_at."""
#         self.deleted_at = datetime.now()
#         self.save()

#     def restore(self):
#         """Restore the topic by setting deleted_at to None."""
#         self.deleted_at = None
#         self.save()

#     def is_deleted(self):
#         """Check if the topic is deleted."""
#         return self.deleted_at is not None

#     class Meta:
#         db_table = 'topics'
#         managed = False 

#     def __str__(self):
#         return self.title


# Holiday Model: Represents holidays
class Holiday(models.Model):
    name = models.CharField(max_length=255)
    date = models.DateField()
    # color = models.CharField(max_length=7, default="#FF6347")  # Add the color field here

    def __str__(self):
        return f"{self.name} ({self.date})"

    class Meta:
        db_table = 'holidays'

# Schedule Model: Represents a specific day with a topic
class Schedule(models.Model):
    topic = models.ForeignKey(CalendarTopic, on_delete=models.CASCADE)
    date = models.DateField(unique=True)
    is_holiday = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.topic.title} on {self.date}"