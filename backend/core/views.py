from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ChatMessage, Membership, Project
from .permissions import ProjectPermission, accessible_projects
from .serializers import (ChatMessageSerializer, FileMetricSerializer, MembershipSerializer,
                          ProjectSerializer, RegisterSerializer)

User = get_user_model()


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class MeView(APIView):
    def get(self, request):
        return Response({"id": request.user.id, "username": request.user.username})


class ProjectMixin:
    """404 for projects the user cannot see at all; 403 for insufficient role."""
    permission_classes = [ProjectPermission]

    def get_project(self):
        project = get_object_or_404(accessible_projects(self.request.user), pk=self.kwargs["pk"])
        self.check_object_permissions(self.request, project)
        return project


class ProjectList(generics.ListCreateAPIView):
    serializer_class = ProjectSerializer

    def get_queryset(self):
        return accessible_projects(self.request.user)

    def perform_create(self, serializer):
        project = serializer.save(owner=self.request.user)
        from .tasks import start_analysis
        start_analysis(project.id)


class ProjectDetail(ProjectMixin, generics.RetrieveDestroyAPIView):
    serializer_class = ProjectSerializer
    owner_write_only = True  # viewers may read; only DELETE is non-safe here

    def get_object(self):
        return self.get_project()

    def perform_destroy(self, instance):
        from .tasks import remove_clone
        remove_clone(instance.id)
        instance.delete()


class AnalyzeView(ProjectMixin, APIView):
    def post(self, request, pk):
        project = self.get_project()
        if project.status in (Project.Status.CLONING, Project.Status.ANALYZING):
            return Response({"detail": "Analysis already running."}, status=status.HTTP_409_CONFLICT)
        from .tasks import start_analysis
        start_analysis(project.id)
        project.refresh_from_db()
        return Response(ProjectSerializer(project, context={"request": request}).data, status=202)


class FilesView(ProjectMixin, APIView):
    def get(self, request, pk):
        project = self.get_project()
        return Response(FileMetricSerializer(project.files.all(), many=True).data)


class MemberList(ProjectMixin, APIView):
    owner_only = True

    def get(self, request, pk):
        project = self.get_project()
        return Response(MembershipSerializer(project.memberships.all(), many=True).data)

    def post(self, request, pk):
        project = self.get_project()
        s = MembershipSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = User.objects.filter(username=s.validated_data["username"]).first()
        if user is None:
            return Response({"username": ["No such user."]}, status=400)
        if user.id == project.owner_id:
            return Response({"username": ["User is the owner."]}, status=400)
        m, _ = Membership.objects.update_or_create(
            project=project, user=user, defaults={"role": s.validated_data.get("role", "viewer")})
        return Response(MembershipSerializer(m).data, status=201)


class MemberDetail(ProjectMixin, APIView):
    owner_only = True

    def delete(self, request, pk, member_id):
        project = self.get_project()
        get_object_or_404(project.memberships, pk=member_id).delete()
        return Response(status=204)


class ChatView(ProjectMixin, APIView):
    def get_project(self):
        # Chat is a POST but allowed for any member, so check read-level access only.
        project = get_object_or_404(accessible_projects(self.request.user), pk=self.kwargs["pk"])
        return project

    def get(self, request, pk):
        project = self.get_project()
        return Response(ChatMessageSerializer(project.messages.filter(user=request.user), many=True).data)

    def post(self, request, pk):
        project = self.get_project()
        question = (request.data.get("question") or "").strip()
        if not question:
            return Response({"question": ["This field is required."]}, status=400)
        if len(question) > 2000:
            return Response({"question": ["Too long."]}, status=400)
        if project.status != Project.Status.READY:
            return Response({"detail": "Project is not analyzed yet."}, status=409)
        from .chat import answer_question
        answer, sources = answer_question(project, question)
        msg = ChatMessage.objects.create(project=project, user=request.user,
                                         question=question, answer=answer, sources=sources)
        return Response(ChatMessageSerializer(msg).data, status=201)
