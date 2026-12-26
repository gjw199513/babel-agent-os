#!/usr/bin/env python3
"""
Lightweight CapCutAPI-compatible bridge for Babel Agent OS local debugging.

The upstream capcut_server.py in this checkout references modules that are not
present in the repository. This bridge exposes the subset of HTTP endpoints used
by Babel Agent OS "剪映小助手" and writes traceable draft JSON files locally.
"""
from __future__ import annotations

import json
import os
import subprocess
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("CAPCUT_BRIDGE_DATA_DIR", ROOT / "data")).resolve()
DRAFTS_DIR = DATA_DIR / "drafts"
EXPORTS_DIR = DATA_DIR / "exports"
DEFAULT_PORT = int(os.getenv("CAPCUT_API_PORT", "5010"))
FFMPEG_BIN = os.getenv("FFMPEG_BIN", "/opt/homebrew/bin/ffmpeg")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict[str, Any]) -> None:
    body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _blank_draft(draft_id: str, draft_name: str, width: int, height: int, fps: int, duration: float) -> dict[str, Any]:
    return {
        "draft_id": draft_id,
        "draft_name": draft_name,
        "created_at": _now(),
        "updated_at": _now(),
        "canvas_config": {
            "width": width,
            "height": height,
            "fps": fps,
            "duration": duration,
        },
        "materials": {
            "videos": [],
            "audios": [],
            "texts": [],
            "effects": [],
        },
        "tracks": {
            "video": [],
            "audio": [],
            "text": [],
            "effect": [],
        },
    }


def _draft_folder(draft_id: str) -> Path:
    return DRAFTS_DIR / draft_id


def _draft_file(draft_id: str) -> Path:
    return _draft_folder(draft_id) / "draft.json"


def _load_draft(draft_id: str) -> dict[str, Any]:
    draft_path = _draft_file(draft_id)
    if not draft_path.exists():
        raise FileNotFoundError(f"Draft not found: {draft_id}")
    return json.loads(draft_path.read_text(encoding="utf-8"))


