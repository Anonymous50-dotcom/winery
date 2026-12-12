from rest_framework import permissions


class IsTechnologist(permissions.BasePermission):
    message = "Действие доступно только технологу."

    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.user.is_superuser or request.user.groups.filter(name="technologist").exists()
        )


class IsOperator(permissions.BasePermission):
    message = "Действие доступно только оператору."

    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.user.is_superuser or request.user.groups.filter(name="operator").exists()
            or request.user.groups.filter(name="technologist").exists()
        )


class IsLaboratory(permissions.BasePermission):
    message = "Действие доступно только лаборанту."

    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.user.is_superuser or request.user.groups.filter(name="laboratory").exists()
        )


class IsTechnologistOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return request.user.is_authenticated
        return IsTechnologist().has_permission(request, view)
