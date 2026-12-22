London Student Living - Student Accommodation Management System
USTHB - L3 ISIL - Systemes d'information 2 - 2026/2027

INSTALL (first time)
  python -m venv venv
  source venv/bin/activate          (Windows: venv\Scripts\activate)
  pip install -r requirements.txt
  python manage.py migrate
  python manage.py seed_demo        (roles + demo data)
  python manage.py createsuperuser  (optional)
  python manage.py runserver

Open http://127.0.0.1:8000/   (admin: /admin/)
Demo staff accounts: <role>@lsl.test  (e.g. admin@lsl.test), password Demo1234!

APPS
  core          abstract base model (UUID id + timestamps), seed_demo command
  accounts      User (login by e-mail), Role, Notification, AuditLog
  residences    Borough, Residence, Building, Floor, Apartment, Room, AccommodationType,
                Price, Service, Equipment, SharedFacility, RoomStatusPeriod, RoomStatusHistory
  students      University, Student, Guarantor, Document
  applications  AcademicPeriod, Application, ApplicationChoice, Proposal, Reservation
  agreements    Agreement, RightToRentCheck, Inspection
  finance       Invoice, Payment, PaymentAllocation, SecurityDeposit
  maintenance   MaintenanceRequest, Complaint
  reports       dashboards and statistics (to do)

SCREENS (step A + B)
  Properties   residences, buildings, floors, rooms, types, prices, availability search
  Admissions   students, guarantors, universities, documents, applications
               (choices, completeness check, accept / reject / waiting list),
               proposals -> reservations (confirm runs the overlap rules)
  Business rules: applications/services.py     Role checks: core/permissions.py
  Generic CRUD builder: core/crud.py           Tests: python manage.py test
