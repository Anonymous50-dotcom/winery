from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from core.models import Item
from technology.models import MaintenanceWork, Sanitation
from .models import (Batch, BatchLink, BatchTransfer, MaterialUsage,
                     ProcessOperation, ProcessingCard)


class EquipmentNotReady(Exception):
    """Оборудование не прошло проверку готовности."""


def next_batch_no(prefix: str) -> str:
    year = timezone.now().year
    like = f"{prefix}-{year}-"
    last = Batch.objects.filter(batch_no__startswith=like).order_by("-batch_no").first()
    seq = 1 if last is None else int(last.batch_no.split("-")[-1]) + 1
    return f"{like}{seq:04d}"


def next_card_no() -> str:
    year = timezone.now().year
    like = f"PC-{year}-"
    last = ProcessingCard.objects.filter(card_no__startswith=like).order_by("-card_no").first()
    seq = 1 if last is None else int(last.card_no.split("-")[-1]) + 1
    return f"{like}{seq:04d}"


def check_equipment_ready(equipment) -> tuple[bool, str]:
    """Проверка готовности: санитария пройдена, открытых работ ТОиР нет."""
    last_sanitation = Sanitation.objects.filter(
        equipment=equipment, ready_status=Sanitation.ReadyStatus.PASSED
    ).order_by("-performed_at").first()
    if last_sanitation is None:
        return False, "Нет записи о пройденной санитарной обработке."

    open_works = MaintenanceWork.objects.filter(
        equipment=equipment, status=MaintenanceWork.Status.OPEN
    ).exists()
    if open_works:
        return False, "Есть незакрытые работы ТОиР."

    if equipment.status in (equipment.Status.MAINTENANCE, equipment.Status.BLOCKED):
        return False, f"Оборудование в статусе «{equipment.get_status_display()}»."

    return True, ""


@transaction.atomic
def register_crushing(card, equipment, operator, started_at, finished_at,
                      must_quantity, destemming=None):
    """Шаг А2: журнал дробления + партия мезги + связь прослеживаемости."""
    ready, reason = check_equipment_ready(equipment)
    if not ready:
        raise EquipmentNotReady(reason)

    qty = Decimal(str(must_quantity))
    if qty > card.grape_batch.quantity:
        raise ValueError("Масса мезги больше массы принятой партии винограда.")

    op = ProcessOperation.objects.create(
        card=card,
        operation_type=ProcessOperation.Type.CRUSHING,
        equipment=equipment,
        started_at=started_at,
        finished_at=finished_at,
        operator=operator,
    )

    must = Batch.objects.create(
        batch_no=next_batch_no("MEZGA"),
        item=Item.objects.get(code="mezga"),
        quantity=qty,
        equipment=equipment,
        department=equipment.department if hasattr(equipment, "department") else None,
        status=Batch.Status.IN_WORK,
    )
    BatchLink.objects.create(
        source_batch=card.grape_batch, result_batch=must, operation=op, quantity=qty,
    )

    card.grape_batch.status = Batch.Status.IN_WORK
    card.grape_batch.save(update_fields=["status"])
    card.status = ProcessingCard.Status.CRUSHING
    card.save(update_fields=["status"])
    return op, must


@transaction.atomic
def register_materials(card, operation, usages: list[dict]):
    """Внести материалы по техкарте (шаг А3, поток 9)."""
    created = []
    for row in usages:
        item = Item.objects.get(pk=row["item"])
        created.append(MaterialUsage.objects.create(
            operation=operation,
            item=item,
            material_batch_id=row.get("material_batch"),
            quantity=row["quantity"],
        ))
    return created


def check_material_rates(card, operation) -> list[str]:
    """Сверка фактического расхода с нормами техкарты по данному этапу."""
    warnings = []
    stage_map = {
        ProcessOperation.Type.CRUSHING: "crushing",
        ProcessOperation.Type.FERMENTATION: "fermentation",
        ProcessOperation.Type.PRESSING: "pressing",
    }
    stage = stage_map.get(operation.operation_type)
    base_qty = Decimal(card.grape_batch.quantity)
    for usage in operation.material_usages.select_related("item"):
        norm = card.tech_card.materials.filter(item=usage.item, stage=stage).first()
        if norm is None:
            warnings.append(f"Для {usage.item.code} нет нормы на этапе «{stage}».")
            continue
        norm_qty = norm.rate * base_qty
        if Decimal(usage.quantity) > norm_qty * Decimal("1.1"):
            warnings.append(
                f"Перерасход {usage.item.code}: {usage.quantity} против нормы {norm_qty}."
            )
    return warnings


