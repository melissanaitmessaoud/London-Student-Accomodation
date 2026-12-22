from core.crud import crud_urls
from core.permissions import ADMISSIONS, STAFF

from .forms import DocumentForm, GuarantorForm, StudentForm, UniversityForm
from .models import Document, Guarantor, Student, University

W = ADMISSIONS  # who may create / edit / delete

urlpatterns = crud_urls(
    "student", Student, StudentForm,
    columns=[("Name", "__str__"), ("E-mail", "email"), ("Phone", "phone"),
             ("Student no.", "student_number"), ("University", "university"),
             ("Course", "course"), ("Expected arrival", "expected_arrival_date")],
    search_fields=["first_name", "last_name", "email", "student_number"],
    filters=["university"], write_roles=W, select_related=["university"],
    detail_template="students/student_detail.html",
)
urlpatterns += crud_urls(
    "guarantor", Guarantor, GuarantorForm,
    columns=[("Name", "__str__"), ("E-mail", "email"), ("Phone", "phone"),
             ("Relationship", "relationship"), ("Verification", "verification_status")],
    search_fields=["first_name", "last_name", "email"], filters=["verification_status"],
    write_roles=W,
)
urlpatterns += crud_urls(
    "university", University, UniversityForm,
    columns=[("Name", "name"), ("Address", "address"), ("Website", "website")],
    search_fields=["name"], title="Universities", write_roles=W, plural="universities",
)
urlpatterns += crud_urls(
    "document", Document, DocumentForm,
    columns=[("File", "file_name"), ("Type", "document_type"), ("Student", "student"),
             ("Guarantor", "guarantor"), ("Submitted", "submission_date"), ("File path", "file")],
    search_fields=["file_name", "document_type", "student__last_name"],
    write_roles=W, select_related=["student", "guarantor"],
)
