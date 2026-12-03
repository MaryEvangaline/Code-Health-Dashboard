"""Code health analysis: per-file metrics, scores, and retrieval chunks."""
import ast
import os
import re
from collections import Counter

SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build",
             ".idea", ".vscode", "vendor", "target", ".next", "site-packages"}
LANGS = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".ts": "TypeScript",
    ".tsx": "TypeScript", ".java": "Java", ".go": "Go", ".rb": "Ruby", ".php": "PHP",
    ".c": "C", ".h": "C", ".cpp": "C++", ".hpp": "C++", ".cs": "C#", ".rs": "Rust",
    ".kt": "Kotlin", ".swift": "Swift", ".sh": "Shell", ".html": "HTML", ".css": "CSS",
    ".md": "Markdown",
}
HASH_COMMENT = {"Python", "Ruby", "Shell"}
SLASH_COMMENT = {"JavaScript", "TypeScript", "Java", "Go", "PHP", "C", "C++", "C#", "Rust", "Kotlin", "Swift"}
NO_COMPLEXITY = {"HTML", "CSS", "Markdown"}
FUNC_RE = re.compile(
    r"\bfunction\b|\bdef\s+\w+|\bfunc\s+\w+|\bfn\s+\w+|=>\s*[{(]|"
    r"^\s*(?:public|private|protected|static|async)[\w\s<>\[\],]*\w+\s*\([^;]*\)\s*(?:throws [\w, ]+)?\{")
BRANCH_RE = re.compile(r"\b(?:if|elif|else if|for|foreach|while|case|catch|except|when)\b|&&|\|\||\?\s")
TODO_RE = re.compile(r"\b(?:TODO|FIXME|HACK|XXX)\b")
STOP = set("the a an of to in is it and or for on with this that be as are by from at not".split())


def iter_source_files(root, max_bytes, max_files=2000):
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in sorted(filenames):
            ext = os.path.splitext(fn)[1].lower()
            if ext not in LANGS:
                continue
            full = os.path.join(dirpath, fn)
            if os.path.islink(full):
                continue
            try:
                if os.path.getsize(full) > max_bytes:
                    continue
                with open(full, "rb") as f:
                    raw = f.read()
            except OSError:
                continue
            if b"\x00" in raw:
                continue
            count += 1
            if count > max_files:
                return
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            yield rel, LANGS[ext], raw.decode("utf-8", errors="replace")


def count_lines(text, lang):
    loc = comments = blanks = 0
    in_block = False
    for line in text.splitlines():
        s = line.strip()
        if not s:
            blanks += 1
        elif lang in SLASH_COMMENT and in_block:
            comments += 1
            if "*/" in s:
                in_block = False
        elif lang in HASH_COMMENT and s.startswith("#") and not s.startswith("#!"):
            comments += 1
        elif lang in SLASH_COMMENT and s.startswith("//"):
            comments += 1
        elif lang in SLASH_COMMENT and s.startswith("/*"):
            comments += 1
            in_block = "*/" not in s
        else:
            loc += 1
    return loc, comments, blanks


def python_metrics(text):
    """Returns (functions, total_complexity, max_function_length) or None on syntax error."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return None
    funcs = total = longest = 0
    branch = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp,
              ast.With, ast.Assert, ast.comprehension)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs += 1
            c = 1
            for n in ast.walk(node):
                if isinstance(n, branch):
                    c += 1
                elif isinstance(n, ast.BoolOp):
                    c += len(n.values) - 1
            total += c
            longest = max(longest, (node.end_lineno or node.lineno) - node.lineno + 1)
    return funcs, total, longest


def heuristic_metrics(text, loc):
    funcs = len(FUNC_RE.findall(text))
    branches = len(BRANCH_RE.findall(text))
    complexity = funcs + branches if funcs else branches + 1
    longest = loc // funcs if funcs else 0  # approximation: average length
    return funcs, complexity, longest


def analyze_file(path, lang, text):
    loc, comments, blanks = count_lines(text, lang)
    funcs = complexity = longest = 0
    if lang == "Python":
        m = python_metrics(text)
        funcs, complexity, longest = m if m else heuristic_metrics(text, loc)
    elif lang not in NO_COMPLEXITY:
        funcs, complexity, longest = heuristic_metrics(text, loc)
    todos = len(TODO_RE.findall(text))

    score = 100.0
    issues = []
    if loc > 500:
        score -= min(25, (loc - 500) / 40)
        issues.append(f"Large file ({loc} lines of code)")
    avg_cx = complexity / funcs if funcs else (complexity if lang not in NO_COMPLEXITY else 0)
    if avg_cx > 8:
        score -= min(30, (avg_cx - 8) * 3)
        issues.append(f"High average complexity ({avg_cx:.1f})")
    if longest > 60:
        score -= min(15, (longest - 60) / 8)
        issues.append(f"Long function ({longest} lines)")
    if lang not in NO_COMPLEXITY and loc > 50 and comments / max(loc, 1) < 0.03:
        score -= 8
        issues.append("Almost no comments")
    if todos:
        score -= min(10, todos * 2)
        issues.append(f"{todos} TODO/FIXME marker(s)")
    return {
        "path": path, "language": lang, "loc": loc, "comment_lines": comments,
        "blank_lines": blanks, "functions": funcs, "complexity": complexity,
        "max_function_length": longest, "todos": todos,
        "score": round(max(score, 0), 1), "issues": issues,
    }


def tokenize(text):
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return [t for t in re.findall(r"[A-Za-z][A-Za-z0-9]{1,}", text.lower()) if t not in STOP]


def make_chunks(path, text, size=40, overlap=10):
    lines = text.splitlines()
    step = size - overlap
    for start in range(0, max(len(lines), 1), step):
        part = lines[start:start + size]
        content = "\n".join(part)
        if not content.strip():
            continue
        toks = tokenize(path.replace("/", " ") + " " + content)
        if not toks:
            continue
        yield {"path": path, "start_line": start + 1, "end_line": start + len(part),
               "content": content, "tokens": dict(Counter(toks)), "length": len(toks)}
        if start + size >= len(lines):
            break


def summarize(metrics):
    total_loc = sum(m["loc"] for m in metrics)
    weight = sum(max(m["loc"], 1) for m in metrics)
    score = sum(m["score"] * max(m["loc"], 1) for m in metrics) / weight if metrics else None
    langs = Counter()
    for m in metrics:
        langs[m["language"]] += m["loc"]
    funcs = sum(m["functions"] for m in metrics)
    cx = sum(m["complexity"] for m in metrics)
    comments = sum(m["comment_lines"] for m in metrics)
    return (round(score, 1) if score is not None else None), {
        "files": len(metrics), "loc": total_loc, "comment_lines": comments,
        "comment_ratio": round(comments / total_loc, 3) if total_loc else 0,
        "functions": funcs, "avg_complexity": round(cx / funcs, 2) if funcs else 0,
        "todos": sum(m["todos"] for m in metrics),
        "languages": dict(langs.most_common()),
        "worst_files": [{"path": m["path"], "score": m["score"]}
                        for m in sorted(metrics, key=lambda m: m["score"])[:5] if m["issues"]],
    }
