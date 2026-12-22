import uuid

from django.db import models


class BaseModel(models.Model):
    """Abstract base: every table has a UUID primary key (as in the MCD)
    plus creation / update timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
