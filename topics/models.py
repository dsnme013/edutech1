from django.db import models
from django.utils import timezone


class Subject(models.Model):
    name = models.CharField(max_length=120, unique=True)
    short_name = models.CharField(max_length=40, blank=True)      # e.g., "Math-A"
    sort_order = models.PositiveIntegerField(default=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "subjects"
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.short_name or self.name


class Chapter(models.Model):
    """
    A deep-dive chapter/page that can be opened from a topic.
    Each chapter has a stable slug used in URLs and a template file to render.
    """
    school_class = models.ForeignKey("core.SchoolClass", on_delete=models.CASCADE, related_name="chapters")
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, related_name="chapters")
    # subject = models.ForeignKey('topics.Subject', on_delete=models.SET_NULL, null=True, related_name='chapters')
    name = models.CharField(max_length=160)                     # Human title, e.g., "Coordinate Geometry"
    slug = models.SlugField(unique=True, db_index=True)         # URL key, e.g., "coordinate-geometry"
    template_path = models.CharField(                           # e.g., "chapters/coordinate_geometry.html"
        max_length=255,
        help_text="Template path under templates/, must start with 'chapters/'"
    )
    # css_path = models.CharField(max_length=255, blank=True, null=True)  # new
    teaching_days = models.IntegerField()
    practice_days = models.IntegerField()
    test_days = models.IntegerField()
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "chapters"
        ordering = ["name"]
        unique_together = ("school_class", "slug")  # Slug unique per class

    # def __str__(self):
    #     return self.name
    def __str__(self):
        return f"{self.school_class} - {self.name}"

class Topic(models.Model):
    """
    Minimal schema: only title and scheduled_date.
    If you already have a physical DB table named `topics`, keep db_table="topics".
    If you're mapping to an existing table and don't want Django to manage it, set managed=False.
    """
    school_class = models.ForeignKey("core.SchoolClass", on_delete=models.CASCADE, related_name="topics")
    title = models.CharField(max_length=255)
    scheduled_date = models.DateField(db_index=True)
    # NEW: optional subject link (safe for existing rows)
    subject = models.ForeignKey(Subject, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="topics")

    chapter = models.ForeignKey(Chapter, null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="topics")
    # chapter = models.ForeignKey('Chapter', on_delete=models.SET_NULL, null=True, related_name='topics')
    # subject = models.ForeignKey('topics.Subject', on_delete=models.SET_NULL, null=True, related_name='topics')
    
    html_id = models.CharField(
        max_length=100,
        null=True, blank=True,
        help_text="ID of the section inside chapter HTML (e.g., 'intro', 'repr', 'empty')"
    )

    class Meta:
        db_table = "topics"           # maps to an existing `topics` table
        ordering = ["scheduled_date", "title"]
        indexes = [
            models.Index(fields=["scheduled_date"]),
            models.Index(fields=["title"]),
        ]
        # managed = False             # uncomment if the table already exists and you don't want migrations to alter it

    def __str__(self):
        return f"{self.scheduled_date} - {self.title}"

    @property
    def is_unlocked(self) -> bool:
        return self.scheduled_date <= timezone.localdate()
