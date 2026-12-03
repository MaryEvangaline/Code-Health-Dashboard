import re

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import ChatMessage, FileMetric, Membership, Project

User = get_user_model()
URL_RE = re.compile(r"^https?://[A-Za-z0-9._~:/?#@!$&()*+,;=%-]+$")


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "email", "password")

    def validate_password(self, v):
        validate_password(v)
        return v

    def create(self, data):
        return User.objects.create_user(**data)


class ProjectSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    owner = serializers.CharField(source="owner.username", read_only=True)

    class Meta:
        model = Project
        fields = ("id", "name", "repo_url", "owner", "role", "status", "error",
                  "health_score", "summary", "created_at", "analyzed_at")
        read_only_fields = ("status", "error", "health_score", "summary", "analyzed_at")

    def get_role(self, obj):
        from .permissions import user_role
        return user_role(self.context["request"].user, obj)

    def validate_repo_url(self, v):
        v = v.strip()
        if not URL_RE.match(v):
            raise serializers.ValidationError("Enter a valid http(s) git repository URL.")
        return v


class MembershipSerializer(serializers.ModelSerializer):
    username = serializers.CharField(write_only=True)
    user = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = Membership
        fields = ("id", "user", "username", "role")


class FileMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = FileMetric
        exclude = ("project",)


class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ("id", "question", "answer", "sources", "created_at")
