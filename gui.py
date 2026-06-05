"""
Packager — 批量文件重命名 & 分包压缩工具
"""

import os, threading, math
import customtkinter as ctk
from tkinter import messagebox
from core import (batch_pack, batch_pack_by_size, batch_rename,
                   count_files, process, process_by_size, stat_folder)

# ── 主题 ──
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ── 配色系统 ──
class C:
    accent     = "#5398D0"   # 主色（柔和蓝）
    accent_h   = "#64A9E1"   # 主色悬停
    accent2    = "#7C6FF0"   # 第二主色（紫，重命名用）
    accent3    = "#F09840"   # 第三主色（橙，打包用）
    root       = "#090914"   # 窗口背景（更深）
    surface    = "#111126"   # 卡片背景
    surface2   = "#181838"   # 输入框背景
    border     = "#242450"   # 边框
    text       = "#ECECF4"   # 主文字
    text2      = "#9494B0"   # 次文字
    text3      = "#5C5C80"   # 弱文字
    success    = "#34D4A8"   # 成功
    warn       = "#F0AC3C"   # 警告
    danger     = "#E46464"   # 错误
    accent_dim = "#426890"   # 暗主色（装饰条用）

# ── 字体工厂 ──
_fc = {}
def F(s, w="normal", fam=None):
    k = (s, w, fam); v = _fc.get(k)
    if v is None:
        kw = dict(size=s, weight=w)
        if fam: kw["family"] = fam
        v = _fc[k] = ctk.CTkFont(**kw)
    return v

W, H = 680, 710  # 窗口（=最小）


