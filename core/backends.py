# core/backends.py
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import User
from core.models import Student

# class AdmissionNumberBackend(ModelBackend):
#     """
#     Authenticate using Student.admission_number + password.
#     """
#     def authenticate(self, request, username=None, password=None, **kwargs):
#         if not username or not password:
#             return None
#         try:
#             student = Student.objects.select_related("user").get(admission_number=username)
#         except Student.DoesNotExist:
#             return None
#         user = student.user
#         if user and user.check_password(password) and self.user_can_authenticate(user):
#             return user
#         return None


class AdmissionNumberBackend(ModelBackend):
    """
    Authenticate with admission_number (stored as Student.admission_number),
    falling back to username if needed.
    """
    def authenticate(self, request, admission_number=None, password=None, **kwargs):
        if not admission_number or not password:
            return None

        # 1) Try to find a user via Student.admission_number
        try:
            from core.models import Student
            student = Student.objects.select_related("user").get(admission_number=admission_number)
            user = student.user
            if user.check_password(password):
                return user
        except Student.DoesNotExist:
            pass

        # 2) Fallback: treat admission_number as username
        try:
            user = User.objects.get(username=admission_number)
            if user.check_password(password):
                return user
        except User.DoesNotExist:
            return None

        return None



# class AdmissionNumberBackend(ModelBackend):
#     """
#     Authenticate using Student.admission_number plus the user's password.
#     """
#     def authenticate(self, request, admission_number=None, password=None, **kwargs):
#         if not admission_number or not password:
#             return None
#         try:
#             student = Student.objects.select_related("user").get(admission_number=admission_number)
#         except Student.DoesNotExist:
#             return None
#         user: User = student.user
#         if user and user.check_password(password) and self.user_can_authenticate(user):
#             return user
#         return None
