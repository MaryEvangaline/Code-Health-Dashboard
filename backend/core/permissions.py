from django.db.models import Q
from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Membership, Project


def user_role(user, project):
    """Return 'owner', 'editor', 'viewer' or None."""
    if project.owner_id == user.id:
        return "owner"
    m = Membership.objects.filter(project=project, user=user).first()
    return m.role if m else None


def accessible_projects(user):
    return Project.objects.filter(Q(owner=user) | Q(memberships__user=user)).distinct()


class ProjectPermission(BasePermission):
    """Owner: everything. Editor: read + analyze. Viewer: read only (and chat).
    owner_only=True restricts all methods to the owner; owner_write_only=True only non-safe ones."""

    def has_object_permission(self, request, view, obj):
        role = user_role(request.user, obj)
        if role is None:
            return False
        if getattr(view, "owner_only", False):  # every method, including reads
            return role == "owner"
        if request.method in SAFE_METHODS:
            return True
        if getattr(view, "owner_write_only", False):
            return role == "owner"
        return role in ("owner", "editor")
