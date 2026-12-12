from decimal import Decimal

from django.db import transaction

from .models import IndicatorNorm, Nonconformity


def next_nc_no() -> str:
    """Сквозная нумерация несоответствий."""
    from django.utils import timezone
    year = timezone.now().year
    last = Nonconformity.objects.filter(nc_no__startswith=f"NC-{year}-").order_by("-nc_no").first()
    seq = 1 if last is None else int(last.nc_no.split("-")[-1]) + 1
    return f"NC-{year}-{seq:04d}"


def check_measurement(measurement):
    """Сверить замер с нормативом точки контроля и при отклонении создать несоответствие.

    Возвращает True / False / None (если норматива нет).
    """
    norm = IndicatorNorm.objects.filter(
        indicator=measurement.indicator,
        control_point=measurement.control_point,
        item=measurement.batch.item,
    ).first() or IndicatorNorm.objects.filter(
        indicator=measurement.indicator,
        control_point=measurement.control_point,
        item__isnull=True,
    ).first()

    if norm is None:
        measurement.is_compliant = None
        measurement.save(update_fields=["is_compliant"])
        return None

    value = Decimal(measurement.value_num)
    is_ok = norm.min_value <= value <= norm.max_value
    measurement.is_compliant = is_ok

    with transaction.atomic():
        measurement.save(update_fields=["is_compliant"])
        if not is_ok:
            Nonconformity.objects.create(
                nc_no=next_nc_no(),
                detected_by=measurement.measured_by,
                source="measurement",
                measurement=measurement,
                description=(
                    f"{measurement.indicator.name}: {value} {measurement.indicator.unit} "
                    f"вне нормы {norm.min_value}–{norm.max_value}"
                ),
            )
    return is_ok
