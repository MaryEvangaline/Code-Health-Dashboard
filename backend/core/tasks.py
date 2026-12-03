"""Cloning + analysis pipeline, run in a background thread."""
import logging
import os
import shutil
import stat
import subprocess
import threading

from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from . import analysis
from .models import CodeChunk, FileMetric, Project

log = logging.getLogger(__name__)


def clone_path(project_id):
    return settings.REPOS_DIR / str(project_id)


def _force_rmtree(path):
    """rmtree that also removes read-only files (git pack files on Windows)."""
    def onexc(func, p, exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            pass
    shutil.rmtree(path, onexc=onexc)


def remove_clone(project_id):
    _force_rmtree(clone_path(project_id))


def clone_repo(url, dest):
    """Shallow clone over http(s) only. The URL is passed after `--` so it can never be an option."""
    _force_rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    cmd = ["git", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
           "-c", "protocol.http.allow=always", "-c", "core.hooksPath=",
           "-c", "core.symlinks=false", "clone", "--depth", "1", "--no-tags",
           "--", url, str(dest)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=settings.CLONE_TIMEOUT, env=env)
    except subprocess.TimeoutExpired:
        raise RuntimeError("Clone timed out.")
    except FileNotFoundError:
        raise RuntimeError("git is not installed on the server.")
    if r.returncode != 0:
        raise RuntimeError("Clone failed: " + (r.stderr.strip().splitlines() or ["unknown error"])[-1])


def analyze_directory(project, root):
    metrics, chunks = [], []
    for path, lang, text in analysis.iter_source_files(root, settings.MAX_FILE_BYTES):
        metrics.append(analysis.analyze_file(path, lang, text))
        if lang != "Markdown" or len(text) < 20000:
            chunks.extend(analysis.make_chunks(path, text))
    score, summary = analysis.summarize(metrics)
    project.files.all().delete()
    project.chunks.all().delete()
    FileMetric.objects.bulk_create([FileMetric(project=project, **m) for m in metrics], batch_size=500)
    CodeChunk.objects.bulk_create([CodeChunk(project=project, **c) for c in chunks], batch_size=500)
    return score, summary


def run_pipeline(project_id):
    project = Project.objects.get(pk=project_id)
    try:
        project.status, project.error = Project.Status.CLONING, ""
        project.save(update_fields=["status", "error"])
        dest = clone_path(project.id)
        clone_repo(project.repo_url, dest)
        project.status = Project.Status.ANALYZING
        project.save(update_fields=["status"])
        score, summary = analyze_directory(project, dest)
        remove_clone(project_id)  # before marking ready, so 'ready' implies the checkout is gone
        project.health_score, project.summary = score, summary
        project.status, project.analyzed_at = Project.Status.READY, timezone.now()
        project.save()
    except Exception as e:  # surface any failure to the user instead of leaving "cloning" forever
        log.exception("analysis failed for project %s", project_id)
        project.status, project.error = Project.Status.FAILED, str(e)[:500]
        project.save(update_fields=["status", "error"])
    finally:
        # Source is kept only transiently; chunks in the DB serve retrieval.
        remove_clone(project_id)


def _thread_target(project_id):
    try:
        run_pipeline(project_id)
    finally:
        close_old_connections()


def start_analysis(project_id):
    Project.objects.filter(pk=project_id).update(status=Project.Status.CLONING, error="")
    if getattr(settings, "ANALYSIS_SYNC", False):
        run_pipeline(project_id)
    else:
        threading.Thread(target=_thread_target, args=(project_id,), daemon=True).start()
