from django.contrib import admin

from .models import (Batch, BatchLink, BatchTransfer, MaterialUsage,
                     ProcessOperation, ProcessingCard)


class BatchLinkInline(admin.TabularInline):
    model = BatchLink
    fk_name = "source_batch"
    extra = 0


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ("batch_no", "item", "quantity", "status", "created_at")
    list_filter = ("status", "item")
    search_fields = ("batch_no",)
    inlines = [BatchLinkInline]


class MaterialUsageInline(admin.TabularInline):
    model = MaterialUsage
    extra = 0


@admin.register(ProcessOperation)
class ProcessOperationAdmin(admin.ModelAdmin):
    list_display = ("card", "operation_type", "equipment", "started_at", "finished_at")
    list_filter = ("operation_type",)
    inlines = [MaterialUsageInline]


@admin.register(ProcessingCard)
class ProcessingCardAdmin(admin.ModelAdmin):
    list_display = ("card_no", "grape_batch", "tech_card", "tank", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("card_no",)


@admin.register(BatchTransfer)
class BatchTransferAdmin(admin.ModelAdmin):
    list_display = ("act_no", "batch", "quantity", "transferred_at", "is_confirmed")
    search_fields = ("act_no", "batch__batch_no")


admin.site.register(BatchLink)
admin.site.register(MaterialUsage)
