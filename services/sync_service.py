"""
同步服务
"""

import os
import hashlib
from pathlib import Path
from typing import List, Set
from datetime import datetime

from core.document_loader import DocumentLoader
from core.text_splitter import SmartSplitter
from core.vector_store import SecondBrainStore


class SyncService:
    """
    文件同步服务
    管理文件变更、增量同步
    """

    def __init__(self, watch_dirs: List[str]):
        self.watch_dirs = [Path(d) for d in watch_dirs]
        self.store = SecondBrainStore()
        self.loader = DocumentLoader()
        self.splitter = SmartSplitter()

        # 同步状态记录
        self.sync_state_file = Path(".sync_state")
        self.file_hashes: Dict[str, str] = {}
        self._load_state()

    def _load_state(self):
        """加载同步状态"""
        if self.sync_state_file.exists():
            import json
            with open(self.sync_state_file, "r") as f:
                self.file_hashes = json.load(f)

    def _save_state(self):
        """保存同步状态"""
        import json
        with open(self.sync_state_file, "w") as f:
            json.dump(self.file_hashes, f, indent=2)

    def _calculate_hash(self, file_path: Path) -> str:
        """计算文件哈希"""
        hasher = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    def scan_files(self) -> List[Path]:
        """扫描所有监控目录"""
        all_files = []
        for watch_dir in self.watch_dirs:
            if not watch_dir.exists():
                continue
            for ext in (".md", ".pdf", ".txt", ".html", ".docx"):
                all_files.extend(watch_dir.rglob(f"*{ext}"))
        return all_files

    def sync(self, force_full: bool = False):
        """
        执行同步
        """
        files = self.scan_files()
        current_hashes = {}

        for file_path in files:
            file_str = str(file_path)
            current_hash = self._calculate_hash(file_path)
            current_hashes[file_str] = current_hash

            # 检查是否需要更新
            if not force_full and file_str in self.file_hashes:
                if self.file_hashes[file_str] == current_hash:
                    continue  # 未变化，跳过

            # 同步文件
            print(f"同步: {file_path.name}")
            self._sync_file(file_path)

        # 清理已删除文件
        deleted = set(self.file_hashes.keys()) - set(current_hashes.keys())
        for file_str in deleted:
            print(f"删除索引: {file_str}")
            self.store.delete_by_source(file_str)

        # 更新状态
        self.file_hashes = current_hashes
        self._save_state()

        return {
            "synced": len([f for f in current_hashes if
                           f not in self.file_hashes or self.file_hashes.get(f) != current_hashes[f]]),
            "total": len(files),
            "deleted": len(deleted)
        }

    def _sync_file(self, file_path: Path):
        """同步单个文件"""
        try:
            # 删除旧索引
            self.store.delete_by_source(str(file_path))

            # 加载并分块
            docs = self.loader.load(file_path)
            chunks = self.splitter.split(docs, strategy="auto")

            # 添加时间戳
            mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
            for chunk in chunks:
                chunk.metadata["sync_time"] = mtime.isoformat()

            # 索引
            self.store.add_documents(chunks)

        except Exception as e:
            print(f"同步失败 {file_path}: {e}")