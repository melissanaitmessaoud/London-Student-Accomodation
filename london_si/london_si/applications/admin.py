from django.apps import apps
from django.contrib import admin

# Register every model of this app in the admin so you get a free CRUD
# interface (create / edit / search / delete) from day one.
for model in apps.get_app_config("applications").get_models():
    try:
        admin.site.register(model)
    except admin.sites.AlreadyRegistered:
        pass
