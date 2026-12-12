from django.contrib import admin

from .models import (MaintenanceWork, NormativeDoc, Sanitation, TechCard,
                     TechCardMaterial)


class TechCardMaterialInline(admin.TabularInline):
    model = TechCardMaterial
    extra = 1


@admin.register(TechCard)
class TechCardAdmin(admin.ModelAdmin):
    list_display = ("__str__", "route", "destemming", "is_active")
    list_filter = ("route", "is_active")
    inlines = [TechCardMaterialInline]


@admin.register(NormativeDoc)
class NormativeDocAdmin(admin.ModelAdmin):
    list_display = ("doc_number", "version", "status")
    list_filter = ("status",)


admin.site.register(Sanitation)
admin.site.register(MaintenanceWork)
admin.site.register(TechCardMaterial)
