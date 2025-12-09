# topics/models_quiz.py
from django.db import models

class QuizSession(models.Model):
    id = models.AutoField(primary_key=True)
    schedule_id = models.IntegerField()
    school_class_id = models.IntegerField()
    subject_id = models.IntegerField()
    topic_id = models.IntegerField()
    date = models.DateField()
    title = models.CharField(max_length=255)
    status = models.CharField(max_length=30)   # draft|published|archived
    # optional column if you added it; safe to keep nullable
    session_type = models.CharField(max_length=20, null=True, blank=True)  # 'system'|'teacher' or NULL

    class Meta:
        db_table = 'quiz_sessions'
        managed = False


class QuizQuestion(models.Model):
    id = models.AutoField(primary_key=True)
    session = models.ForeignKey(QuizSession, on_delete=models.DO_NOTHING, db_column='session_id')
    text = models.TextField()
    explanation = models.TextField(null=True, blank=True)
    sort_order = models.IntegerField()

    class Meta:
        db_table = 'quiz_questions'
        managed = False
        ordering = ('sort_order', 'id')


class QuizOption(models.Model):
    id = models.AutoField(primary_key=True)
    question = models.ForeignKey(QuizQuestion, on_delete=models.DO_NOTHING, db_column='question_id')
    text = models.TextField()
    is_correct = models.BooleanField()

    class Meta:
        db_table = 'quiz_options'
        managed = False


class QuizAttempt(models.Model):
    id = models.AutoField(primary_key=True)
    session = models.ForeignKey(QuizSession, on_delete=models.DO_NOTHING, db_column='session_id')
    student_id = models.IntegerField()
    started_at = models.DateTimeField()
    submitted_at = models.DateTimeField()
    duration_seconds = models.IntegerField(null=True, blank=True)
    total_questions = models.IntegerField()
    correct_count = models.IntegerField()
    wrong_count = models.IntegerField()
    unanswered_count = models.IntegerField()
    score_percent = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        db_table = 'quiz_attempts'
        managed = False
        unique_together = (('session', 'student_id'),)


class QuizAttemptAnswer(models.Model):
    id = models.AutoField(primary_key=True)
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.DO_NOTHING, db_column='attempt_id')
    question = models.ForeignKey(QuizQuestion, on_delete=models.DO_NOTHING, db_column='question_id')
    chosen_option_id = models.IntegerField(null=True, blank=True)
    is_correct = models.BooleanField()

    class Meta:
        db_table = 'quiz_attempt_answers'
        managed = False
        unique_together = (('attempt', 'question'),)
