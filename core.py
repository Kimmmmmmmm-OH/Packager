"""
批量文件重命名 + 分包压缩 - 核心逻辑模块
"""

import os, math, re, zipfile
from typing import Callable, List, Optional, Tuple


def natural_sort_key(filename: str) -> tuple:
    """自然排序键：'2.txt' 排在 '10.txt' 前面。"""
    parts = re.split(r'(\d+)', filename)
    return tuple((0, int(p)) if p.isdigit() else (1, p.lower()) for p in parts)


def stat_folder(folder_path: str) -> Tuple[int, int]:
    """一次遍历返回 (文件数量, 总字节数)，不含子目录。"""
    if not os.path.isdir(folder_path):
        return 0, 0
    cnt, total = 0, 0
    try:
        with os.scandir(folder_path) as it:
            for entry in it:
                if entry.is_file():
                    cnt += 1
                    total += entry.stat().st_size
    except OSError:
        pass
    return cnt, total


def count_files(folder_path: str) -> int:
    """快速统计文件数量（不含子目录）。"""
    return stat_folder(folder_path)[0]


def scan_files(folder_path: str) -> List[str]:
    """扫描文件夹中所有文件，按自然排序返回完整路径列表。"""
    if not os.path.isdir(folder_path):
        raise ValueError(f"路径不存在或不是文件夹: {folder_path}")

    files = []
    try:
        with os.scandir(folder_path) as it:
            for entry in it:
                if entry.is_file():
                    files.append(entry.path)
    except OSError:
        pass

    files.sort(key=lambda f: natural_sort_key(os.path.basename(f)))
    return files


def _make_progress(total: int, start_pct: int, end_pct: int,
                   progress_callback: Optional[Callable[[int, str], None]]):
    """创建进度缩放器，将 0-100 的相对进度映射到 [start_pct, end_pct] 区间。"""
    span = end_pct - start_pct
    def report(relative_pct: float, msg: str):
        if progress_callback:
            pct = start_pct + int(relative_pct * span / 100)
            progress_callback(min(pct, end_pct), msg)
    return report, span


# ── 重命名 ──

def batch_rename(
    folder_path: str, base_name: str,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> List[str]:
    """批量重命名文件为 {base_name}_{序号:04d}{ext}。"""
    files = scan_files(folder_path)
    total = len(files)
    if total == 0:
        raise ValueError("文件夹中没有文件")

    renamed = []
    report, _ = _make_progress(total, 0, 40, progress_callback)

    for i, old_path in enumerate(files):
        _, ext = os.path.splitext(old_path)
        new_name = f"{base_name}_{i + 1:04d}{ext}"
        new_path = os.path.join(folder_path, new_name)
        if os.path.exists(new_path) and new_path != old_path:
            raise FileExistsError(f"目标文件名已存在: {new_name}")
        os.rename(old_path, new_path)
        renamed.append(new_path)
        report((i + 1) / total * 100, f"重命名中... {i + 1}/{total}")

    return renamed


# ── 打包 ──

def _write_zips(folder_path: str, pack_name: str, batches: List[List[str]],
                delete_after: bool, progress_callback, base_pct: int):
    """将已分好的批次写入 zip 文件，统一处理进度和删除。"""
    total = sum(len(b) for b in batches)
    num_packs = len(batches)
    report, _ = _make_progress(total, base_pct, base_pct + 60, progress_callback)
    global_idx = 0

    for pack_idx, batch_files in enumerate(batches):
        zip_path = os.path.join(folder_path, f"{pack_name}_part{pack_idx + 1:02d}.zip")
        batch_size_mb = sum(os.path.getsize(f) for f in batch_files) / (1024 * 1024)

        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for file_path in batch_files:
                zf.write(file_path, os.path.basename(file_path))
                global_idx += 1
                report(global_idx / total * 100,
                       f"打包中... 第{pack_idx + 1}/{num_packs}包 "
                       f"({len(batch_files)}个文件 / {batch_size_mb:.1f}MB) "
                       f"({global_idx}/{total})")

        if delete_after:
            for file_path in batch_files:
                try:
                    os.remove(file_path)
                except OSError:
                    pass

    return num_packs


def batch_pack(
    folder_path: str, pack_name: str, files_per_pack: int,
    delete_after: bool = False,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> int:
    """按文件数量分批打包为 zip。"""
    files = scan_files(folder_path)
    total = len(files)
    if total == 0:
        raise ValueError("文件夹中没有文件")
    if files_per_pack <= 0:
        raise ValueError("每包文件数量必须大于 0")

    batches = [files[i:i + files_per_pack] for i in range(0, total, files_per_pack)]
    return _write_zips(folder_path, pack_name, batches, delete_after, progress_callback, 40)


def batch_pack_by_size(
    folder_path: str, pack_name: str, max_size_bytes: int,
    delete_after: bool = False,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> int:
    """按文件原始大小分批打包，每包不超过 max_size_bytes。"""
    files = scan_files(folder_path)
    total = len(files)
    if total == 0:
        raise ValueError("文件夹中没有文件")
    if max_size_bytes <= 0:
        raise ValueError("压缩包最大大小必须大于 0")

    batches, cur_batch, cur_size = [], [], 0
    for fp in files:
        fsize = os.path.getsize(fp)
        if cur_batch and cur_size + fsize > max_size_bytes:
            batches.append(cur_batch)
            cur_batch, cur_size = [], 0
        cur_batch.append(fp)
        cur_size += fsize
    if cur_batch:
        batches.append(cur_batch)

    return _write_zips(folder_path, pack_name, batches, delete_after, progress_callback, 40)


# ── 完整流程 ──

def process(
    folder_path: str, base_name: str, files_per_pack: int,
    delete_after: bool = False,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> dict:
    """完整流程：扫描 → 重命名 → 按数量分包。"""
    total = count_files(folder_path)
    if total == 0:
        raise ValueError("文件夹中没有文件")
    if progress_callback:
        progress_callback(0, f"扫描完成，共 {total} 个文件")

    batch_rename(folder_path, base_name, progress_callback)
    num_packs = batch_pack(folder_path, base_name, files_per_pack, delete_after, progress_callback)

    if progress_callback:
        progress_callback(100, f"处理完成！共 {total} 个文件，{num_packs} 个压缩包")
    return {"total_files": total, "num_packs": num_packs, "base_name": base_name}


def process_by_size(
    folder_path: str, base_name: str, max_size_bytes: int,
    delete_after: bool = False,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> dict:
    """完整流程：扫描 → 重命名 → 按大小分包。"""
    total = count_files(folder_path)
    if total == 0:
        raise ValueError("文件夹中没有文件")
    if progress_callback:
        progress_callback(0, f"扫描完成，共 {total} 个文件")

    batch_rename(folder_path, base_name, progress_callback)
    num_packs = batch_pack_by_size(folder_path, base_name, max_size_bytes, delete_after, progress_callback)

    if progress_callback:
        progress_callback(100, f"处理完成！共 {total} 个文件，{num_packs} 个压缩包")
    return {"total_files": total, "num_packs": num_packs, "base_name": base_name}
