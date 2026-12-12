from django.db import models


class Item(models.Model):
    """Номенклатура: виноград, мезга, виноматериал, выжимка, дрожжи и т.д."""
    class Kind(models.TextChoices):
        MATERIAL = "material", "Материал"
        SEMI = "semi", "Полуфабрикат"
        PRODUCT = "product", "Продукт"
        BYPRODUCT = "byproduct", "Побочный продукт"

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=128)
    unit = models.CharField(max_length=16, default="кг")
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.MATERIAL)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]
        verbose_name = "Номенклатура"
        verbose_name_plural = "Номенклатура"

    def __str__(self):
        return f"{self.code} — {self.name}"


class Equipment(models.Model):
    """Оборудование: дробилка, пресс, ёмкость (tank), весы и т.д."""
    class Status(models.TextChoices):
        AVAILABLE = "available", "Доступно"
        BUSY = "busy", "Занято"
        MAINTENANCE = "maintenance", "В ремонте"
        BLOCKED = "blocked", "Заблокировано"

    inventory_no = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=128)
    capacity = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True,
                                   help_text="Объём или производительность")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.AVAILABLE)
    is_tank = models.BooleanField(default=False, help_text="Является ли ёмкостью для брожения")

    class Meta:
        ordering = ["inventory_no"]
        verbose_name = "Оборудование"
        verbose_name_plural = "Оборудование"

    def __str__(self):
        return f"{self.inventory_no} — {self.name}"


class Department(models.Model):
    """Подразделение: цех переработки, прессовое отделение, склад выжимки."""
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=128)

    class Meta:
        ordering = ["code"]
        verbose_name = "Подразделение"
        verbose_name_plural = "Подразделения"

    def __str__(self):
        return self.name
