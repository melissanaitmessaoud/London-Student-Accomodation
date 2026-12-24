"""Three generic pages (table, detail, form) shared by all the workflow screens."""
from collections import namedtuple

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import render
from django.urls import reverse

from applications.services import RuleError

Link = namedtuple("Link", "text url")


def button(label, name, *args, post=True, style="primary", query=""):
    return {"label": label, "url": reverse(name, args=args) + query,
            "post": post, "style": style}


def section(title, headers, rows):
    return {"title": title, "headers": headers, "rows": rows}


def page_table(request, title, headers, rows, form=None, buttons=(), note=""):
    return render(request, "ui/table.html", {
        "title": title, "headers": headers, "rows": rows, "form": form,
        "buttons": buttons, "note": note})


def page_detail(request, title, fields, badge="", buttons=(), sections=(), note=""):
    return render(request, "ui/detail.html", {
        "title": title, "fields": fields, "badge": badge, "buttons": buttons,
        "sections": sections, "note": note})


def page_form(request, title, form, cancel_url, submit="Save", note=""):
    return render(request, "ui/form.html", {
        "title": title, "form": form, "cancel_url": cancel_url, "submit": submit, "note": note})


def run(request, action, success):
    """Run a business action and show its result as a message. True if it worked."""
    try:
        action()
    except RuleError as e:
        messages.error(request, str(e))
        return False
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
        return False
    messages.success(request, success)
    return True