class FilePackagerGUI:

    MODES = [
        ("仅重命名", "📝", "改名", "统一重命名为 基准名_0001.ext"),
        ("仅打包",   "📦", "打包", "分批压缩为 ZIP，不改文件名"),
        ("完整流程", "🔄", "完整", "先重命名再分批打包"),
    ]
    RN, PK, FL = 0, 1, 2
    PACK_COUNT, PACK_SIZE = "按数量", "按大小"  # 打包策略常量

    def __init__(self):
        self.root = ctk.CTk()
        self.root.title("Packager — 批量文件重命名 & 分包压缩")
        self.root.geometry(f"{W}x{H}")
        self.root.minsize(W, H)
        self.root.configure(fg_color=C.root)
        self.root.update_idletasks()
        self._center()
        try: self.root.iconbitmap(self._ico())
        except: pass
        self._running = False
        self._mode = self.FL
        self._mode_btns = []
        self._file_count = 0           # 缓存：文件数量
        self._total_bytes = 0          # 缓存：文件总字节数
        self._anim_pct = 0.0           # 动画：当前显示的进度 (0-100)
        self._anim_target = 0.0        # 动画：目标进度
        self._build()

    def _ico(self):
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
    def _center(self):
        w, h = self.root.winfo_width(), self.root.winfo_height()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry(f"+{(sw-w)//2}+{(sh-h)//2}")

    # ── 工具方法 ──
    def _section(self, parent, icon, title, accent_color=C.accent, top=8):
        """带装饰条的区块标题"""
        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.pack(fill=ctk.X, padx=12, pady=(top, 2))
        ctk.CTkFrame(bar, width=3, height=14, fg_color=accent_color, corner_radius=2
                     ).pack(side=ctk.LEFT, padx=(0, 6))
        ctk.CTkLabel(bar, text=f"{icon}  {title}", font=F(12, "bold"),
                     text_color=C.text).pack(side=ctk.LEFT)
        return bar

    # ═══ BUILD ═══
    def _build(self):
        P = 16

        # ── 顶部标题卡片 ──
        header_card = ctk.CTkFrame(self.root, fg_color=C.surface, corner_radius=12,
                                   border_width=1, border_color=C.border)
        header_card.pack(fill=ctk.X, padx=P, pady=(14, 0))

        hdr = ctk.CTkFrame(header_card, fg_color="transparent")
        hdr.pack(fill=ctk.X, padx=14, pady=(10, 8))

        # 图标圆形容器
        icon_ring = ctk.CTkFrame(hdr, width=36, height=36, fg_color=C.accent, corner_radius=18)
        icon_ring.pack(side=ctk.LEFT, padx=(0, 10))
        icon_ring.pack_propagate(False)
        ctk.CTkLabel(icon_ring, text="📦", font=ctk.CTkFont(size=18)
                     ).place(relx=0.5, rely=0.5, anchor=ctk.CENTER)

        meta = ctk.CTkFrame(hdr, fg_color="transparent")
        meta.pack(side=ctk.LEFT)
        ctk.CTkLabel(meta, text="Packager", font=F(16, "bold"), text_color=C.text).pack(anchor=ctk.W)
        ctk.CTkLabel(meta, text="批量文件重命名 & 分包压缩工具",
                     font=F(10), text_color=C.text2).pack(anchor=ctk.W)

        # ── 模式切换 ──
        mb = ctk.CTkFrame(self.root, fg_color="transparent")
        mb.pack(fill=ctk.X, padx=P, pady=(10, 0))
        mf = ctk.CTkFrame(mb, fg_color="transparent")
        mf.pack()
        mode_colors = [C.accent2, C.accent3, C.accent]  # 紫/橙/蓝
        for idx, (label, icon, short, _) in enumerate(self.MODES):
            ac = (idx == self._mode)
            mc = mode_colors[idx]
            b = ctk.CTkButton(
                mf, text=f"{icon}  {label}",
                font=F(11, "bold"), width=110, height=30, corner_radius=8,
                fg_color=C.surface if not ac else mc,
                hover_color=mc if ac else "#202045",
                text_color=C.text if ac else C.text2,
                border_width=1,
                border_color=mc if ac else C.border,
                command=lambda i=idx: self._switch_mode(i),
            )
            b.pack(side=ctk.LEFT, padx=3)
            self._mode_btns.append(b)

        # ── 主内容区 ──
        self.body = ctk.CTkFrame(self.root, fg_color="transparent")
        self.body.pack(fill=ctk.BOTH, expand=True, padx=P, pady=(8, 0))

        # ── 区块 1：文件夹 ──
        card1 = ctk.CTkFrame(self.body, fg_color=C.surface, corner_radius=10,
                             border_width=1, border_color=C.border)
        card1.pack(fill=ctk.X, pady=(0, 6))

        self._section(card1, "📁", "文件夹路径", C.accent)
        self.folder_var = ctk.StringVar()
        r = ctk.CTkFrame(card1, fg_color="transparent")
        r.pack(fill=ctk.X, padx=12, pady=(2, 0))
        self.folder_entry = ctk.CTkEntry(
            r, textvariable=self.folder_var,
            placeholder_text="选择或粘贴文件夹路径...",
            height=32, corner_radius=8,
            font=F(12), fg_color=C.surface2, border_color=C.border,
        )
        self.folder_entry.pack(side=ctk.LEFT, fill=ctk.X, expand=True, padx=(0, 6))
        self.browse_btn = ctk.CTkButton(
            r, text="浏览", width=56, height=32, corner_radius=8,
            font=F(10), fg_color=C.surface2, hover_color="#2A2A4A",
            border_width=1, border_color=C.border,
            command=self._browse
        )
        self.browse_btn.pack(side=ctk.RIGHT)
        self.card_info = ctk.CTkLabel(card1, text="", font=F(10), text_color=C.text3)
        self.card_info.pack(anchor=ctk.W, padx=14, pady=(2, 8))
        self.folder_var.trace_add("write", lambda *_: self._on_folder_change())

        # ── 区块 2：重命名 ──
        self.rename_card = ctk.CTkFrame(self.body, fg_color=C.surface, corner_radius=10,
                                         border_width=1, border_color=C.border)
        self.rename_card.pack(fill=ctk.X, pady=(0, 6))

        self._section(self.rename_card, "✏️", "新文件名", C.accent_dim)
        self.name_var = ctk.StringVar()
        self.name_entry = ctk.CTkEntry(
            self.rename_card, textvariable=self.name_var,
            placeholder_text="输入基准名，如：项目资料",
            height=32, corner_radius=8,
            font=F(12), fg_color=C.surface2, border_color=C.border,
        )
        self.name_entry.pack(fill=ctk.X, padx=12, pady=(2, 0))
        self.rename_hint = ctk.CTkLabel(self.rename_card, text="",
                                        font=F(9), text_color=C.text3)
        self.rename_hint.pack(anchor=ctk.W, padx=14, pady=(2, 8))

        # ── 区块 3：打包 ──
        self.pack_card = ctk.CTkFrame(self.body, fg_color=C.surface, corner_radius=10,
                                       border_width=1, border_color=C.border)
        self.pack_card.pack(fill=ctk.X, pady=(0, 6))

        self._section(self.pack_card, "📦", "打包设置", C.accent)

        # 前缀（仅打包模式可见）
        self.prefix_block = ctk.CTkFrame(self.pack_card, fg_color="transparent")
        ctk.CTkLabel(self.prefix_block, text="压缩包前缀", font=F(11, "bold"),
                     text_color=C.text).pack(anchor=ctk.W, padx=14, pady=(4, 2))
        self.pack_prefix_var = ctk.StringVar(value="pack")
        self.pack_prefix_entry = ctk.CTkEntry(
            self.prefix_block, textvariable=self.pack_prefix_var,
            placeholder_text="pack", height=32, corner_radius=8,
            font=F(12), fg_color=C.surface2, border_color=C.border,
        )
        self.pack_prefix_entry.pack(fill=ctk.X, padx=12)

        # 打包方式
        pmr = ctk.CTkFrame(self.pack_card, fg_color="transparent")
        pmr.pack(fill=ctk.X, padx=12, pady=(6, 2))
        ctk.CTkLabel(pmr, text="打包方式", font=F(11, "bold"),
                     text_color=C.text).pack(side=ctk.LEFT, padx=(0, 8))
        self.pack_mode_var = ctk.StringVar(value="按数量")
        self.pack_mode_btns = []
        for txt in (FilePackagerGUI.PACK_COUNT, FilePackagerGUI.PACK_SIZE):
            ac = (txt == FilePackagerGUI.PACK_COUNT)
            b = ctk.CTkButton(
                pmr, text=txt, font=F(10, "bold"),
                width=68, height=26, corner_radius=6,
                fg_color=C.accent if ac else C.surface2,
                hover_color=C.accent_h if ac else "#2A2A4A",
                text_color=C.text if ac else C.text2,
                border_width=1,
                border_color=C.accent if ac else C.border,
                command=lambda v=txt: self._switch_pack_mode(v),
            )
            b.pack(side=ctk.LEFT, padx=2)
            self.pack_mode_btns.append(b)

        # 按数量
        self.count_block = ctk.CTkFrame(self.pack_card, fg_color="transparent")
        cr = ctk.CTkFrame(self.count_block, fg_color="transparent")
        cr.pack(fill=ctk.X, padx=12, pady=(2, 0))
        ctk.CTkLabel(cr, text="每包文件数", font=F(11, "bold"),
                     text_color=C.text).pack(side=ctk.LEFT, padx=(0, 6))
        self.count_var = ctk.StringVar(value="100")
        self.count_entry = ctk.CTkEntry(
            cr, textvariable=self.count_var,
            width=80, height=30, corner_radius=6,
            font=F(11), fg_color=C.surface2, border_color=C.border,
        )
        self.count_entry.pack(side=ctk.LEFT, padx=(0, 5))
        self.count_entry.bind("<KeyRelease>", lambda e: self._clean_num(self.count_var))
        ctk.CTkLabel(cr, text="个/包", font=F(10), text_color=C.text2).pack(side=ctk.LEFT)

        # 按大小
        self.size_block = ctk.CTkFrame(self.pack_card, fg_color="transparent")
        sr = ctk.CTkFrame(self.size_block, fg_color="transparent")
        sr.pack(fill=ctk.X, padx=12, pady=(2, 0))
        ctk.CTkLabel(sr, text="每包最大", font=F(11, "bold"),
                     text_color=C.text).pack(side=ctk.LEFT, padx=(0, 6))
        self.size_var = ctk.StringVar(value="500")
        self.size_entry = ctk.CTkEntry(
            sr, textvariable=self.size_var,
            width=80, height=30, corner_radius=6,
            font=F(11), fg_color=C.surface2, border_color=C.border,
        )
        self.size_entry.pack(side=ctk.LEFT, padx=(0, 5))
        self.size_entry.bind("<KeyRelease>", lambda e: self._clean_num(self.size_var))
        ctk.CTkLabel(sr, text="MB/包", font=F(10), text_color=C.text2).pack(side=ctk.LEFT)

        # 删除选项
        self.delete_block = ctk.CTkFrame(self.pack_card, fg_color="transparent")
        self.delete_block.pack(fill=ctk.X, padx=12, pady=(6, 0))
        self.delete_var = ctk.BooleanVar(value=False)
        self.delete_cb = ctk.CTkCheckBox(
            self.delete_block, text="打包后删除原文件（不可恢复）",
            variable=self.delete_var, font=F(10), text_color=C.text2,
            fg_color=C.accent, hover_color=C.accent_h,
            checkmark_color="#FFFFFF", border_color=C.border,
        )
        self.delete_cb.pack(anchor=ctk.W)

        # 预估
        self.pack_est = ctk.CTkLabel(self.pack_card, text="", font=F(10), text_color=C.text3)
        self.pack_est.pack(anchor=ctk.W, padx=14, pady=(4, 8))

        # ── 预览绑定 ──
        self.name_var.trace_add("write", lambda *_: self._refresh())
        self.count_var.trace_add("write", lambda *_: self._refresh())
        self.size_var.trace_add("write", lambda *_: self._refresh())
        self.pack_prefix_var.trace_add("write", lambda *_: self._refresh())

        # ── 底部 ──
        btm = ctk.CTkFrame(self.root, fg_color="transparent")
        btm.pack(fill=ctk.X, padx=P, pady=(4, 12))

        pr = ctk.CTkFrame(btm, fg_color="transparent")
        pr.pack(fill=ctk.X, pady=(0, 6))

        self.pct_label = ctk.CTkLabel(pr, text="", font=F(14, "bold"),
                                       text_color=C.accent, width=42)
        self.pct_label.pack(side=ctk.LEFT, padx=(0, 6))

        self.progress_bar = ctk.CTkProgressBar(
            pr, height=6, corner_radius=3,
            progress_color=C.accent, fg_color=C.surface2
        )
        self.progress_bar.pack(side=ctk.LEFT, fill=ctk.X, expand=True, padx=(0, 8))
        self.progress_bar.set(0)

        self.status_var = ctk.StringVar(value="就绪")
        ctk.CTkLabel(pr, textvariable=self.status_var, font=F(10),
                     text_color=C.text2, width=130, anchor=ctk.E).pack(side=ctk.RIGHT)

        self.start_btn = ctk.CTkButton(
            btm, text="🚀  开 始 处 理",
            font=F(14, "bold"), height=38, corner_radius=10,
            fg_color=C.accent, hover_color=C.accent_h,
            command=self._start
        )
        self.start_btn.pack()

        # 初始状态
        self._switch_mode(self.FL)

    # ═══ MODE SWITCH ═══
    def _switch_mode(self, idx):
        self._mode = idx
        mode_colors = [C.accent2, C.accent3, C.accent]
        for i, b in enumerate(self._mode_btns):
            ac = (i == idx); mc = mode_colors[i]
            b.configure(fg_color=C.surface if not ac else mc,
                        text_color=C.text if ac else C.text2,
                        border_color=mc if ac else C.border)

        if idx == self.RN:
            self.rename_card.pack(fill=ctk.X, pady=(0, 6), before=self.pack_card)
            self.pack_card.pack_forget()
            self.delete_block.pack_forget()
            self.pack_est.pack_forget()
        elif idx == self.PK:
            self.rename_card.pack_forget()
            self.pack_card.pack(fill=ctk.X, pady=(0, 6))
            self.prefix_block.pack(fill=ctk.X, padx=0)
        else:
            self.rename_card.pack(fill=ctk.X, pady=(0, 6), before=self.pack_card)
            self.pack_card.pack(fill=ctk.X, pady=(0, 6))
            self.prefix_block.pack_forget()

        self._refresh()

    def _switch_pack_mode(self, mode):
        self.pack_mode_var.set(mode)
        for b in self.pack_mode_btns:
            ac = (b.cget("text") == mode)
            b.configure(fg_color=C.accent if ac else C.surface2,
                        text_color=C.text if ac else C.text2,
                        border_color=C.accent if ac else C.border)
        if mode == FilePackagerGUI.PACK_COUNT:
            self.size_block.pack_forget()
            self.count_block.pack(fill=ctk.X)
        else:
            self.count_block.pack_forget()
            self.size_block.pack(fill=ctk.X)
        self._refresh()

    # ═══ INTERACTIONS ═══
    def _browse(self):
        path = ctk.filedialog.askdirectory(title="选择要处理的文件夹")
        if path: self.folder_var.set(path)

    def _clean_num(self, var):
        v = var.get()
        cl = ''.join(filter(str.isdigit, v))
        var.set("1" if cl == "0" else cl)

    def _on_folder_change(self):
        path = self.folder_var.get().strip()
        if os.path.isdir(path):
            cnt, tb = stat_folder(path)
            self._file_count, self._total_bytes = cnt, tb
            if cnt > 0:
                if tb < 1048576: sz = f"{tb/1024:.0f} KB"
                elif tb < 1073741824: sz = f"{tb/1048576:.1f} MB"
                else: sz = f"{tb/1073741824:.2f} GB"
                self.card_info.configure(text=f"✓  检测到 {cnt} 个文件，共 {sz}",
                                         text_color=C.success)
            else:
                self.card_info.configure(text="⚠  文件夹为空", text_color=C.warn)
        else:
            self._file_count, self._total_bytes = 0, 0
            self.card_info.configure(text="")
        self._refresh()

    def _refresh(self):
        cnt = self._file_count
        tb = self._total_bytes
        base = self.name_var.get().strip() or "基准名"

        if cnt > 0 and self._mode != self.PK:
            self.rename_hint.configure(
                text=f"重命名格式：{base}_0001.ext ～ {base}_{cnt:04d}.ext")
        elif self._mode == self.PK:
            self.rename_hint.configure(text="")

        if cnt == 0 or self._mode == self.RN:
            if self._mode != self.RN:
                self.pack_est.configure(text="预计 — 个压缩包")
            return

        if self.pack_mode_var.get() == FilePackagerGUI.PACK_SIZE:
            ms = int(self.size_var.get()) if self.size_var.get().isdigit() else 500
            mx = ms * 1048576
            np = math.ceil(tb / mx) if mx > 0 else 1
            self.pack_est.configure(
                text=f"📦  预计 {max(np,1)} 个压缩包（每包 ≤ {ms} MB）",
                text_color=C.success)
        else:
            pp = int(self.count_var.get()) if self.count_var.get().isdigit() else 100
            np = math.ceil(cnt / max(pp, 1))
            prefix = self.pack_prefix_var.get().strip() or "pack"
            self.pack_est.configure(
                text=f"📦  预计 {np} 个压缩包（{prefix}_part01 ~ _part{np:02d}.zip）",
                text_color=C.success)

    # ═══ START ═══
    def _start(self):
        folder = self.folder_var.get().strip()
        if not folder or not os.path.isdir(folder):
            return self._msg("输入错误", "请选择有效的文件夹路径", "warning")

        md = self._mode; total = count_files(folder)
        if total == 0:
            return self._msg("输入错误", "文件夹中没有文件", "warning")

        if md in (self.RN, self.FL):
            name = self.name_var.get().strip()
            if not name:
                return self._msg("输入错误", "请输入新文件名", "warning")
            if any(c in name for c in r'\/:*?"<>|'):
                return self._msg("输入错误", "文件名不能包含特殊字符", "warning")

        if md in (self.PK, self.FL):
            if self.pack_mode_var.get() == FilePackagerGUI.PACK_SIZE:
                ss = self.size_var.get().strip()
                if not ss or not ss.isdigit() or int(ss) <= 0:
                    return self._msg("输入错误", "请输入有效的压缩包最大大小", "warning")
                pb = "size"; pp = int(ss) * 1048576
            else:
                cs = self.count_var.get().strip()
                if not cs or not cs.isdigit() or int(cs) <= 0:
                    return self._msg("输入错误", "请输入有效的每包文件数量", "warning")
                pb = "count"; pp = int(cs)
        else:
            pp = 0; pb = "count"

        da = self.delete_var.get() if md != self.RN else False

        if md == self.RN:
            msg = f"将重命名 {total} 个文件为：\n{name}_0001 ~ {name}_{total:04d}"
        elif md == self.PK:
            prefix = self.pack_prefix_var.get().strip() or "pack"
            if pb == "size":
                ms = int(self.size_var.get().strip())
                msg = f"将 {total} 个文件按大小打包\n每包最大 {ms} MB，文件名不变"
            else:
                msg = f"将 {total} 个文件打包\n每包 {pp} 个，文件名不变"
            if da: msg += "\n⚠  打包后删除原文件"
        else:
            if pb == "size":
                ms = int(self.size_var.get().strip())
                msg = f"① 重命名：{name}_0001 ~ {name}_{total:04d}\n② 按大小打包 ≤ {ms} MB"
            else:
                msg = f"① 重命名：{name}_0001 ~ {name}_{total:04d}\n② 打包，每包 {pp} 个"
            if da: msg += "\n⚠  打包后删除原文件"

        if not self._msg("确认操作", msg + "\n\n确认开始？", "askyesno"):
            return

        self._set_state(True)
        self.progress_bar.set(0)
        self.pct_label.configure(text="0%")
        self.status_var.set("处理中...")

        if md == self.RN:
            t = threading.Thread(target=self._run_rename, args=(folder, name), daemon=True)
        elif md == self.PK:
            prefix = self.pack_prefix_var.get().strip() or "pack"
            if pb == "size":
                t = threading.Thread(target=self._run_pack_sz, args=(folder, prefix, pp, da), daemon=True)
            else:
                t = threading.Thread(target=self._run_pack, args=(folder, prefix, pp, da), daemon=True)
        else:
            if pb == "size":
                t = threading.Thread(target=self._run_full_sz, args=(folder, name, pp, da), daemon=True)
            else:
                t = threading.Thread(target=self._run_full, args=(folder, name, pp, da), daemon=True)
        t.start()

    # ── 后台任务 ──
    def _cb(self):
        """创建线程安全进度回调"""
        return lambda pct, msg: self.root.after(0, lambda: self._prog(pct, msg))

    def _run_rename(self, folder, name):
        try:
            r = batch_rename(folder, name, progress_callback=self._cb())
            self.root.after(0, lambda: self._ok(
                f"✅  重命名完成！共 {len(r)} 个文件",
                f"批量重命名完成！\n\n共 {len(r)} 个文件\n{name}_0001 ~ _{len(r):04d}"))
        except Exception as e:
            self.root.after(0, lambda: self._err(str(e)))

    def _run_pack(self, folder, prefix, pp, da):
        try:
            n = batch_pack(folder, prefix, pp, da, progress_callback=self._cb())
            self.root.after(0, lambda: self._ok(
                f"✅  打包完成！共 {n} 个压缩包",
                f"分包压缩完成！\n\n共 {n} 个压缩包\n{prefix}_part01 ~ _part{n:02d}.zip"))
        except Exception as e:
            self.root.after(0, lambda: self._err(str(e)))

    def _run_pack_sz(self, folder, prefix, mx, da):
        try:
            n = batch_pack_by_size(folder, prefix, mx, da, progress_callback=self._cb())
            self.root.after(0, lambda: self._ok(
                f"✅  打包完成！共 {n} 个压缩包",
                f"按大小分包完成！\n\n共 {n} 个压缩包\n{prefix}_part01 ~ _part{n:02d}.zip"))
        except Exception as e:
            self.root.after(0, lambda: self._err(str(e)))

    def _run_full(self, folder, name, pp, da):
        try:
            r = process(folder, name, pp, da, self._cb())
            self.root.after(0, lambda: self._ok(
                f"✅  完成！{r['total_files']} 文件 → {r['num_packs']} 包",
                f"重命名并打包完成！\n\n📁 {r['total_files']} 个文件\n📦 {r['num_packs']} 个压缩包"))
        except FileExistsError as e:
            self.root.after(0, lambda: self._err(f"文件重名：{e}"))
        except Exception as e:
            self.root.after(0, lambda: self._err(str(e)))

    def _run_full_sz(self, folder, name, mx, da):
        try:
            r = process_by_size(folder, name, mx, da, self._cb())
            self.root.after(0, lambda: self._ok(
                f"✅  完成！{r['total_files']} 文件 → {r['num_packs']} 包",
                f"重命名并打包完成！\n\n📁 {r['total_files']} 个文件\n📦 {r['num_packs']} 个压缩包"))
        except FileExistsError as e:
            self.root.after(0, lambda: self._err(f"文件重名：{e}"))
        except Exception as e:
            self.root.after(0, lambda: self._err(str(e)))

    # ── 动画 ──
    def _anim_step(self):
        """平滑过渡进度条动画，每 20ms 逼近目标一步"""
        cur = self._anim_pct
        target = self._anim_target
        if abs(cur - target) < 0.3:
            self._anim_pct = target
            self._anim_running = False
        else:
            step = max(0.5, abs(target - cur) * 0.25)
            self._anim_pct = cur + step if target > cur else cur - step

        pct = self._anim_pct
        self.progress_bar.set(pct / 100.0)
        self.pct_label.configure(text=f"{int(pct)}%")

        if self._anim_pct != target:
            self.root.after(20, self._anim_step)

    def _anim_pulse(self, count=0):
        """完成时绿色脉冲：进度条交替闪烁 3 次"""
        colors = [C.success, C.accent]
        if count < 6:
            self.progress_bar.configure(progress_color=colors[count % 2])
            self.root.after(150, lambda: self._anim_pulse(count + 1))
        else:
            self.progress_bar.configure(progress_color=C.accent)

    # ── 结果 ──
    def _prog(self, pct, msg):
        self._anim_target = float(pct)
        self.status_var.set(msg)
        if not hasattr(self, '_anim_running') or not self._anim_running:
            self._anim_running = True
            self.root.after(0, self._anim_step)

    def _ok(self, status, msg):
        self._set_state(False)
        self._anim_target = 100.0
        self.pct_label.configure(text_color=C.success)
        self.status_var.set(status)
        self._anim_running = True
        self._anim_step()
        self.root.after(300, self._anim_pulse)
        self._msg("完成", msg, "info")

    def _err(self, msg):
        self._set_state(False)
        self._anim_target = 0.0
        self.pct_label.configure(text_color=C.danger)
        self.status_var.set(f"❌  {msg}")
        self._msg("错误", msg, "error")

    def _set_state(self, busy):
        self._running = busy
        if busy:
            self._anim_pct = 0.0; self._anim_target = 0.0
            self._anim_running = False
            self.pct_label.configure(text_color=C.accent)
            self.progress_bar.configure(progress_color=C.accent)
        s = "disabled" if busy else "normal"
        for w in [self.folder_entry, self.browse_btn, self.name_entry,
                  self.count_entry, self.size_entry, self.pack_prefix_entry,
                  self.start_btn]:
            try: w.configure(state=s)
            except: pass
        self.start_btn.configure(text="⏳  处理中..." if busy else "🚀  开 始 处 理")

    def _msg(self, title, msg, kind="info"):
        if kind == "info": return messagebox.showinfo(title, msg)
        elif kind == "warning": return messagebox.showwarning(title, msg)
        elif kind == "error": return messagebox.showerror(title, msg)
        elif kind == "askyesno": return messagebox.askyesno(title, msg)

    def run(self):
        self.root.mainloop()
