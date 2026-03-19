# -*- coding: utf-8 -*-
"""
缓存管理模块：基于文件的键值缓存，支持按类型分目录与过期清理。
"""

import json
import re
import hashlib
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import joblib

logger = logging.getLogger(__name__)


def _safe_key(key: str) -> str:
    """将 cache_key 转为安全文件名（保留可读性）"""
    safe = re.sub(r"[^\w\-.]", "_", key)
    return (safe[:120] + "_" + hashlib.md5(key.encode()).hexdigest()[:8]) if len(safe) > 128 else safe


def _meta_path(data_path: Path) -> Path:
    return data_path.with_suffix(data_path.suffix + ".meta.json")


class CacheManager:
    """文件缓存管理器：按类型分目录，支持过期天数与列表/统计/修复。"""

    def __init__(self, cache_dir: str, expire_days: int = 7):
        self.cache_dir = Path(cache_dir).expanduser().resolve()
        self.expire_days = expire_days
        self.expire_td = timedelta(days=expire_days)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _type_dir(self, cache_type: Optional[str] = None) -> Path:
        sub = (cache_type or "default").strip() or "default"
        d = self.cache_dir / sub
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _path(self, cache_key: str, cache_type: Optional[str] = None) -> Path:
        return self._type_dir(cache_type) / f"{_safe_key(cache_key)}.joblib"

    def get(self, cache_key: str, cache_type: Optional[str] = None) -> Any:
        """读取缓存，过期或不存在返回 None。"""
        path = self._path(cache_key, cache_type)
        if not path.exists():
            return None
        try:
            mtime = path.stat().st_mtime
            if datetime.now() - datetime.fromtimestamp(mtime) > self.expire_td:
                return None
            return joblib.load(path)
        except Exception as e:
            logger.warning("cache get error %s: %s", path, e)
            return None

    def set(
        self,
        cache_key: str,
        data: Any,
        cache_type: Optional[str] = None,
        description: Optional[str] = None,
    ) -> None:
        """写入缓存并写入元数据（便于 list_cache 显示真实 key）。"""
        path = self._path(cache_key, cache_type)
        try:
            joblib.dump(data, path)
            meta = _meta_path(path)
            meta.write_text(
                json.dumps({"cache_key": cache_key, "description": description or ""}, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            logger.warning("cache set error %s: %s", path, e)

    def delete(self, cache_key: str, cache_type: Optional[str] = None) -> bool:
        """删除指定键的缓存文件及元数据。"""
        path = self._path(cache_key, cache_type)
        meta = _meta_path(path)
        try:
            ok = False
            if path.exists():
                path.unlink()
                ok = True
            if meta.exists():
                meta.unlink()
            return ok
        except Exception as e:
            logger.warning("cache delete error %s: %s", path, e)
        return False

    def list_cache(self, cache_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """列出缓存项。cache_type 为 None 时遍历所有类型子目录。"""
        items: List[Dict[str, Any]] = []
        now = datetime.now()
        base = self.cache_dir
        if cache_type is not None:
            subdirs = [base / ((cache_type or "default").strip() or "default")]
        else:
            subdirs = [d for d in base.iterdir() if d.is_dir()]
        for sub in subdirs:
            if not sub.exists():
                continue
            typ = sub.name
            for path in sub.glob("*.joblib"):
                try:
                    st = path.stat()
                    mtime = datetime.fromtimestamp(st.st_mtime)
                    is_expired = (now - mtime) > self.expire_td
                    cache_key = path.stem
                    meta = _meta_path(path)
                    if meta.exists():
                        try:
                            meta_data = json.loads(meta.read_text(encoding="utf-8"))
                            cache_key = meta_data.get("cache_key", cache_key)
                        except Exception:
                            pass
                    items.append({
                        "cache_key": cache_key,
                        "cache_type": typ,
                        "created_at": mtime,
                        "file_size": st.st_size,
                        "is_expired": is_expired,
                        "exists": True,
                    })
                except Exception as e:
                    logger.debug("list_cache skip %s: %s", path, e)
        return items

    def get_cache_info(self) -> Dict[str, Any]:
        """汇总缓存数量、总大小(MB)、过期数量、按类型统计。"""
        items = self.list_cache()
        total_bytes = sum(i["file_size"] for i in items)
        expired = sum(1 for i in items if i["is_expired"])
        type_stats: Dict[str, Dict[str, Any]] = {}
        for i in items:
            t = i["cache_type"]
            if t not in type_stats:
                type_stats[t] = {"count": 0, "size_mb": 0.0, "expired": 0}
            type_stats[t]["count"] += 1
            type_stats[t]["size_mb"] += i["file_size"] / (1024 * 1024)
            if i["is_expired"]:
                type_stats[t]["expired"] += 1
        return {
            "cache_count": len(items),
            "total_size_mb": total_bytes / (1024 * 1024),
            "expired_count": expired,
            "type_stats": type_stats,
        }

    def clear_expired(self) -> bool:
        """删除所有过期文件。"""
        items = self.list_cache()
        removed = 0
        for i in items:
            if not i["is_expired"]:
                continue
            path = self._path(i["cache_key"], i["cache_type"])
            meta = _meta_path(path)
            try:
                if path.exists():
                    path.unlink()
                    removed += 1
                if meta.exists():
                    meta.unlink()
            except Exception as e:
                logger.warning("clear_expired %s: %s", path, e)
        logger.info("clear_expired removed %s files", removed)
        return True

    def clear_by_type(self, cache_type: str) -> bool:
        """删除指定类型下所有缓存。"""
        d = self._type_dir(cache_type)
        if not d.exists():
            return True
        removed = 0
        for path in d.glob("*.joblib"):
            try:
                path.unlink()
                removed += 1
            except Exception as e:
                logger.warning("clear_by_type %s: %s", path, e)
        logger.info("clear_by_type %s removed %s files", cache_type, removed)
        return True

    def clear_all(self) -> bool:
        """删除所有类型下所有缓存文件（保留类型子目录）。"""
        for sub in self.cache_dir.iterdir():
            if sub.is_dir():
                self.clear_by_type(sub.name)
        return True

    def clear(self, cache_type: Optional[str] = None) -> bool:
        """清理：未传类型则清空全部，否则按类型清理。"""
        if cache_type is None:
            return self.clear_all()
        return self.clear_by_type(cache_type)

    def repair_cache(self) -> Dict[str, Any]:
        """尝试加载每个缓存文件，删除损坏的；返回统计与错误列表。"""
        items = self.list_cache()
        deleted = 0
        errors: List[str] = []
        for i in items:
            path = self._type_dir(i["cache_type"]) / f"{i['cache_key']}.joblib"
            try:
                path = self._path(i["cache_key"], i["cache_type"])
                if not path.exists():
                    continue
                joblib.load(path)
            except Exception as e:
                try:
                    path.unlink()
                    _meta_path(path).unlink(missing_ok=True)
                    deleted += 1
                except Exception as e2:
                    errors.append(f"{path}: unlink {e2}")
                errors.append(f"{path}: load {e}")
        return {
            "corrupted_files": deleted,
            "deleted_files": deleted,
            "errors": errors,
        }
