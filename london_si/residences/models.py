from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from core.models import BaseModel


class Borough(BaseModel):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Residence(BaseModel):
    ACTIVE, INACTIVE = "active", "inactive"
    STATUS_CHOICES = [(ACTIVE, "Active"), (INACTIVE, "Inactive")]

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=150)
    address = models.CharField(max_length=255)
    postcode = models.CharField(max_length=10)  # UK postcodes contain letters
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=ACTIVE)
    borough = models.ForeignKey(Borough, on_delete=models.PROTECT, related_name="residences")
    description = models.TextField(blank=True)
    photo = models.ImageField(upload_to="residences/", null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="managed_residences",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class Building(BaseModel):
    name = models.CharField(max_length=100)
    residence = models.ForeignKey(Residence, on_delete=models.CASCADE, related_name="buildings")

    def __str__(self):
        return f"{self.residence.code} / {self.name}"


class Floor(BaseModel):
    floor_number = models.IntegerField()
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name="floors")

    class Meta:
        unique_together = ("building", "floor_number")
        ordering = ["building", "floor_number"]

    def __str__(self):
        return f"{self.building} / floor {self.floor_number}"


class Apartment(BaseModel):
    apartment_number = models.CharField(max_length=20)
    surface_area = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    floor = models.ForeignKey(Floor, on_delete=models.CASCADE, related_name="apartments")

    class Meta:
        unique_together = ("floor", "apartment_number")

    def __str__(self):
        return f"Apt {self.apartment_number} ({self.floor})"


class Service(BaseModel):
    """SERVICE table (Internet, cleaning, ...)."""
    name = models.CharField(max_length=100, unique=True)

    def __str__(self):
        return self.name


class Equipment(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    description = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return self.name


class AccommodationType(BaseModel):
    SINGLE, ENSUITE, STUDIO, SHARED = "single_room", "en_suite", "studio", "shared_flat"
    TYPE_CHOICES = [
        (SINGLE, "Single room"), (ENSUITE, "En-suite"),
        (STUDIO, "Studio"), (SHARED, "Shared flat"),
    ]
    MANDATORY, OPTIONAL, NOT_REQUIRED = "mandatory", "optional", "not_required"
    GUARANTOR_CHOICES = [
        (MANDATORY, "Mandatory"), (OPTIONAL, "Optional"), (NOT_REQUIRED, "Not required"),
    ]

    type = models.CharField(max_length=20, choices=TYPE_CHOICES, unique=True)
    capacity = models.PositiveIntegerField(default=1)
    surface = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    private_bathroom = models.BooleanField(default=False)
    furniture = models.CharField(max_length=255, blank=True)
    accessibility = models.CharField(max_length=255, blank=True)
    guarantor_policy = models.CharField(
        max_length=15, choices=GUARANTOR_CHOICES, default=OPTIONAL
    )
    services = models.ManyToManyField(Service, blank=True, related_name="accommodation_types")

    def __str__(self):
        return self.get_type_display()


class Price(BaseModel):
    WEEKLY, MONTHLY = "weekly", "monthly"
    FREQUENCY_CHOICES = [(WEEKLY, "Per week"), (MONTHLY, "Per month")]

    residence = models.ForeignKey(Residence, on_delete=models.CASCADE, related_name="prices")
    accommodation_type = models.ForeignKey(
        AccommodationType, on_delete=models.CASCADE, related_name="prices"
    )
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    payment_frequency = models.CharField(max_length=10, choices=FREQUENCY_CHOICES)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    included_charges = models.CharField(
        max_length=255, blank=True, help_text="e.g. Internet, water, electricity"
    )

    class Meta:
        ordering = ["-start_date"]

    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    conditions = models.CharField(max_length=255, blank=True,
                                  help_text="Conditions of the discount")

    @property
    def net_amount(self):
        return self.amount * (100 - (self.discount_percent or 0)) / 100

    def clean(self):
        if self.discount_percent is not None and not 0 <= self.discount_percent <= 100:
            raise ValidationError("The discount must be between 0 and 100.")
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError("end_date must be after start_date")

    def __str__(self):
        return f"{self.residence.code} {self.accommodation_type} {self.amount}/{self.payment_frequency}"


class SharedFacility(BaseModel):
    STUDY, LAUNDRY, LOUNGE, RECEPTION, BIKE = (
        "study_room", "laundry_room", "lounge", "reception", "bicycle_storage",
    )
    CATEGORY_CHOICES = [
        (STUDY, "Study room"), (LAUNDRY, "Laundry room"), (LOUNGE, "Lounge"),
        (RECEPTION, "Reception"), (BIKE, "Bicycle storage"),
    ]
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    residence = models.ForeignKey(Residence, on_delete=models.CASCADE, related_name="facilities")

    def __str__(self):
        return f"{self.name} ({self.residence.code})"


class Room(BaseModel):
    AVAILABLE, RESERVED, OCCUPIED = "available", "reserved", "occupied"
    PREPARING, MAINTENANCE, UNAVAILABLE = "preparing", "maintenance", "unavailable"
    STATUS_CHOICES = [
        (AVAILABLE, "Available"), (RESERVED, "Temporarily reserved"),
        (OCCUPIED, "Occupied"), (PREPARING, "Being prepared"),
        (MAINTENANCE, "Under maintenance"), (UNAVAILABLE, "Unavailable"),
    ]

    room_number = models.CharField(max_length=20)
    surface_area = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    description = models.TextField(blank=True)
    capacity = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=AVAILABLE)
    available_from = models.DateField(null=True, blank=True)
    photo = models.ImageField(upload_to="rooms/", null=True, blank=True)

    floor = models.ForeignKey(Floor, on_delete=models.PROTECT, related_name="rooms")
    # a studio / single room is not inside an apartment -> nullable
    apartment = models.ForeignKey(
        Apartment, on_delete=models.SET_NULL, null=True, blank=True, related_name="rooms"
    )
    accommodation_type = models.ForeignKey(
        AccommodationType, on_delete=models.PROTECT, related_name="rooms"
    )
    equipments = models.ManyToManyField(Equipment, blank=True, related_name="rooms")

    class Meta:
        unique_together = ("floor", "room_number")
        ordering = ["floor", "room_number"]

    @property
    def residence(self):
        return self.floor.building.residence

    # ---------- business rules (Section 2) ----------
    def is_available_ignoring_reservations(self, start, end):
        """False if a maintenance / unavailability period overlaps [start, end]."""
        if self.available_from and start < self.available_from:
            return False
        flags = [self.MAINTENANCE, self.UNAVAILABLE]
        # a status set by hand without any current dated period blocks the room
        if self.status in flags and not self.status_periods.filter(
                status__in=flags, end_date__gte=date.today()).exists():
            return False
        blocked = self.status_periods.filter(
            status__in=[self.MAINTENANCE, self.UNAVAILABLE], start_date__lte=end
        ).filter(models.Q(end_date__isnull=True) | models.Q(end_date__gte=start))
        return not blocked.exists()

    def is_available(self, start, end):
        """True if the room can be offered for [start, end]: no maintenance /
        unavailability period AND no overlapping confirmed reservation."""
        if not self.is_available_ignoring_reservations(start, end):
            return False
        return not self.reservations.filter(
            status="confirmed", start_date__lte=end, end_date__gte=start
        ).exists()

    def __str__(self):
        return f"{self.residence.code}-{self.room_number}"


