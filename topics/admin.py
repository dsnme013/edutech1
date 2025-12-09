from django.contrib import admin
from .models import Topic, Subject, Chapter

# @admin.register(Topic)
# class TopicAdmin(admin.ModelAdmin):
#     list_display = ("scheduled_date", "title")
#     list_filter = ("scheduled_date",)
#     search_fields = ("title",)

@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("name", "short_name", "sort_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "short_name")
    ordering = ("sort_order", "name")

@admin.register(Chapter)
class ChapterAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "template_path", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug", "template_path")
    prepopulated_fields = {"slug": ("name",)}

@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ("scheduled_date", "title", "chapter")
    list_filter = ("scheduled_date", "chapter")
    search_fields = ("title",)
    autocomplete_fields = ("chapter",)
