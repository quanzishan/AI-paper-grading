"""知衡 AI 阅卷台本地服务：静态页面、文件上传、基础解析与 JSON 存储。"""

from __future__ import annotations

import json
import mimetypes
import re
import shutil
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from email.parser import BytesParser
from email.policy import default
from html import unescape
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
TASKS_FILE = DATA_DIR / "tasks.json"
MAX_UPLOAD = 120 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".json", ".jpg", ".jpeg", ".png"}


def ensure_storage() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    if not TASKS_FILE.exists():
        TASKS_FILE.write_text("[]", encoding="utf-8")


def load_tasks() -> list[dict]:
    ensure_storage()
    try:
        return json.loads(TASKS_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def save_tasks(tasks: list[dict]) -> None:
    temporary = TASKS_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(TASKS_FILE)


def safe_name(filename: str) -> str:
    name = Path(filename).name
    cleaned = re.sub(r"[^\w\-.\u4e00-\u9fff]", "_", name, flags=re.UNICODE)
    return cleaned[:120] or "unnamed_file"


def extract_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode("utf-8", errors="ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    xml = re.sub(r"<w:tab[^>]*/>", "\t", xml)
    return unescape(re.sub(r"<[^>]+>", "", xml)).strip()


def extract_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader  # type: ignore

        return "\n".join((page.extract_text() or "") for page in PdfReader(str(path))).strip()
    except (ImportError, Exception):
        raw = path.read_bytes()
        chunks = re.findall(rb"\(([^()]*(?:\\.[^()]*)*)\)\s*Tj", raw)
        return "\n".join(chunk.decode("latin-1", errors="ignore") for chunk in chunks).strip()


def parse_file(path: Path) -> dict:
    extension = path.suffix.lower()
    text = ""
    status = "parsed"
    note = "文字提取完成"
    try:
        if extension in {".txt", ".json"}:
            text = path.read_text(encoding="utf-8", errors="replace")
        elif extension == ".docx":
            text = extract_docx(path)
        elif extension == ".pdf":
            text = extract_pdf(path)
            if not text:
                status, note = "ocr_required", "未提取到文本，可能是扫描版 PDF"
        elif extension in {".jpg", ".jpeg", ".png"}:
            status, note = "ocr_required", "图片已保存，等待 OCR 识别"
        else:
            status, note = "unsupported", "暂不支持解析该格式"
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        status, note = "parse_failed", f"解析失败：{error}"

    preview = re.sub(r"\s+", " ", text).strip()[:500]
    question_matches = re.findall(r"(?:^|\n)\s*(?:第\s*)?(\d{1,3})\s*[\.、题)]", text)
    return {
        "status": status,
        "note": note,
        "characters": len(text),
        "estimated_questions": len(set(question_matches)),
        "preview": preview,
    }


def parse_multipart(headers, body: bytes):
    content_type = headers.get("Content-Type", "")
    message = BytesParser(policy=default).parsebytes(
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode() + body
    )
    fields: dict[str, str] = {}
    files: list[dict] = []
    if not message.is_multipart():
        raise ValueError("请求必须是 multipart/form-data")
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if not name:
            continue
        if filename:
            files.append({"field": name, "filename": filename, "content_type": part.get_content_type(), "data": payload})
        else:
            fields[name] = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
    return fields, files


class GradingHandler(SimpleHTTPRequestHandler):
    server_version = "ZhihengGrading/1.0"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def json_response(self, payload: dict | list, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/health":
            self.json_response({"status": "ok", "service": "知衡 AI 阅卷台"})
            return
        if path == "/api/tasks":
            self.json_response({"tasks": load_tasks()})
            return
        super().do_GET()

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/tasks":
            self.json_response({"error": "接口不存在"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_UPLOAD:
                raise ValueError("上传内容为空或超过 120 MB")
            fields, files = parse_multipart(self.headers, self.rfile.read(length))
            required_fields = {"exam_name", "subject", "class_name", "total_score"}
            if any(not fields.get(field, "").strip() for field in required_fields):
                raise ValueError("考试信息不完整")
            grouped = {"paper": [], "answer_key": [], "student_papers": []}
            for item in files:
                if item["field"] in grouped:
                    grouped[item["field"]].append(item)
            if not grouped["paper"] or not grouped["answer_key"] or not grouped["student_papers"]:
                raise ValueError("请上传标准试卷、评分标准和学生答卷")

            task_id = datetime.now().strftime("%Y%m%d") + "-" + uuid.uuid4().hex[:8]
            task_dir = UPLOAD_DIR / task_id
            task_dir.mkdir(parents=True)
            stored_files = []
            for category, items in grouped.items():
                category_dir = task_dir / category
                category_dir.mkdir()
                for index, item in enumerate(items, 1):
                    filename = safe_name(item["filename"])
                    extension = Path(filename).suffix.lower()
                    if extension not in ALLOWED_EXTENSIONS:
                        raise ValueError(f"不支持的文件格式：{extension or filename}")
                    target = category_dir / filename
                    if target.exists():
                        target = category_dir / f"{index}_{filename}"
                    target.write_bytes(item["data"])
                    stored_files.append({
                        "category": category,
                        "name": target.name,
                        "size": len(item["data"]),
                        "content_type": item["content_type"] or mimetypes.guess_type(target.name)[0],
                        "parse": parse_file(target),
                    })

            task = {
                "id": task_id,
                "exam_name": fields["exam_name"].strip(),
                "subject": fields["subject"].strip(),
                "class_name": fields["class_name"].strip(),
                "total_score": float(fields["total_score"]),
                "review_threshold": float(fields.get("review_threshold", "0.7")),
                "student_count": len(grouped["student_papers"]),
                "status": "parsed",
                "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
                "files": stored_files,
            }
            tasks = load_tasks()
            tasks.insert(0, task)
            save_tasks(tasks)
            self.json_response({"message": "任务创建成功", "task": task}, 201)
        except ValueError as error:
            self.json_response({"error": str(error)}, 400)
        except Exception as error:
            self.log_error("upload error: %s", error)
            self.json_response({"error": "服务器处理文件时发生错误"}, 500)


def main() -> None:
    ensure_storage()
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = ThreadingHTTPServer(("127.0.0.1", port), GradingHandler)
    print(f"知衡 AI 阅卷台已启动：http://127.0.0.1:{port}")
    print("按 Ctrl+C 停止服务")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