class RoomStatusPeriod(BaseModel):
    """Periods of maintenance / unavailability (Section 2 'Gestion des periodes')."""
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="status_periods")
    status = models.CharField(
        max_length=15, choices=Room.STATUS_CHOICES, default=Room.MAINTENANCE
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True)
    maintenance_request = models.ForeignKey(
        "maintenance.MaintenanceRequest", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="status_periods",
    )

    def clean(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValidationError("end_date must be after start_date")

    def __str__(self):
        return f"{self.room} {self.status} from {self.start_date}"


class RoomStatusHistory(BaseModel):
    """History of every status change (required: 'L'historique des changements
    de statut devra etre conserve'). NEW table, missing from the MCD."""
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="status_history")
    old_status = models.CharField(max_length=15, choices=Room.STATUS_CHOICES)
    new_status = models.CharField(max_length=15, choices=Room.STATUS_CHOICES)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    comment = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "room status histories"


class FacilityBooking(BaseModel):
    """Reservation of a shared space by a resident."""
    BOOKED, CANCELLED = "booked", "cancelled"
    facility = models.ForeignKey(SharedFacility, on_delete=models.CASCADE,
                                 related_name="bookings")
    student = models.ForeignKey("students.Student", on_delete=models.CASCADE,
                                related_name="bookings")
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(max_length=10, default=BOOKED,
                              choices=[(BOOKED, "Booked"), (CANCELLED, "Cancelled")])

    class Meta:
        ordering = ["-date", "start_time"]

    def clean(self):
        if not (self.facility_id and self.date and self.start_time and self.end_time):
            return
        if self.end_time <= self.start_time:
            raise ValidationError("The end time must be after the start time.")
        if self.status == self.BOOKED:
            if self.date < date.today():
                raise ValidationError("The date is in the past.")
            overlapping = FacilityBooking.objects.filter(
                facility=self.facility_id, date=self.date, status=self.BOOKED,
                start_time__lt=self.end_time, end_time__gt=self.start_time).exclude(pk=self.pk)
            if overlapping.count() >= (self.facility.capacity or 1):
                raise ValidationError("This space is full at that time.")

    def __str__(self):
        return f"{self.facility} {self.date} {self.start_time}"


class ViewingSlot(BaseModel):
    """A visit time offered by staff. Nothing is bookable unless it exists here."""
    residence = models.ForeignKey(Residence, on_delete=models.CASCADE,
                                  related_name="viewing_slots")
    starts_at = models.DateTimeField()
    capacity = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["starts_at"]
        unique_together = ("residence", "starts_at")

    def free_places(self):
        return max(self.capacity - self.requests.exclude(status="cancelled")
                   .exclude(status="declined").count(), 0)

    def __str__(self):
        return f"{self.residence.code} {self.starts_at:%d %b %Y %H:%M}"


class ViewingRequest(BaseModel):
    REQUESTED, CONFIRMED, DECLINED, CANCELLED = "requested", "confirmed", "declined", "cancelled"
    slot = models.ForeignKey(ViewingSlot, on_delete=models.CASCADE, related_name="requests")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="viewing_requests")
    accommodation_type = models.ForeignKey(AccommodationType, on_delete=models.SET_NULL,
                                           null=True, blank=True, related_name="+")
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=30)
    message = models.TextField(blank=True)
    status = models.CharField(max_length=10, default=REQUESTED, choices=[
        (REQUESTED, "Requested"), (CONFIRMED, "Confirmed"),
        (DECLINED, "Declined"), (CANCELLED, "Cancelled")])

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} - {self.slot}"


class Favourite(BaseModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="favourites")
    residence = models.ForeignKey(Residence, on_delete=models.CASCADE, related_name="+")
    accommodation_type = models.ForeignKey(AccommodationType, on_delete=models.CASCADE,
                                           related_name="+")

    class Meta:
        unique_together = ("user", "residence", "accommodation_type")
