"""Generic CRUD for one model: list (search + filters), detail, create, edit, delete.

    urlpatterns = crud_urls(
        "residence", Residence, ResidenceForm,
        columns=[("Code", "code"), ("Borough", "borough")],
        search_fields=["code", "name"], filters=["borough", "status"],
    )

URL names produced: <name>_list, <name>_detail, <name>_create, <name>_update, <name>_delete.
Everybody allowed by `read_roles` can read; only `write_roles` can create/edit/delete.
"""
from django.contrib import messages
from django.db.models import ProtectedError, Q
from django.urls import path, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .services import audit
from .permissions import PROPERTY_MANAGERS, STAFF, RoleRequiredMixin


def _value(obj, dotted):
    """obj.a.b -> value, using the human label for fields with choices."""
    for part in dotted.split("."):
        if obj is None:
            return ""
        display = getattr(obj, f"get_{part}_display", None)
        obj = display() if display else getattr(obj, part)
        if callable(obj):
            obj = obj()
    if obj is None or obj == "":
        return "-"
    if obj is True:
        return "Yes"
    if obj is False:
        return "No"
    return obj


def crud_urls(name, model, form_class, columns, search_fields=(), filters=(),
              read_roles=STAFF, write_roles=PROPERTY_MANAGERS, title=None,
              detail_template=None, select_related=(), readonly=False, plural=None):
    plural = plural or f"{name}s"
    title = title or model._meta.verbose_name_plural.title()
    singular = model._meta.verbose_name.title()

    class Base(RoleRequiredMixin):
        pass

    class List(Base, ListView):
        allowed_roles = read_roles
        template_name = "crud/list.html"
        paginate_by = 20

        def get_paginate_by(self, queryset):
            return None if self.request.GET.get("print") else self.paginate_by

        def get_queryset(self):
            qs = model.objects.select_related(*select_related)
            q = self.request.GET.get("q", "").strip()
            if q and search_fields:
                cond = Q()
                for f in search_fields:
                    cond |= Q(**{f"{f}__icontains": q})
                qs = qs.filter(cond)
            for f in filters:
                val = self.request.GET.get(f)
                if val:
                    qs = qs.filter(**{f: val})
            return qs if qs.ordered else qs.order_by("pk")

        def get_context_data(self, **kw):
            ctx = super().get_context_data(**kw)
            rows = [
                {"obj": o, "cells": [_value(o, attr) for _, attr in columns]}
                for o in ctx["object_list"]
            ]
            filter_widgets = []
            for f in filters:
                field = model._meta.get_field(f)
                if field.choices:
                    options = [(v, l) for v, l in field.choices]
                else:  # foreign key
                    options = [(o.pk, str(o)) for o in field.related_model.objects.all()]
                filter_widgets.append({
                    "name": f, "label": field.verbose_name.title(), "options": options,
                    "selected": self.request.GET.get(f, ""),
                })
            params = self.request.GET.copy()
            params.pop("page", None)
            ctx.update(
                title=title, singular=singular, name=name, rows=rows,
                headers=[h for h, _ in columns], filter_widgets=filter_widgets,
                q=self.request.GET.get("q", ""), has_search=bool(search_fields),
                can_write=_can(self.request.user, write_roles) and not readonly,
                querystring=params.urlencode(),
            )
            return ctx

    class Detail(Base, DetailView):
        allowed_roles = read_roles
        template_name = detail_template or "crud/detail.html"

        def get_queryset(self):
            return model.objects.all()

        def get_context_data(self, **kw):
            ctx = super().get_context_data(**kw)
            ctx.update(
                title=str(self.object), name=name, singular=singular,
                can_write=_can(self.request.user, write_roles) and not readonly,
                fields=[(label, _value(self.object, attr)) for label, attr in columns],
            )
            return ctx

    class FormMixin(Base):
        allowed_roles = write_roles
        template_name = "crud/form.html"

        def get_form_class(self):
            return form_class

        def get_initial(self):
            # lets a link like /applications/new/?student=<id> pre-fill the form
            return self.request.GET.dict()

        def get_success_url(self):
            return reverse_lazy(f"{name}_list")

        def get_context_data(self, **kw):
            ctx = super().get_context_data(**kw)
            ctx.update(title=title, singular=singular, name=name)
            return ctx

        def form_valid(self, form):
            verb = "create" if form.instance._state.adding else "update"
            form.instance._changed_by = self.request.user
            response = super().form_valid(form)
            audit(self.request, f"{name}.{verb}", self.object)
            messages.success(self.request, f"{singular} saved.")
            return response

    class Create(FormMixin, CreateView):
        pass

    class Update(FormMixin, UpdateView):
        def get_queryset(self):
            return model.objects.all()

    class Delete(Base, DeleteView):
        allowed_roles = write_roles
        template_name = "crud/confirm_delete.html"
        success_url = reverse_lazy(f"{name}_list")

        def get_queryset(self):
            return model.objects.all()

        def get_context_data(self, **kw):
            ctx = super().get_context_data(**kw)
            ctx.update(title=title, singular=singular, name=name)
            return ctx

        def form_valid(self, form):
            pk = self.object.pk
            try:
                response = super().form_valid(form)
            except ProtectedError:
                messages.error(
                    self.request,
                    f"This {singular.lower()} is used by other records and cannot be deleted.")
                return self.render_to_response(self.get_context_data(form=form))
            self.object.pk = pk
            audit(self.request, f"{name}.delete", self.object)
            messages.success(self.request, f"{singular} deleted.")
            return response

    # Create needs the model to build the form
    Create.model = model
    Update.model = model
    urls = [
        path(f"{plural}/", List.as_view(), name=f"{name}_list"),
        path(f"{plural}/<uuid:pk>/", Detail.as_view(model=model), name=f"{name}_detail"),
    ]
    if not readonly:
        urls += [
            path(f"{plural}/new/", Create.as_view(), name=f"{name}_create"),
            path(f"{plural}/<uuid:pk>/edit/", Update.as_view(), name=f"{name}_update"),
            path(f"{plural}/<uuid:pk>/delete/", Delete.as_view(model=model), name=f"{name}_delete"),
        ]
    return urls


def _can(user, roles):
    from .permissions import user_has_role
    return user_has_role(user, roles)
