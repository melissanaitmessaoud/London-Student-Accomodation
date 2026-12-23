from django.urls import reverse

from .permissions import ADMISSIONS, PROPERTY_MANAGERS, STAFF, user_has_role

STAFF_MENU = [
    ("Properties", [("Residences", "residence_list"), ("Buildings", "building_list"),
                    ("Floors", "floor_list"), ("Apartments", "apartment_list"),
                    ("Rooms", "room_list"), ("Accommodation types", "type_list"),
                    ("Prices", "price_list"), ("Shared facilities", "facility_list"),
                    ("Unavailability periods", "period_list")]),
    ("Admissions", [("Students", "student_list"), ("Guarantors", "guarantor_list"),
                    ("Documents", "document_list"), ("Applications", "application_list"),
                    ("Proposals", "proposal_list"), ("Reservations", "reservation_list"),
                    ("Agreements", "agreement_list")]),
    ("Finance", [("Invoices", "invoice_list"), ("Payments", "payment_list"),
                 ("Balances", "balance_list"), ("Deposits", "deposit_list")]),
    ("Services", [("Maintenance", "request_list"), ("Complaints", "complaint_list"),
                  ("Bookings", "booking_list")]),
    ("Reference data", [("Boroughs", "borough_list"), ("Universities", "university_list"),
                        ("Academic periods", "academicperiod_list"),
                        ("Services", "service_list"), ("Equipment", "equipment_list")]),
]
STUDENT_MENU = [
    ("My space", [("My profile", "my_profile"), ("My documents", "my_documents"),
                  ("My applications", "my_applications"), ("My stay", "my_stay"),
                  ("Maintenance", "request_list"), ("Complaints", "complaint_list"),
                  ("Bookings", "my_bookings"), ("Notifications", "notifications")]),
]


def nav(request):
    """Menu of templates/base.html."""
    u = request.user
    if not u.is_authenticated:
        return {}
    staff = user_has_role(u, STAFF)
    sections = [("", [("Dashboard", "home"), ("Availability search", "availability")])]
    sections += STAFF_MENU if staff else STUDENT_MENU
    if user_has_role(u, ["residence_manager", "finance_officer", "accommodation_officer"]):
        sections.append(("Analysis", [("Reports", "reports")]))
    if user_has_role(u, []):  # administrators only
        sections.append(("Admin", [("Audit journal", "audit_list")]))
    menu = []
    for title, items in sections:
        links = [(label, reverse(name)) for label, name in items]
        menu.append((title, [(label, url, request.path == url if url == "/"
                              else request.path.startswith(url)) for label, url in links]))
    return {
        "menu": menu, "is_staff_role": staff,
        "can_manage_properties": user_has_role(u, PROPERTY_MANAGERS),
        "can_admissions": user_has_role(u, ADMISSIONS),
        "unread": u.notifications.filter(is_read=False).count(),
    }
