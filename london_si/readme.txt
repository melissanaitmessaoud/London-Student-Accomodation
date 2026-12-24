London Student Living - Student Accommodation Management System
USTHB - L3 ISIL - Systemes d'information 2 - 2026/2027

INSTALL (first time)
  python -m venv venv
  source venv/bin/activate          (Windows: venv\Scripts\activate)
  pip install -r requirements.txt
  python manage.py makemigrations accounts residences finance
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
  reports       statistics and charts

SCREENS
  Properties    residences, buildings, floors, apartments, rooms, types, prices, facilities,
                unavailability periods, availability search with cost estimate
  Admissions    students, guarantors, documents, applications, proposals, reservations
  Agreements    versions, Right to Rent, check-in / check-out, closing
  Finance       schedule, invoices, payments, receipts, balances, deposits, reminders
  Services      maintenance, complaints, facility bookings
  Student side  sign-up, profile, documents, applications, stay, requests, notifications
  Analysis      role dashboards with shortcuts, reports and charts, audit journal
  Printing      "Print / PDF" buttons (use "Save as PDF" in the browser)
  Charts and styling load from a CDN, so the demo needs an Internet connection.
  Tests: python manage.py test

REACT FRONTEND   http://127.0.0.1:8000/app/
  Setup:   python manage.py makemigrations residences students
           python manage.py migrate
           python manage.py seed_showcase       (fictional homes and viewing times)
           python scripts/fetch_images.py       (Wikimedia Commons photos + credits)
  Source:  frontend/src     Build: cd frontend, npm install, npm run build
  API:     api/ (JSON, Django session + CSRF), mounted at /api/
  Public:  home, explore with filters and map, home details, viewing request
  Student: account, saved homes, profile, applications, proposals
  Staff management screens remain the Django pages.

GOOGLE MAPS
  Copy .env.example to .env and set GOOGLE_MAPS_API_KEY, then restart runserver.
  In Google Cloud: enable "Maps JavaScript API" and billing, and restrict the key
  to your websites (http://127.0.0.1:8000/* and http://localhost:8000/*).
  Never commit .env.
