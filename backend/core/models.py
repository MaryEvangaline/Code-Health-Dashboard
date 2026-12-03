from django.conf import settings
from django.db import models


class Project(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        CLONING = "cloning"
        ANALYZING = "analyzing"
        READY = "ready"
        FAILED = "failed"

    name = models.CharField(max_length=120)
    repo_url = models.CharField(max_length=500)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="owned_projects")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    error = models.TextField(blank=True)
    health_score = models.FloatField(null=True, blank=True)
    summary = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    analyzed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class Membership(models.Model):
    class Role(models.TextChoices):
        EDITOR = "editor"  # can re-analyze, chat
        VIEWER = "viewer"  # read-only + chat

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.VIEWER)

    class Meta:
        unique_together = ("project", "user")


class FileMetric(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="files")
    path = models.CharField(max_length=500)
    language = models.CharField(max_length=40)
    loc = models.IntegerField()
    comment_lines = models.IntegerField()
    blank_lines = models.IntegerField()
    functions = models.IntegerField()
    complexity = models.IntegerField()
    max_function_length = models.IntegerField(default=0)
    todos = models.IntegerField(default=0)
    score = models.FloatField()
    issues = models.JSONField(default=list)

    class Meta:
        ordering = ["score"]


class CodeChunk(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="chunks")
    path = models.CharField(max_length=500)
    start_line = models.IntegerField()
    end_line = models.IntegerField()
    content = models.TextField()
    tokens = models.JSONField(default=dict)  # term -> frequency
    length = models.IntegerField(default=0)


class ChatMessage(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="messages")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    question = models.TextField()
    answer = models.TextField()
    sources = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
