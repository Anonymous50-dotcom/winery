from django.core.exceptions import ValidationError
from django.db import models

from core.models import Item


class ControlPoint(models.Model):
    """Точка контроля — где именно проверяем."""
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=128)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["code"]
        verbose_name = "Точка контроля"
        verbose_name_plural = "Точки контроля"

    def __str__(self):
        return f"{self.code} — {self.name}"


class Indicator(models.Model):
    """Показатель: температура, плотность, сахар, кислотность..."""
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=128)
    unit = models.CharField(max_length=16)

    class Meta:
        ordering = ["code"]
        verbose_name = "Показатель"
        verbose_name_plural = "Показатели"

    def __str__(self):
        return f"{self.name}, {self.unit}"


class IndicatorNorm(models.Model):
    """Норматив показателя для точки контроля и номенклатуры."""
    indicator = models.ForeignKey(Indicator, on_delete=models.CASCADE, related_name="norms")
    control_point = models.ForeignKey(ControlPoint, on_delete=models.CASCADE, related_name="norms")
    item = models.ForeignKey(Item, on_delete=models.PROTECT, null=True, blank=True,
                             related_name="indicator_norms")
    min_value = models.DecimalField(max_digits=12, decimal_places=4)
    max_value = models.DecimalField(max_digits=12, decimal_places=4)
    frequency = models.CharField(max_length=64, blank=True,
                                 help_text="Периодичность, например «каждые 12 часов»")

    class Meta:
        unique_together = [("indicator", "control_point", "item")]
        verbose_name = "Норматив показателя"
        verbose_name_plural = "Нормативы показателей"

    def clean(self):
        if self.min_value is not None and self.max_value is not None \
                and self.min_value > self.max_value:
            raise ValidationError("Минимум не может быть больше максимума.")

    def __str__(self):
        return f"{self.indicator.code} [{self.min_value}..{self.max_value}]"


class Sample(models.Model):
    """Проба, отобранная для анализа."""
    sample_no = models.CharField(max_length=32, unique=True)
    batch = models.ForeignKey("production.Batch", on_delete=models.PROTECT, related_name="samples")
    control_point = models.ForeignKey(ControlPoint, on_delete=models.PROTECT)
    sampled_at = models.DateTimeField()
    sampled_by = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                    related_name="samples_taken")

    class Meta:
        ordering = ["-sampled_at"]
        verbose_name = "Проба"
        verbose_name_plural = "Пробы"

    def __str__(self):
        return self.sample_no


class TestReport(models.Model):
    """Протокол испытаний."""
    class ReportType(models.TextChoices):
        INPUT = "input", "Входной контроль"
        FERMENTATION = "fermentation", "Контроль брожения"
        OUTPUT = "output", "Контроль готовой продукции"

    class Conclusion(models.TextChoices):
        PASSED = "passed", "Соответствует"
        FAILED = "failed", "Не соответствует"
        PENDING = "pending", "На рассмотрении"

    report_no = models.CharField(max_length=32, unique=True)
    sample = models.ForeignKey(Sample, on_delete=models.PROTECT, null=True, blank=True,
                                related_name="reports")
    batch = models.ForeignKey("production.Batch", on_delete=models.PROTECT,
                               null=True, blank=True, related_name="test_reports")
    report_type = models.CharField(max_length=16, choices=ReportType.choices)
    tested_on = models.DateField()
    tester = models.ForeignKey("auth.User", on_delete=models.PROTECT, related_name="test_reports")
    conclusion = models.CharField(max_length=16, choices=Conclusion.choices,
                                   default=Conclusion.PENDING,
                                   help_text="Итоговый вывод протокола")

    class Meta:
        ordering = ["-tested_on"]
        verbose_name = "Протокол испытаний"
        verbose_name_plural = "Протоколы испытаний"

    def __str__(self):
        return f"{self.report_no} ({self.get_conclusion_display()})"


class TestResult(models.Model):
    """Результат по конкретному показателю внутри протокола."""
    report = models.ForeignKey(TestReport, on_delete=models.CASCADE, related_name="results")
    indicator = models.ForeignKey(Indicator, on_delete=models.PROTECT)
    value_num = models.DecimalField(max_digits=12, decimal_places=4)
    min_value = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    max_value = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True)
    is_compliant = models.BooleanField(null=True, blank=True)

    class Meta:
        unique_together = [("report", "indicator")]
        verbose_name = "Результат испытания"
        verbose_name_plural = "Результаты испытаний"

    def save(self, *args, **kwargs):
        if self.min_value is not None and self.max_value is not None:
            self.is_compliant = self.min_value <= self.value_num <= self.max_value
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.indicator.code}: {self.value_num}"


class Measurement(models.Model):
    """Замер в журнале брожения."""
    batch = models.ForeignKey("production.Batch", on_delete=models.PROTECT,
                               related_name="measurements")
    operation = models.ForeignKey("production.ProcessOperation", on_delete=models.PROTECT,
                                    null=True, blank=True, related_name="measurements")
    indicator = models.ForeignKey(Indicator, on_delete=models.PROTECT)
    control_point = models.ForeignKey(ControlPoint, on_delete=models.PROTECT, null=True, blank=True)
    equipment = models.ForeignKey("core.Equipment", on_delete=models.PROTECT,
                                   null=True, blank=True)
    measured_at = models.DateTimeField()
    value_num = models.DecimalField(max_digits=12, decimal_places=4)
    measured_by = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                     related_name="measurements")
    is_compliant = models.BooleanField(null=True, blank=True)

    class Meta:
        ordering = ["-measured_at"]
        indexes = [models.Index(fields=["batch", "indicator"]), models.Index(fields=["measured_at"])]
        verbose_name = "Замер"
        verbose_name_plural = "Замеры"

    def __str__(self):
        return f"{self.indicator.code}={self.value_num} @ {self.measured_at:%d.%m.%Y %H:%M}"


class Nonconformity(models.Model):
    """Несоответствие — сигнал для процесса П3."""
    class Status(models.TextChoices):
        OPEN = "open", "Открыто"
        IN_PROGRESS = "in_progress", "В работе"
        CLOSED = "closed", "Закрыто"

    nc_no = models.CharField(max_length=32, unique=True)
    detected_at = models.DateTimeField(auto_now_add=True)
    detected_by = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                     related_name="nonconformities")
    source = models.CharField(max_length=32, default="measurement",
                              help_text="measurement, test_report, manual")
    measurement = models.ForeignKey(Measurement, on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name="nonconformities")
    test_report = models.ForeignKey(TestReport, on_delete=models.SET_NULL,
                                     null=True, blank=True, related_name="nonconformities")
    description = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-detected_at"]
        verbose_name = "Несоответствие"
        verbose_name_plural = "Несоответствия"

    def __str__(self):
        return f"{self.nc_no} ({self.get_status_display()})"