def _save_draft(draft: dict[str, Any]) -> Path:
    draft["updated_at"] = _now()
    draft_id = draft["draft_id"]
    folder = _draft_folder(draft_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "draft.json"
    path.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _append_segment(draft: dict[str, Any], kind: str, material: dict[str, Any], segment: dict[str, Any], track_name: str) -> None:
    draft["materials"][f"{kind}s"].append(material)
    tracks = draft["tracks"][kind]
    track = next((item for item in tracks if item["name"] == track_name), None)
    if track is None:
        track = {"id": str(uuid.uuid4()), "name": track_name, "type": kind, "segments": []}
        tracks.append(track)
    track["segments"].append(segment)


def _create_debug_video(output_path: Path, draft: dict[str, Any]) -> dict[str, Any]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    duration = max(float(draft["canvas_config"].get("duration") or 3), 1.0)
    width = int(draft["canvas_config"].get("width") or 1920)
    height = int(draft["canvas_config"].get("height") or 1080)
    fps = int(draft["canvas_config"].get("fps") or 30)

    if Path(FFMPEG_BIN).exists():
        cmd = [
            FFMPEG_BIN,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x111827:s={width}x{height}:r={fps}:d={duration}",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return {"path": str(output_path), "method": "ffmpeg_color_video"}

    manifest_path = output_path.with_suffix(".json")
    manifest_path.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"path": str(manifest_path), "method": "draft_manifest_only", "warning": "ffmpeg not found"}


class Handler(BaseHTTPRequestHandler):
    server_version = "Babel Agent OSCapCutBridge/0.1"

    def log_message(self, format: str, *args: Any) -> None:
        print(f"[{_now()}] {self.address_string()} {format % args}")

    def _read_payload(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw else {}

    def do_GET(self) -> None:
        if self.path == "/health":
            _json_response(self, 200, {"status": "healthy", "data_dir": str(DATA_DIR), "timestamp": _now()})
            return
        _json_response(self, 404, {"success": False, "error": f"Unknown endpoint: {self.path}"})

    def do_POST(self) -> None:
        try:
            payload = self._read_payload()
            if self.path == "/create_draft":
                self._create_draft(payload)
            elif self.path == "/add_video":
                self._add_media(payload, "video")
            elif self.path == "/add_audio":
                self._add_media(payload, "audio")
            elif self.path == "/add_text":
                self._add_text(payload)
            elif self.path == "/add_effect":
                self._add_effect(payload)
            elif self.path == "/save_draft":
                self._save_draft_response(payload)
            elif self.path == "/export_video":
                self._export(payload)
            else:
                _json_response(self, 404, {"success": False, "error": f"Unknown endpoint: {self.path}"})
        except Exception as exc:
            _json_response(self, 500, {"success": False, "error": str(exc)})

    def _create_draft(self, payload: dict[str, Any]) -> None:
        draft_id = str(payload.get("draft_id") or uuid.uuid4())
        draft = _blank_draft(
            draft_id=draft_id,
            draft_name=str(payload.get("draft_name") or payload.get("name") or "Untitled Draft"),
            width=int(payload.get("width") or 1920),
            height=int(payload.get("height") or 1080),
            fps=int(payload.get("fps") or 30),
            duration=float(payload.get("duration") or 60),
        )
        path = _save_draft(draft)
        _json_response(self, 200, {"success": True, "output": {"draft_id": draft_id, "draft_folder": str(path.parent), "draft_file": str(path)}})

    def _add_media(self, payload: dict[str, Any], kind: str) -> None:
        draft_id = str(payload["draft_id"])
        draft = _load_draft(draft_id)
        url_key = f"{kind}_url"
        source = str(payload[url_key])
        material_id = str(uuid.uuid4())
        segment_id = str(uuid.uuid4())
        start = float(payload.get("start") or payload.get("start_time") or 0)
        duration = float(payload.get("duration") or 5)
        material = {"id": material_id, "type": kind, "source": source, "duration": duration}
        segment = {
            "id": segment_id,
            "material_id": material_id,
            "start": start,
            "duration": duration,
            "target_start": float(payload.get("target_start") or start),
            "volume": float(payload.get("volume") or 1.0),
        }
        _append_segment(draft, kind, material, segment, str(payload.get("track_name") or f"{kind}_main"))
        path = _save_draft(draft)
        _json_response(self, 200, {"success": True, "output": {"draft_id": draft_id, "draft_file": str(path), "material_id": material_id, "segment_id": segment_id}})

    def _add_text(self, payload: dict[str, Any]) -> None:
        draft_id = str(payload["draft_id"])
        draft = _load_draft(draft_id)
        material_id = str(uuid.uuid4())
        segment_id = str(uuid.uuid4())
        material = {
            "id": material_id,
            "type": "text",
            "content": str(payload.get("text") or payload.get("content") or ""),
            "font_size": int(payload.get("font_size") or 48),
            "color": str(payload.get("color") or "#FFFFFF"),
        }
        segment = {
            "id": segment_id,
            "material_id": material_id,
            "start": float(payload.get("start") or payload.get("start_time") or 0),
            "duration": float(payload.get("duration") or 5),
            "position": {"x": payload.get("x"), "y": payload.get("y")},
        }
        _append_segment(draft, "text", material, segment, str(payload.get("track_name") or "text_main"))
        path = _save_draft(draft)
        _json_response(self, 200, {"success": True, "output": {"draft_id": draft_id, "draft_file": str(path), "material_id": material_id, "segment_id": segment_id}})

    def _add_effect(self, payload: dict[str, Any]) -> None:
        draft_id = str(payload["draft_id"])
        draft = _load_draft(draft_id)
        material_id = str(uuid.uuid4())
        segment_id = str(uuid.uuid4())
        material = {
            "id": material_id,
            "type": "effect",
            "effect_type": str(payload.get("effect_type") or ""),
            "effect_name": str(payload.get("effect_name") or payload.get("effect_type") or ""),
            "intensity": float(payload.get("intensity") or 1.0),
        }
        segment = {
            "id": segment_id,
            "material_id": material_id,
            "start": float(payload.get("start") or payload.get("start_time") or 0),
            "duration": float(payload.get("duration") or 2),
        }
        _append_segment(draft, "effect", material, segment, str(payload.get("track_name") or "effect_main"))
        path = _save_draft(draft)
        _json_response(self, 200, {"success": True, "output": {"draft_id": draft_id, "draft_file": str(path), "material_id": material_id, "segment_id": segment_id}})

    def _save_draft_response(self, payload: dict[str, Any]) -> None:
        draft_id = str(payload["draft_id"])
        draft = _load_draft(draft_id)
        path = _save_draft(draft)
        _json_response(self, 200, {"success": True, "output": {"draft_id": draft_id, "draft_folder": str(path.parent), "draft_file": str(path)}})

    def _export(self, payload: dict[str, Any]) -> None:
        draft_id = str(payload["draft_id"])
        draft = _load_draft(draft_id)
        fmt = str(payload.get("format") or "mp4").lstrip(".")
        output_path = EXPORTS_DIR / f"{draft_id}.{fmt}"
        export = _create_debug_video(output_path, draft)
        _json_response(self, 200, {"success": True, "output": {"draft_id": draft_id, "export": export, "draft_file": str(_draft_file(draft_id))}})


def main() -> None:
    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", DEFAULT_PORT), Handler)
    print(f"Babel Agent OS CapCut bridge listening on http://127.0.0.1:{DEFAULT_PORT}")
    print(f"Data dir: {DATA_DIR}")
    server.serve_forever()


if __name__ == "__main__":
    main()
