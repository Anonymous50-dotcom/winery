from django.contrib import admin

from .models import (ControlPoint, Indicator, IndicatorNorm, Measurement,
                     Nonconformity, Sample, TestReport, TestResult)


class TestResultInline(admin.TabularInline):
    model = TestResult
    extra = 1


@admin.register(TestReport)
class TestReportAdmin(admin.ModelAdmin):
    list_display = ("report_no", "report_type", "tested_on", "conclusion")
    list_filter = ("report_type", "conclusion")
    inlines = [TestResultInline]


@admin.register(Measurement)
class MeasurementAdmin(admin.ModelAdmin):
    list_display = ("batch", "indicator", "value_num", "measured_at", "is_compliant")
    list_filter = ("indicator", "is_compliant")


@admin.register(Nonconformity)
class NonconformityAdmin(admin.ModelAdmin):
    list_display = ("nc_no", "detected_at", "status", "source")
    list_filter = ("status", "source")


admin.site.register(ControlPoint)
admin.site.register(Indicator)
admin.site.register(IndicatorNorm)
admin.site.register(Sample)
admin.site.register(TestResult)
