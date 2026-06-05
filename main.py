"""
批量文件重命名 + 分包压缩工具 — Packager
=========================================

功能：
  1. 输入文件夹路径，扫描所有文件
  2. 按新输入的名字统一重命名（保留原扩展名）
  3. 按指定数量分批压缩成 zip 包

用法：
  - GUI 模式（默认）：  python main.py  或  双击 Packager.exe
  - 命令行模式：       python main.py <文件夹路径> <新文件名> <每包数量> [--delete]
"""

import io
import sys

# 解决 Windows 终端 GBK 编码问题（仅在控制台模式下）
if sys.platform == "win32" and sys.stdout and hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def main():
    if len(sys.argv) >= 4:
        run_cli()
    else:
        from gui import FilePackagerGUI
        app = FilePackagerGUI()
        app.run()


def run_cli():
    """命令行模式"""
    from core import process

    folder_path = sys.argv[1]
    base_name = sys.argv[2]
    files_per_pack = int(sys.argv[3])
    delete_after = "--delete" in sys.argv

    def progress(pct, msg):
        bar_len = 40
        filled = int(bar_len * pct / 100)
        bar = "=" * filled + "-" * (bar_len - filled)
        print(f"\r[{bar}] {pct:3d}%  {msg}", end="", flush=True)

    try:
        result = process(folder_path, base_name, files_per_pack, delete_after, progress)
        print()
        print("[OK] 处理完成！")
        print(f"   文件总数：{result['total_files']}")
        print(f"   压缩包数：{result['num_packs']}")
        print(f"   命名格式：{result['base_name']}_0001 ~ _{result['total_files']:04d}")
    except Exception as e:
        print(f"\n[FAIL] 处理失败：{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
