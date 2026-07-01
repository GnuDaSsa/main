from __future__ import annotations

import cgi
import json
import mimetypes
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
import zipfile
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent
CODEX_HOME = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
BUNDLED_SKILL = ROOT / "director_toc_mobile_html"
SKILL = BUNDLED_SKILL if BUNDLED_SKILL.exists() else CODEX_HOME / "skills" / "director-toc-mobile-html"
BOOKMARK_TOOL = SKILL / "assets" / "general_status_bookmarker.html"
SCRIPTS = SKILL / "scripts"
JOBS = ROOT / "jobs"


@dataclass(frozen=True, slots=True)
class RunOutput:
    label: str
    path: Path


@dataclass(slots=True)
class JobState:
    job_id: str
    stage: str = "queued"
    message: str = "작업을 준비하고 있습니다."
    percent: int = 0
    done: bool = False
    ok: bool = False
    error: str = ""
    result: dict[str, Any] | None = None
    logs: list[str] = field(default_factory=list)


JOBS_STATE: dict[str, JobState] = {}
STATE_LOCK = threading.RLock()


def safe_name(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", Path(name).name).strip()
    return cleaned or "source.hwpx"


def is_zip_hwpx(path: Path) -> bool:
    return path.read_bytes()[:4] == b"PK\x03\x04"


def run_command(args: list[str], timeout: int) -> str:
    completed = subprocess.run(
        args,
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    output = (completed.stdout + "\n" + completed.stderr).strip()
    if completed.returncode != 0:
        raise RuntimeError(output or f"command failed: {args[0]}")
    return output


def set_stage(job_id: str, stage: str, message: str, percent: int) -> None:
    with STATE_LOCK:
        state = JOBS_STATE[job_id]
        state.stage = stage
        state.message = message
        state.percent = percent
        state.logs.append(f"{time.strftime('%H:%M:%S')} {message}")


def finish_job(job_id: str, ok: bool, result: dict[str, Any] | None = None, error: str = "") -> None:
    with STATE_LOCK:
        state = JOBS_STATE[job_id]
        state.done = True
        state.ok = ok
        state.result = result
        state.error = error
        state.percent = 100
        state.stage = "done" if ok else "error"
        state.message = "완료되었습니다." if ok else error
        state.logs.append(f"{time.strftime('%H:%M:%S')} {state.message}")


def normalize_if_needed(source: Path, job_dir: Path, progress: Callable[[str, str, int], None]) -> Path:
    if is_zip_hwpx(source):
        progress("normalize", "ZIP 기반 HWPX라 정규화를 건너뜁니다.", 18)
        return source
    progress("normalize", "한컴으로 HWP/OLE 파일을 ZIP 기반 HWPX로 정규화합니다.", 18)
    output = job_dir / f"{source.stem}_정규화.hwpx"
    run_command(
        [sys.executable, str(SCRIPTS / "normalize_to_hwpx.py"), str(source), "-o", str(output)],
        timeout=180,
    )
    if not output.exists() or not is_zip_hwpx(output):
        raise RuntimeError("한컴 HWPX 정규화에 실패했습니다.")
    return output


def validate_hwpx_links(path: Path) -> dict[str, int]:
    with zipfile.ZipFile(path) as archive:
        xml = "\n".join(
            archive.read(name).decode("utf-8")
            for name in archive.namelist()
            if re.match(r"Contents/section\d+\.xml$", name)
        )
    field_bookmarks = set(
        re.findall(r'<hp:fieldBegin\b[^>]*type="BOOKMARK"[^>]*name="([^"]+)"', xml)
    )
    hp_bookmarks = set(re.findall(r'<hp:bookmark\b[^>]*name="([^"]+)"', xml))
    commands = re.findall(
        r'<hp:fieldBegin\b[^>]*type="HYPERLINK"[\s\S]*?'
        r'<hp:stringParam name="Command">\?([^;<]+);0;0;0;</hp:stringParam>',
        xml,
    )
    missing = set(commands) - field_bookmarks - hp_bookmarks
    if missing:
        sample = ", ".join(sorted(missing)[:8])
        raise RuntimeError(f"책갈피 누락 대상이 있습니다: {sample}")
    return {"bookmarks": len(field_bookmarks) + len(hp_bookmarks), "hyperlinks": len(commands), "missingTargets": 0}


def build_job_dir(job_id: str) -> Path:
    job_dir = JOBS / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    return job_dir


def process_file(job_id: str, upload_name: str, data: bytes) -> dict[str, Any]:
    job_dir = build_job_dir(job_id)

    def progress(stage: str, message: str, percent: int) -> None:
        set_stage(job_id, stage, message, percent)

    progress("upload", "업로드 파일을 작업 폴더에 저장합니다.", 5)
    source = job_dir / safe_name(upload_name)
    source.write_bytes(data)

    normalized = normalize_if_needed(source, job_dir, progress)
    bookmarked = job_dir / f"{normalized.stem}_책갈피완료.hwpx"
    progress("bookmark", "목차를 분석하고 본문 책갈피/하이퍼링크를 생성합니다.", 32)
    bookmark_json = run_command(
        ["node", str(ROOT / "bookmark_with_playwright.js"), str(BOOKMARK_TOOL), str(normalized), str(bookmarked)],
        timeout=240,
    )
    bookmark_metrics = json.loads(bookmark_json.splitlines()[-1])

    progress("validate", "생성된 HWPX의 링크 대상 누락 여부를 검사합니다.", 44)
    link_metrics = validate_hwpx_links(bookmarked)

    progress("pdf", "한컴으로 책갈피완료 HWPX를 PDF로 내보냅니다.", 55)
    run_command([sys.executable, str(SCRIPTS / "export_hwpx_to_pdf.py"), str(bookmarked)], timeout=300)
    pdf = bookmarked.with_suffix(".pdf")
    if not pdf.exists() or pdf.stat().st_size == 0:
        raise RuntimeError("PDF 내보내기 결과 파일을 찾지 못했습니다.")

    progress("viewer", "PDF 페이지를 모바일용 이미지로 렌더링합니다.", 72)
    viewer = job_dir / f"{bookmarked.stem}_PDF모바일뷰어.html"
    run_command([sys.executable, str(SCRIPTS / "pdf_to_mobile_viewer.py"), str(pdf), "-o", str(viewer)], timeout=600)

    progress("single", "이미지를 HTML 안에 넣어 모바일 전달용 단일파일 HTML을 만듭니다.", 88)
    single = job_dir / f"{bookmarked.stem}_PDF모바일뷰어_단일파일.html"
    run_command([sys.executable, str(SCRIPTS / "embed_html_images.py"), str(viewer), "-o", str(single)], timeout=300)

    outputs = [
        RunOutput("모바일 전달용 단일파일 HTML", single),
    ]
    return {
        "job": job_id,
        "bookmarkMetrics": bookmark_metrics,
        "linkMetrics": link_metrics,
        "outputs": [
            {"label": item.label, "name": item.path.name, "size": item.path.stat().st_size, "url": f"/outputs/{job_id}/{item.path.name}"}
            for item in outputs
            if item.path.exists()
        ],
    }


def start_job(upload_name: str, data: bytes) -> str:
    job_id = time.strftime("%Y%m%d_%H%M%S")
    with STATE_LOCK:
        JOBS_STATE[job_id] = JobState(job_id=job_id)

    def worker() -> None:
        try:
            finish_job(job_id, True, process_file(job_id, upload_name, data))
        except Exception as error:
            finish_job(job_id, False, error=str(error))

    threading.Thread(target=worker, daemon=True).start()
    return job_id


def state_payload(job_id: str) -> dict[str, Any] | None:
    with STATE_LOCK:
        state = JOBS_STATE.get(job_id)
        if state is None:
            return None
        return {
            "job": state.job_id,
            "stage": state.stage,
            "message": state.message,
            "percent": state.percent,
            "done": state.done,
            "jobOk": state.ok,
            "error": state.error,
            "result": state.result,
            "logs": list(state.logs),
        }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/" or self.path.startswith("/index.html"):
            self.send_file(ROOT / "index.html")
        elif self.path.startswith("/api/status/"):
            self.send_status()
        elif self.path.startswith("/outputs/"):
            self.send_output()
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        if self.path != "/api/start":
            self.send_error(404)
            return
        form = cgi.FieldStorage(
            fp=self.rfile,
            headers=self.headers,
            environ={"REQUEST_METHOD": "POST", "CONTENT_TYPE": self.headers.get("Content-Type", "")},
        )
        field = form["file"] if "file" in form else None
        if field is None or not getattr(field, "filename", ""):
            self.send_json({"ok": False, "error": "파일을 선택해주세요."}, status=400)
            return
        job_id = start_job(str(field.filename), field.file.read())
        self.send_json({"ok": True, "job": job_id})

    def send_status(self) -> None:
        job_id = self.path.rsplit("/", 1)[-1]
        payload = state_payload(job_id)
        if payload is None:
            self.send_json({"ok": False, "error": "작업을 찾을 수 없습니다."}, status=404)
            return
        self.send_json({"ok": True, **payload})

    def send_output(self) -> None:
        parts = [part for part in self.path.split("/") if part]
        if len(parts) < 3:
            self.send_error(404)
            return
        file_path = (JOBS / parts[1] / safe_name(unquote("/".join(parts[2:])))).resolve()
        if not str(file_path).startswith(str(JOBS.resolve())) or not file_path.is_file():
            self.send_error(404)
            return
        self.send_file(file_path)

    def send_file(self, path: Path) -> None:
        content = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        content = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main() -> int:
    JOBS.mkdir(exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    url = "http://127.0.0.1:8765/"
    print(f"일반현황 모바일 HTML 변환기: {url}")
    if os.environ.get("ONEQ_NO_BROWSER") != "1":
        webbrowser.open(url)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
