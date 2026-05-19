"""
文件监控：自动同步笔记变化
面试点：如何实现实时同步？→ watchdog + 增量索引
"""

import time
from pathlib import Path
from typing import List, Callable
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileModifiedEvent, FileCreatedEvent

from core.document_loader import DocumentLoader
from core.text_splitter import SmartSplitter
from core.vector_store import SecondBrainStore


class NoteSyncHandler(FileSystemEventHandler):
    """笔记同步处理器"""

    def __init__(self, store: SecondBrainStore):
        self.store = store
        self.loader = DocumentLoader()
        self.splitter = SmartSplitter()
        self.supported = (".md", ".pdf", ".txt")

    def on_modified(self, event):
        if event.is_directory:
            return
        if not event.src_path.endswith(self.supported):
            return

        print(f"文件修改: {event.src_path}")
        self._sync_file(event.src_path)

    def on_created(self, event):
        if event.is_directory:
            return
        if not event.src_path.endswith(self.supported):
            return

        print(f"新文件: {event.src_path}")
        self._sync_file(event.src_path)

    def _sync_file(self, file_path: str):
        """同步单个文件"""
        try:
            # 1. 删除旧数据
            self.store.delete_by_source(file_path)

            # 2. 加载新数据
            docs = self.loader.load(file_path)

            # 3. 分块
            chunks = self.splitter.split(docs, strategy="auto")

            # 4. 索引
            ids = self.store.add_documents(chunks)

            print(f"同步完成: {len(ids)} 个片段")

        except Exception as e:
            print(f"同步失败 {file_path}: {e}")


class FileWatcher:
    """文件监控管理器"""

    def __init__(self, watch_dirs: List[str]):
        self.watch_dirs = [Path(d) for d in watch_dirs]
        self.store = SecondBrainStore()
        self.observer = Observer()

    def start(self):
        """启动监控"""
        handler = NoteSyncHandler(self.store)

        for watch_dir in self.watch_dirs:
            if watch_dir.exists():
                self.observer.schedule(handler, str(watch_dir), recursive=True)
                print(f"监控目录: {watch_dir}")

        self.observer.start()

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            self.stop()

    def stop(self):
        self.observer.stop()
        self.observer.join()

    def initial_sync(self):
        """首次全量同步"""
        for watch_dir in self.watch_dirs:
            if not watch_dir.exists():
                continue

            for ext in (".md", ".pdf", ".txt"):
                for file_path in watch_dir.rglob(f"*{ext}"):
                    print(f"初始同步: {file_path}")
                    # 调用同步逻辑...