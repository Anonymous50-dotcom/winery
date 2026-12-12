from django.db import models

from core.models import Department, Equipment, Item


class Batch(models.Model):
    """Партия — центральная сущность прослеживаемости."""
    class Status(models.TextChoices):
        RECEIVED = "received", "Принята"
        IN_WORK = "in_work", "В работе"
        READY = "ready", "Готова"
        TRANSFERRED = "transferred", "Передана"
        REJECTED = "rejected", "Забракована"

    batch_no = models.CharField(max_length=32, unique=True)
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="batches")
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    harvest_year = models.PositiveSmallIntegerField(null=True, blank=True)
    equipment = models.ForeignKey(Equipment, on_delete=models.PROTECT,
                                   null=True, blank=True, related_name="batches")
    department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                    null=True, blank=True, related_name="batches")
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=16, choices=Status.choices,
                               default=Status.RECEIVED)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["batch_no"]),
            models.Index(fields=["item", "status"]),
        ]
        verbose_name = "Партия"
        verbose_name_plural = "Партии"

    def __str__(self):
        return f"{self.batch_no} ({self.item.name})"


class ProcessingCard(models.Model):
    """Карточка переработки — создаётся на шаге А1."""
    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        CRUSHING = "crushing", "Дробление"
        FERMENTATION = "fermentation", "Брожение"
        PRESSING = "pressing", "Прессование"
        DONE = "done", "Завершена"
        CANCELLED = "cancelled", "Отменена"

    card_no = models.CharField(max_length=32, unique=True)
    grape_batch = models.ForeignKey(Batch, on_delete=models.PROTECT,
                                     related_name="processing_cards")
    tech_card = models.ForeignKey("technology.TechCard", on_delete=models.PROTECT,
                                   related_name="cards")
    tank = models.ForeignKey(Equipment, on_delete=models.PROTECT,
                              null=True, blank=True, related_name="cards_as_tank")
    technologist = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                      related_name="cards_as_technologist")
    operator = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                  related_name="cards_as_operator")
    created_at = models.DateTimeField(auto_now_add=True)
    press_allowed_at = models.DateTimeField(null=True, blank=True)
    press_allowed_by = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                          null=True, blank=True,
                                          related_name="press_approvals")
    status = models.CharField(max_length=16, choices=Status.choices,
                               default=Status.DRAFT)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Карточка переработки"
        verbose_name_plural = "Карточки переработки"

    def __str__(self):
        return f"{self.card_no} ({self.get_status_display()})"


class ProcessOperation(models.Model):
    """Технологическая операция: дробление, брожение, прессование."""
    class Type(models.TextChoices):
        CRUSHING = "crushing", "Дробление"
        FERMENTATION = "fermentation", "Брожение"
        PRESSING = "pressing", "Прессование"

    card = models.ForeignKey(ProcessingCard, on_delete=models.CASCADE,
                              related_name="operations")
    operation_type = models.CharField(max_length=16, choices=Type.choices)
    equipment = models.ForeignKey(Equipment, on_delete=models.PROTECT,
                                   related_name="operations")
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True, blank=True)
    operator = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                  related_name="operations")
    act_no = models.CharField(max_length=32, blank=True,
                              help_text="Номер акта (для прессования)")

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["operation_type", "started_at"])]
        verbose_name = "Технологическая операция"
        verbose_name_plural = "Технологические операции"

    def __str__(self):
        return f"{self.get_operation_type_display()} по {self.card.card_no}"


class BatchLink(models.Model):
    """Связь партий: из source_batch через операцию получилась result_batch."""
    source_batch = models.ForeignKey(Batch, on_delete=models.PROTECT,
                                      related_name="links_out")
    result_batch = models.ForeignKey(Batch, on_delete=models.PROTECT,
                                      related_name="links_in")
    operation = models.ForeignKey(ProcessOperation, on_delete=models.PROTECT,
                                   related_name="batch_links")
    quantity = models.DecimalField(max_digits=12, decimal_places=3)

    class Meta:
        unique_together = [("source_batch", "result_batch", "operation")]
        verbose_name = "Связь партий"
        verbose_name_plural = "Связи партий (прослеживаемость)"

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.source_batch_id and self.source_batch_id == self.result_batch_id:
            raise ValidationError("Партия не может ссылаться на саму себя.")

    def __str__(self):
        return f"{self.source_batch.batch_no} → {self.result_batch.batch_no}"


class MaterialUsage(models.Model):
    """Расход материала на операции (дрожжи, SO2 и т.д.)."""
    operation = models.ForeignKey(ProcessOperation, on_delete=models.CASCADE,
                                    related_name="material_usages")
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="material_usages")
    material_batch = models.ForeignKey(Batch, on_delete=models.PROTECT,
                                        null=True, blank=True, related_name="used_as_material")
    quantity = models.DecimalField(max_digits=12, decimal_places=4)

    class Meta:
        verbose_name = "Расход материала"
        verbose_name_plural = "Расход материалов"

    def __str__(self):
        return f"{self.item.code}: {self.quantity}"


class BatchTransfer(models.Model):
    """Акт передачи партии в другое подразделение (шаг А4)."""
    act_no = models.CharField(max_length=32, unique=True)
    batch = models.ForeignKey(Batch, on_delete=models.PROTECT, related_name="transfers")
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    from_department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                         related_name="transfers_out")
    to_department = models.ForeignKey(Department, on_delete=models.PROTECT,
                                       related_name="transfers_in")
    transferred_at = models.DateTimeField()
    transferred_by = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                        related_name="transfers_sent")
    received_by = models.ForeignKey("auth.User", on_delete=models.PROTECT,
                                     null=True, blank=True, related_name="transfers_received")
    received_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-transferred_at"]
        verbose_name = "Акт передачи партии"
        verbose_name_plural = "Акты передачи партий"

    @property
    def is_confirmed(self):
        return self.received_by_id is not None and self.received_at is not None

    def __str__(self):
        return f"{self.act_no} ({self.batch.batch_no})"
