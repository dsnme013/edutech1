# from django.db import models




# class StudentAnswer(models.Model):
#     submission = models.ForeignKey(
#         "assignments.AssignmentSubmission",
#         on_delete=models.CASCADE,
#         related_name="answers",
#     )
#     question = models.ForeignKey(
#         "assignments.AssignmentQuestion",
#         on_delete=models.CASCADE,
#         related_name="answers",
#     )
#     student = models.ForeignKey(
#         "core.Student",
#         on_delete=models.CASCADE,
#         related_name="answers",
#     )
#     image = models.ImageField(upload_to="assignment_answers/", null=True, blank=True)

#     # LLM preliminary feedback (DO NOT show to students)
#     llm_draft_feedback = models.TextField(null=True, blank=True)

#     # Teacher approval feedback (ONLY this goes to students)
#     final_feedback = models.TextField(null=True, blank=True)

#     def __str__(self):
#         return f"Ans: {self.student} - Q{self.question.id}"
