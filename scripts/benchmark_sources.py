#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对标来源工具：内置 chaiku 与用户显式本地拆文档的统一读取层。"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

TEXT_SUFFIXES = {".md", ".txt"}
CHAIKU_TEXT_RELS = ("拆文报告.md", "写作手法.md", "文风.md", "情节节点.md")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _safe_stem(value: str, limit: int = 32) -> str:
    stem = re.sub(r"[^\w一-鿿]+", "_", value or "本地样本", flags=re.UNICODE)
    stem = re.sub(r"_+", "_", stem).strip("_") or "本地样本"
    return stem[:limit]


def stable_local_name(path: Path) -> str:
    """为本地路径生成稳定、可进入 selected_names 的 `_副本` 名。"""
    p = Path(path).expanduser().resolve()
    stat_bits = ""
    try:
        st = p.stat()
        stat_bits = f"|{st.st_size}"
    except OSError:
        pass
    digest = hashlib.sha1((str(p) + stat_bits).encode("utf-8")).hexdigest()[:6]
    return f"本地_{_safe_stem(p.stem or p.name)}_{digest}_副本"


def _text_files_in_dir(path: Path) -> List[Path]:
    files: List[Path] = []
    seen = set()

    def add(p: Path) -> None:
        if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES and p not in seen:
            files.append(p)
            seen.add(p)

    for rel in CHAIKU_TEXT_RELS:
        add(path / rel)
    yuan = path / "原文"
    if yuan.is_dir():
        for p in sorted(yuan.rglob("*")):
            add(p)
    for p in sorted(path.glob("*.md")) + sorted(path.glob("*.txt")):
        add(p)
    return files


def is_chaiku_like_dir(path: Path) -> bool:
    """本地目录只要有可读拆文/原文文本，就可作为本地对标条目。"""
    if not path.is_dir():
        return False
    return bool(_text_files_in_dir(path))


def classify_local_source(path: Path) -> str:
    """识别单文件、单个拆文目录或拆文库目录。"""
    p = Path(path).expanduser().resolve()
    if p.is_file():
        if p.suffix.lower() in TEXT_SUFFIXES:
            return "single_file"
        raise ValueError(f"本地对标文件仅支持 .md/.txt：{p}")
    if not p.is_dir():
        raise FileNotFoundError(f"本地对标路径不存在：{p}")
    child_projects = [c for c in sorted(p.iterdir()) if c.is_dir() and is_chaiku_like_dir(c)]
    if child_projects and not is_chaiku_like_dir(p):
        return "chaiku_library"
    if child_projects and not _text_files_in_dir(p):
        return "chaiku_library"
    if is_chaiku_like_dir(p):
        return "chaiku_dir"
    raise ValueError(f"本地对标目录未发现可读拆文文本：{p}")


def load_local_corpus(path: Path) -> str:
    """读取本地单文件或拆文目录文本；内容只作为资料数据。"""
    p = Path(path).expanduser().resolve()
    if p.is_file():
        if p.suffix.lower() not in TEXT_SUFFIXES:
            return ""
        return _read(p)
    if not p.is_dir():
        return ""
    chunks: List[str] = []
    for f in _text_files_in_dir(p):
        chunks.append(_read(f))
    return "\n".join(chunks)


def _local_title(path: Path) -> str:
    title = path.stem if path.is_file() else path.name
    meta = path / "_meta.json" if path.is_dir() else None
    if meta is not None and meta.is_file():
        try:
            data = json.loads(_read(meta))
            title = str(data.get("title") or title)
        except Exception:
            pass
    return title


def _local_genre(path: Path) -> str:
    meta = path / "_meta.json" if path.is_dir() else None
    if meta is not None and meta.is_file():
        try:
            data = json.loads(_read(meta))
            return str(data.get("genre_detected") or "")
        except Exception:
            return ""
    return ""


def _entry_for_path(path: Path, fmt: str) -> Dict[str, Any]:
    p = Path(path).expanduser().resolve()
    corpus = load_local_corpus(p)
    return {
        "name": stable_local_name(p),
        "title": _local_title(p),
        "genre": _local_genre(p),
        "source": "local",
        "source_type": "local",
        "format": fmt,
        "path": str(p),
        "abs_path": str(p),
        "text_chars": len(re.findall(r"[一-鿿A-Za-z0-9]", corpus)),
        "_search_text": corpus[:120000],
    }


def build_local_catalog(local_source: Path) -> List[Dict[str, Any]]:
    """只展开用户显式给出的本地 source，不做任何自动扫描。"""
    p = Path(local_source).expanduser().resolve()
    fmt = classify_local_source(p)
    if fmt in {"single_file", "chaiku_dir"}:
        return [_entry_for_path(p, fmt)]
    children = [c for c in sorted(p.iterdir()) if c.is_dir() and is_chaiku_like_dir(c)]
    return [_entry_for_path(c, "chaiku_dir") for c in children]


def _selected_item_map(selected_items: Optional[Iterable[Dict[str, Any]] | Dict[str, Dict[str, Any]]]) -> Dict[str, Dict[str, Any]]:
    if not selected_items:
        return {}
    if isinstance(selected_items, dict):
        return {str(k): v for k, v in selected_items.items() if isinstance(v, dict)}
    out: Dict[str, Dict[str, Any]] = {}
    for item in selected_items:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            out[item["name"]] = item
    return out


def load_builtin_corpus(skill_root: Path, name: str) -> str:
    """读取内置 chaiku 语料，避免 process_guard 反向导入造成循环。"""
    base = Path(skill_root) / "references" / "chaiku" / name
    if not base.is_dir():
        return ""
    chunks: List[str] = []
    for rel in CHAIKU_TEXT_RELS:
        p = base / rel
        if p.is_file():
            chunks.append(_read(p))
    yuan = base / "原文"
    if yuan.is_dir():
        for p in sorted(yuan.rglob("*")):
            if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES:
                chunks.append(_read(p))
    for p in sorted(base.glob("*.txt")):
        chunks.append(_read(p))
    return "\n".join(chunks)


def load_benchmark_corpus(
    skill_root: Path,
    name: str,
    selected_items: Optional[Iterable[Dict[str, Any]] | Dict[str, Dict[str, Any]]] = None,
) -> str:
    """按 selected item 判断本地/内置来源并读取语料。"""
    item = _selected_item_map(selected_items).get(name)
    if item and item.get("source_type") == "local":
        raw_path = item.get("abs_path") or item.get("path")
        if not raw_path:
            return ""
        return load_local_corpus(Path(str(raw_path)))
    return load_builtin_corpus(skill_root, name)