@transaction.atomic
def allow_pressing(card, user, comment=""):
    """Шаг А3: разрешение прессования после оценки результатов."""
    fermentation = card.operations.filter(
        operation_type=ProcessOperation.Type.FERMENTATION
    ).order_by("-started_at").first()
    if fermentation is None:
        raise ValueError("Нет зарегистрированной операции брожения.")

    open_nc = card.grape_batch.nonconformity_set.filter(status="open").exists() \
        if hasattr(card.grape_batch, "nonconformity_set") else False

    card.press_allowed_at = timezone.now()
    card.press_allowed_by = user
    card.status = ProcessingCard.Status.PRESSING
    card.save(update_fields=["press_allowed_at", "press_allowed_by", "status"])
    return card, open_nc


@transaction.atomic
def register_pressing(card, must_batch, equipment, operator, started_at, finished_at,
                      wine_quantity, pomace_quantity, act_no, destination_department=None):
    """Шаг А4: операция прессования, две партии на выходе, связь с мезгой."""
    if card.press_allowed_at is None:
        raise ValueError("Прессование не разрешено технологом.")

    wine_qty = Decimal(str(wine_quantity))
    pomace_qty = Decimal(str(pomace_quantity))
    if wine_qty + pomace_qty > Decimal(must_batch.quantity):
        raise ValueError("Сумма выходов превышает массу сброженной мезги.")

    op = ProcessOperation.objects.create(
        card=card,
        operation_type=ProcessOperation.Type.PRESSING,
        equipment=equipment,
        started_at=started_at,
        finished_at=finished_at,
        operator=operator,
        act_no=act_no,
    )

    outputs = {}
    for item_code, qty, status in (
        ("wine_material", wine_qty, Batch.Status.READY),
        ("pomace", pomace_qty, Batch.Status.READY),
    ):
        batch = Batch.objects.create(
            batch_no=next_batch_no(item_code.upper()[:5]),
            item=Item.objects.get(code=item_code),
            quantity=qty,
            equipment=equipment,
            department=destination_department,
            status=status,
        )
        BatchLink.objects.create(
            source_batch=must_batch, result_batch=batch, operation=op, quantity=qty,
        )
        outputs[item_code] = batch

    must_batch.status = Batch.Status.IN_WORK
    must_batch.save(update_fields=["status"])

    card.status = ProcessingCard.Status.DONE
    card.save(update_fields=["status"])
    return op, outputs


@transaction.atomic
def register_transfer(batch, from_department, to_department, quantity, act_no, user):
    """Оформить передачу партии (шаг А4, поток 19)."""
    transfer = BatchTransfer.objects.create(
        act_no=act_no,
        batch=batch,
        quantity=quantity,
        from_department=from_department,
        to_department=to_department,
        transferred_at=timezone.now(),
        transferred_by=user,
    )
    return transfer


@transaction.atomic
def confirm_transfer(transfer, user):
    """Подтвердить приёмку — только тогда партия становится «передана»."""
    from django.utils import timezone as tz
    if transfer.received_by_id is not None:
        raise ValueError("Передача уже подтверждена.")
    transfer.received_by = user
    transfer.received_at = tz.now()
    transfer.save(update_fields=["received_by", "received_at"])

    transfer.batch.status = Batch.Status.TRANSFERRED
    transfer.batch.save(update_fields=["status"])
    return transfer


def trace_batch(batch):
    """Цепочка прослеживаемости вверх и вниз."""
    def row(link):
        return {
            "date": link.operation.finished_at or link.operation.started_at,
            "operation": link.operation.get_operation_type_display(),
            "from": link.source_batch.batch_no,
            "to": link.result_batch.batch_no,
            "quantity": link.quantity,
        }

    return {
        "up": [row(link) for link in batch.links_in.select_related("operation", "source_batch")],
        "down": [row(link) for link in batch.links_out.select_related("operation", "result_batch")],
    }
