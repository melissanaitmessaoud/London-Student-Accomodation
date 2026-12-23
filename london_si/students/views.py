from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.utils.crypto import get_random_string
from django.views.decorators.http import require_POST

from accounts.models import Role, User
from core.permissions import ADMISSIONS, role_required
from core.services import audit

from .models import Student


@role_required(ADMISSIONS)
@require_POST
def create_login(request, pk):
    """Give an account to a student registered at the desk or by e-mail."""
    student = get_object_or_404(Student, pk=pk)
    if student.user or User.objects.filter(email__iexact=student.email).exists():
        messages.error(request, "An account already exists for this e-mail.")
    else:
        password = get_random_string(12)
        with transaction.atomic():
            role, _ = Role.objects.get_or_create(code=Role.STUDENT)
            student.user = User.objects.create_user(
                student.email, password, role=role, first_name=student.first_name,
                last_name=student.last_name)
            student.save()
        audit(request, "student.create_login", student)
        messages.success(request, f"Account created. Temporary password (shown once): {password}")
    return redirect("student_detail", pk=pk)
