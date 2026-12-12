from django.contrib import admin

from .models import Department, Equipment, Item

admin.site.register(Item)
admin.site.register(Equipment)
admin.site.register(Department)
