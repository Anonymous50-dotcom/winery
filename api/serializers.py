from rest_framework import serializers

from core.models import Department, Equipment, Item
from production.models import (Batch, BatchLink, BatchTransfer, MaterialUsage,
                               ProcessOperation, ProcessingCard)
from quality.models import (ControlPoint, Indicator, IndicatorNorm, Measurement,
                            Nonconformity, Sample, TestReport, TestResult)
from technology.models import TechCard, TechCardMaterial


class ItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = Item
        fields = ["id", "code", "name", "unit", "kind", "is_active"]


class EquipmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Equipment
        fields = ["id", "inventory_no", "name", "capacity", "status", "is_tank"]


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "code", "name"]


class TechCardMaterialSerializer(serializers.ModelSerializer):
    item_code = serializers.CharField(source="item.code", read_only=True)

    class Meta:
        model = TechCardMaterial
        fields = ["id", "item", "item_code", "rate", "unit", "stage"]


class TechCardSerializer(serializers.ModelSerializer):
    materials = TechCardMaterialSerializer(many=True, read_only=True)

    class Meta:
        model = TechCard
        fields = [
            "id", "doc", "item", "route", "destemming",
            "ferm_temp_min", "ferm_temp_max", "ferm_days_plan",
            "press_criteria", "is_active", "materials",
        ]


class BatchSerializer(serializers.ModelSerializer):
    item_code = serializers.CharField(source="item.code", read_only=True)
    item_name = serializers.CharField(source="item.name", read_only=True)

    class Meta:
        model = Batch
        fields = [
            "id", "batch_no", "item", "item_code", "item_name", "quantity",
            "harvest_year", "equipment", "department", "created_at", "status",
        ]
        read_only_fields = ["batch_no", "created_at"]


class BatchLinkSerializer(serializers.ModelSerializer):
    source = serializers.CharField(source="source_batch.batch_no", read_only=True)
    result = serializers.CharField(source="result_batch.batch_no", read_only=True)

    class Meta:
        model = BatchLink
        fields = ["id", "source", "result", "operation", "quantity"]


class ProcessingCardSerializer(serializers.ModelSerializer):
    grape_batch_no = serializers.CharField(source="grape_batch.batch_no", read_only=True)
    tech_card_label = serializers.CharField(source="tech_card.__str__", read_only=True)

    class Meta:
        model = ProcessingCard
        fields = [
            "id", "card_no", "grape_batch", "grape_batch_no", "tech_card",
            "tech_card_label", "tank", "technologist", "operator", "created_at",
            "press_allowed_at", "press_allowed_by", "status",
        ]
        read_only_fields = ["card_no", "created_at", "press_allowed_at", "press_allowed_by"]


class CrushingSerializer(serializers.Serializer):
    equipment = serializers.PrimaryKeyRelatedField(queryset=Equipment.objects.all())
    started_at = serializers.DateTimeField()
    finished_at = serializers.DateTimeField()
    must_quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    destemming = serializers.BooleanField(required=False, allow_null=True)

    def validate(self, attrs):
        if attrs["finished_at"] < attrs["started_at"]:
            raise serializers.ValidationError("Окончание раньше начала.")
        return attrs


class PressingSerializer(serializers.Serializer):
    must_batch = serializers.PrimaryKeyRelatedField(queryset=Batch.objects.all())
    equipment = serializers.PrimaryKeyRelatedField(queryset=Equipment.objects.all())
    started_at = serializers.DateTimeField()
    finished_at = serializers.DateTimeField()
    wine_quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    pomace_quantity = serializers.DecimalField(max_digits=12, decimal_places=3)
    act_no = serializers.CharField(max_length=32)
    destination_department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(), required=False, allow_null=True
    )


class MaterialUsageSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaterialUsage
        fields = ["id", "operation", "item", "material_batch", "quantity"]


class MeasurementSerializer(serializers.ModelSerializer):
    indicator_name = serializers.CharField(source="indicator.name", read_only=True)
    indicator_unit = serializers.CharField(source="indicator.unit", read_only=True)

    class Meta:
        model = Measurement
        fields = [
            "id", "batch", "operation", "indicator", "indicator_name", "indicator_unit",
            "control_point", "equipment", "measured_at", "value_num",
            "measured_by", "is_compliant",
        ]
        read_only_fields = ["is_compliant"]


class NonconformitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Nonconformity
        fields = [
            "id", "nc_no", "detected_at", "detected_by", "source",
            "measurement", "test_report", "description", "status", "resolved_at",
        ]
        read_only_fields = ["nc_no", "detected_at"]


class TestResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestResult
        fields = ["id", "indicator", "value_num", "min_value", "max_value", "is_compliant"]
        read_only_fields = ["is_compliant"]


class TestReportSerializer(serializers.ModelSerializer):
    results = TestResultSerializer(many=True, read_only=True)

    class Meta:
        model = TestReport
        fields = [
            "id", "report_no", "sample", "batch", "report_type", "tested_on",
            "tester", "conclusion", "results",
        ]


class SampleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sample
        fields = ["id", "sample_no", "batch", "control_point", "sampled_at", "sampled_by"]


class IndicatorNormSerializer(serializers.ModelSerializer):
    class Meta:
        model = IndicatorNorm
        fields = ["id", "indicator", "control_point", "item", "min_value", "max_value", "frequency"]


class IndicatorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Indicator
        fields = ["id", "code", "name", "unit"]


class ControlPointSerializer(serializers.ModelSerializer):
    class Meta:
        model = ControlPoint
        fields = ["id", "code", "name", "description"]


class BatchTransferSerializer(serializers.ModelSerializer):
    is_confirmed = serializers.BooleanField(read_only=True)

    class Meta:
        model = BatchTransfer
        fields = [
            "id", "act_no", "batch", "quantity", "from_department", "to_department",
            "transferred_at", "transferred_by", "received_by", "received_at", "is_confirmed",
        ]
