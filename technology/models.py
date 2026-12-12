from django.db import models

from core.models import Equipment, Item


class NormativeDoc(models.Model):
    """Нормативный документ — основание техкарты."""
    class Status(models.TextChoices):
        DRAFT = "draft", "Проект"
        ACTIVE = "active", "Действует"
        ARCHIVED = "archived", "Архив"

    doc_number = models.CharField(max_length=64)
    title = models.CharField(max_length=256, blank=True)
    version = models.CharField(max_length=32, default="1.0")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)

    class Meta:
        unique_together = [("doc_number", "version")]
        ordering = ["doc_number", "-version"]
        verbose_name = "Нормативный документ"
        verbose_name_plural = "Нормативные документы"

    def __str__(self):
        return f"{self.doc_number} v.{self.version}"


class TechCard(models.Model):
    """Технологическая карта — управляющий поток А1/А2/А3."""
    class Route(models.TextChoices):
        WHITE = "white", "Белое"
        RED = "red", "Красное"
        ROSE = "rose", "Розовое"

    doc = models.OneToOneField(NormativeDoc, on_delete=models.PROTECT, related_name="tech_card")
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="tech_cards",
                             help_text="Номенклатура, на которую распространяется карта")
    route = models.CharField(max_length=16, choices=Route.choices)
    destemming = models.BooleanField(default=True, help_text="Требуется отделение гребней")
    ferm_temp_min = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    ferm_temp_max = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    ferm_days_plan = models.PositiveSmallIntegerField(null=True, blank=True)
    press_criteria = models.TextField(blank=True, help_text="Критерии готовности к прессованию")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Технологическая карта"
        verbose_name_plural = "Технологические карты"

    def __str__(self):
        return f"ТК {self.doc.doc_number} ({self.get_route_display()})"


class TechCardMaterial(models.Model):
    """Норма расхода материала на этапе (дрожжи, SO2 и т.д.)."""
    class Stage(models.TextChoices):
        CRUSHING = "crushing", "Дробление"
        FERMENTATION = "fermentation", "Брожение"
        PRESSING = "pressing", "Прессование"

    tech_card = models.ForeignKey(TechCard, on_delete=models.CASCADE, related_name="materials")
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="tech_card_materials")
    rate = models.DecimalField(max_digits=12, decimal_places=4,
                               help_text="Норма расхода на единицу продукции")
    unit = models.CharField(max_length=16, default="кг")
    stage = models.CharField(max_length=16, choices=Stage.choices)

    class Meta:
        unique_together = [("tech_card", "item", "stage")]
        verbose_name = "Норма расхода материала"
        verbose_name_plural = "Нормы расхода материалов"

    def __str__(self):
        return f"{self.item.code} × {self.rate} на {self.get_stage_display()}"


class Sanitation(models.Model):
    """Санитарная обработка оборудования (участвует в проверке готовности А2)."""
    class ReadyStatus(models.TextChoices):
        PASSED = "passed", "Пройдена"
        PENDING = "pending", "Ожидает"
        FAILED = "failed", "Не пройдена"

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="sanitations")
    performed_at = models.DateTimeField()
    performed_by = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                     null=True, blank=True, related_name="sanitations")
    ready_status = models.CharField(max_length=16, choices=ReadyStatus.choices,
                                    default=ReadyStatus.PENDING)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["-performed_at"]
        verbose_name = "Санитарная обработка"
        verbose_name_plural = "Санитарные обработки"

    def __str__(self):
        return f"{self.equipment.inventory_no}: {self.get_ready_status_display()}"


class MaintenanceWork(models.Model):
    """Работа ТОиР (участвует в проверке готовности А2)."""
    class WorkType(models.TextChoices):
        REPAIR = "repair", "Ремонт"
        INSPECTION = "inspection", "Осмотр"
        ADJUSTMENT = "adjustment", "Наладка"

    class Status(models.TextChoices):
        OPEN = "open", "Открыта"
        DONE = "done", "Закрыта"

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="maintenance_works")
    work_type = models.CharField(max_length=16, choices=WorkType.choices)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    responsible = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                    null=True, blank=True, related_name="maintenance_works")

    class Meta:
        ordering = ["-scheduled_at"]
        verbose_name = "Работа ТОиР"
        verbose_name_plural = "Работы ТОиР"

    def __str__(self):
        return f"{self.equipment.inventory_no}: {self.get_work_type_display()} ({self.get_status_display()})"
