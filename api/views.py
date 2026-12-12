from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.models import Department, Equipment, Item
from production import services
from production.models import Batch, BatchTransfer, ProcessingCard
from quality import services as quality_services
from quality.models import (ControlPoint, Indicator, IndicatorNorm, Measurement,
                            Nonconformity, Sample, TestReport)
from technology.models import TechCard

from .permissions import IsLaboratory, IsOperator, IsTechnologist
from .serializers import (BatchSerializer, BatchTransferSerializer,
                          ControlPointSerializer, DepartmentSerializer,
                          EquipmentSerializer, IndicatorNormSerializer,
                          IndicatorSerializer, ItemSerializer,
                          MaterialUsageSerializer, MeasurementSerializer,
                          NonconformitySerializer, PressingSerializer,
                          ProcessingCardSerializer, SampleSerializer,
                          TechCardSerializer, TestReportSerializer,
                          CrushingSerializer)


class BaseCatalogViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    filter_backends = []
    pagination_class = None


class ItemViewSet(BaseCatalogViewSet):
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    search_fields = ["code", "name"]


class EquipmentViewSet(BaseCatalogViewSet):
    queryset = Equipment.objects.all()
    serializer_class = EquipmentSerializer
    search_fields = ["inventory_no", "name"]


class DepartmentViewSet(BaseCatalogViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer


class TechCardViewSet(viewsets.ModelViewSet):
    queryset = TechCard.objects.select_related("doc", "item").prefetch_related("materials")
    serializer_class = TechCardSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["route", "is_active"]


class BatchViewSet(viewsets.ModelViewSet):
    queryset = Batch.objects.select_related("item", "equipment")
    serializer_class = BatchSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["item", "status", "equipment"]
    search_fields = ["batch_no"]
    ordering_fields = ["created_at", "batch_no"]

    @action(detail=True, methods=["get"])
    def trace(self, request, pk=None):
        """Прослеживаемость: что было входом и что получилось."""
        batch = self.get_object()
        return Response(services.trace_batch(batch))


class ProcessingCardViewSet(viewsets.ModelViewSet):
    queryset = ProcessingCard.objects.select_related(
        "grape_batch", "tech_card", "tank", "technologist", "operator"
    )
    serializer_class = ProcessingCardSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "grape_batch", "tech_card"]

    def perform_create(self, serializer):
        serializer.save(card_no=services.next_card_no())

    @action(detail=True, methods=["post"], permission_classes=[IsOperator])
    def crushing(self, request, pk=None):
        """Шаг А2: проверка готовности оборудования, дробление, партия мезги."""
        ser = CrushingSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        try:
            op, must = services.register_crushing(
                card=self.get_object(),
                equipment=data["equipment"],
                operator=request.user,
                started_at=data["started_at"],
                finished_at=data["finished_at"],
                must_quantity=data["must_quantity"],
                destemming=data.get("destemming"),
            )
        except services.EquipmentNotReady as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {"operation": op.id, "must_batch": must.batch_no, "must_batch_id": must.id},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], permission_classes=[IsOperator])
    def materials(self, request, pk=None):
        """Шаг А3: внести материалы по техкарте на операцию."""
        card = self.get_object()
        op_id = request.data.get("operation")
        if op_id is None:
            return Response({"detail": "Не указана операция."}, status=400)
        operation = card.operations.get(pk=op_id)
        ser = MaterialUsageSerializer(data=request.data.get("usages", []), many=True)
        ser.is_valid(raise_exception=True)
        services.register_materials(card, operation, ser.validated_data)
        warnings = services.check_material_rates(card, operation)
        return Response({"warnings": warnings}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[IsTechnologist])
    def allow_pressing(self, request, pk=None):
        """Шаг А3: разрешить прессование после оценки результатов."""
        try:
            card, open_nc = services.allow_pressing(
                self.get_object(), request.user, request.data.get("comment", "")
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        resp = ProcessingCardSerializer(card).data
        resp["open_nonconformities"] = open_nc
        return Response(resp)

    @action(detail=True, methods=["post"], permission_classes=[IsOperator])
    def pressing(self, request, pk=None):
        """Шаг А4: прессование, партии виноматериала и выжимки."""
        ser = PressingSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        try:
            op, outputs = services.register_pressing(
                card=self.get_object(),
                must_batch=data["must_batch"],
                equipment=data["equipment"],
                operator=request.user,
                started_at=data["started_at"],
                finished_at=data["finished_at"],
                wine_quantity=data["wine_quantity"],
                pomace_quantity=data["pomace_quantity"],
                act_no=data["act_no"],
                destination_department=data.get("destination_department"),
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(
            {
                "operation": op.id,
                "outputs": {code: {"id": b.id, "batch_no": b.batch_no}
                            for code, b in outputs.items()},
            },
            status=status.HTTP_201_CREATED,
        )


class MeasurementViewSet(viewsets.ModelViewSet):
    queryset = Measurement.objects.select_related("batch", "indicator", "measured_by")
    serializer_class = MeasurementSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["batch", "indicator", "is_compliant"]

    def perform_create(self, serializer):
        measurement = serializer.save(measured_by=self.request.user)
        quality_services.check_measurement(measurement)


class NonconformityViewSet(viewsets.ModelViewSet):
    queryset = Nonconformity.objects.select_related("detected_by")
    serializer_class = NonconformitySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["status", "source"]

    def perform_create(self, serializer):
        serializer.save(
            detected_by=self.request.user,
            nc_no=quality_services.next_nc_no(),
        )

    @action(detail=True, methods=["post"], permission_classes=[IsLaboratory])
    def close(self, request, pk=None):
        nc = self.get_object()
        nc.status = Nonconformity.Status.CLOSED
        nc.resolved_at = timezone.now()
        nc.save(update_fields=["status", "resolved_at"])
        return Response(NonconformitySerializer(nc).data)


class SampleViewSet(viewsets.ModelViewSet):
    queryset = Sample.objects.select_related("batch", "control_point")
    serializer_class = SampleSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["batch", "control_point"]


class TestReportViewSet(viewsets.ModelViewSet):
    queryset = TestReport.objects.prefetch_related("results")
    serializer_class = TestReportSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["report_type", "conclusion", "batch"]


class IndicatorViewSet(BaseCatalogViewSet):
    queryset = Indicator.objects.all()
    serializer_class = IndicatorSerializer


class ControlPointViewSet(BaseCatalogViewSet):
    queryset = ControlPoint.objects.all()
    serializer_class = ControlPointSerializer


class IndicatorNormViewSet(BaseCatalogViewSet):
    queryset = IndicatorNorm.objects.select_related("indicator", "control_point")
    serializer_class = IndicatorNormSerializer
    filterset_fields = []


class BatchTransferViewSet(viewsets.ModelViewSet):
    queryset = BatchTransfer.objects.select_related("batch", "from_department", "to_department")
    serializer_class = BatchTransferSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["batch", "is_confirmed"]

    @action(detail=True, methods=["post"], permission_classes=[IsOperator])
    def confirm(self, request, pk=None):
        try:
            transfer = services.confirm_transfer(self.get_object(), request.user)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(BatchTransferSerializer(transfer).data)
