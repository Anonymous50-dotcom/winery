from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (BatchTransferViewSet, BatchViewSet, ControlPointViewSet,
                    DepartmentViewSet, EquipmentViewSet, IndicatorNormViewSet,
                    IndicatorViewSet, ItemViewSet, MeasurementViewSet,
                    NonconformityViewSet, ProcessingCardViewSet,
                    SampleViewSet, TechCardViewSet, TestReportViewSet)

router = DefaultRouter()
router.register("items", ItemViewSet, basename="item")
router.register("equipment", EquipmentViewSet, basename="equipment")
router.register("departments", DepartmentViewSet, basename="department")
router.register("tech-cards", TechCardViewSet, basename="techcard")
router.register("batches", BatchViewSet, basename="batch")
router.register("cards", ProcessingCardViewSet, basename="card")
router.register("measurements", MeasurementViewSet, basename="measurement")
router.register("nonconformities", NonconformityViewSet, basename="nonconformity")
router.register("samples", SampleViewSet, basename="sample")
router.register("test-reports", TestReportViewSet, basename="testreport")
router.register("indicators", IndicatorViewSet, basename="indicator")
router.register("control-points", ControlPointViewSet, basename="controlpoint")
router.register("indicator-norms", IndicatorNormViewSet, basename="indicatornorm")
router.register("transfers", BatchTransferViewSet, basename="transfer")

urlpatterns = [path("", include(router.urls))]
