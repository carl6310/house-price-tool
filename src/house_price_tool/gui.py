from __future__ import annotations

import json
import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

import sv_ttk

from house_price_tool.workbook import default_output_path


SETTINGS_PATH = Path.home() / "Library" / "Application Support" / "HousePriceTool" / "settings.json"
REPORT_SHEET_NAMES = {"所有总价区间", "总价面积分布", "详细价格表", "房价分布", "户型统计表", "核价异常"}
_HEAVY_MODULES: dict[str, Any] | None = None
_HEAVY_MODULES_LOCK = threading.Lock()


def _load_heavy_modules() -> dict[str, Any]:
    global _HEAVY_MODULES
    if _HEAVY_MODULES is not None:
        return _HEAVY_MODULES
    with _HEAVY_MODULES_LOCK:
        if _HEAVY_MODULES is None:
            import pandas as pd

            from house_price_tool.analyzer.report import analyze_sheet
            from house_price_tool.normalizers.registry import normalize_workbook
            from house_price_tool.workbook import remove_default_normalized_output

            _HEAVY_MODULES = {
                "pd": pd,
                "analyze_sheet": analyze_sheet,
                "normalize_workbook": normalize_workbook,
                "remove_default_normalized_output": remove_default_normalized_output,
            }
    return _HEAVY_MODULES


def _open_path(path: Path) -> None:
    subprocess.run(["open", str(path)], check=False)


def _load_gui_settings(path: Path | None = None) -> dict[str, Any]:
    target = path or SETTINGS_PATH
    try:
        with target.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_gui_settings(settings: dict[str, Any], path: Path | None = None) -> None:
    target = path or SETTINGS_PATH
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as handle:
            json.dump(settings, handle, ensure_ascii=False, indent=2)
    except OSError:
        pass


def _saved_directory(value: object) -> Path:
    if isinstance(value, str):
        path = Path(value).expanduser()
        if path.is_dir():
            return path
    return Path.home()


def _saved_interval(value: object) -> str:
    text = str(value).strip()
    return text if text.isdigit() and int(text) > 0 else "50"


def _is_analyzable_header(values: tuple[object, ...]) -> bool:
    headers = {str(value).strip() for value in values if value is not None and str(value).strip()}
    required = {"室号", "总价"}
    unit_aliases = {"单元号", "门牌号", "门牌", "幢号/门牌号"}
    area_aliases = {"面积", "建筑面积", "预测面积"}
    return required.issubset(headers) and bool(unit_aliases & headers) and bool(area_aliases & headers)


class RoundedButton(tk.Canvas):
    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        command,
        *,
        fill: str,
        hover_fill: str,
        text_color: str,
        border: str | None = None,
        font: tuple[str, int, str] = ("PingFang SC", 12, "bold"),
        height: int = 44,
        radius: int = 10,
        min_width: int = 168,
    ) -> None:
        super().__init__(
            parent,
            height=height,
            width=min_width,
            bg=parent.cget("bg"),
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._text = text
        self._command = command
        self._fill = fill
        self._hover_fill = hover_fill
        self._text_color = text_color
        self._border = border
        self._font = font
        self._radius = radius
        self._current_fill = fill
        self._enabled = True
        self.bind("<Configure>", lambda _event: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _rounded_rect(self, x1: int, y1: int, x2: int, y2: int, radius: int, **kwargs) -> None:
        points = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1,
            x2, y1 + radius,
            x2, y2 - radius,
            x2, y2,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y2,
            x1, y2 - radius,
            x1, y1 + radius,
            x1, y1,
        ]
        self.create_polygon(points, smooth=True, splinesteps=16, **kwargs)

    def _redraw(self) -> None:
        self.delete("all")
        width = max(self.winfo_width(), 120)
        height = max(self.winfo_height(), 36)
        self._rounded_rect(
            1,
            1,
            width - 1,
            height - 1,
            self._radius,
            fill=self._current_fill if self._enabled else "#EEF2F6",
            outline=(self._border or self._current_fill) if self._enabled else "#D0D5DD",
        )
        self.create_text(
            width // 2,
            height // 2,
            text=self._text,
            fill=self._text_color if self._enabled else "#98A2B3",
            font=self._font,
        )

    def _on_enter(self, _event) -> None:
        if not self._enabled:
            return
        self._current_fill = self._hover_fill
        self._redraw()

    def _on_leave(self, _event) -> None:
        if not self._enabled:
            return
        self._current_fill = self._fill
        self._redraw()

    def _on_click(self, _event) -> None:
        if self._enabled:
            self._command()

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self._current_fill = self._fill
        self.configure(cursor="hand2" if enabled else "arrow")
        self._redraw()


class HousePriceToolApp(tk.Tk):
    SHEET_PLACEHOLDER = "请先整理标准表"

    def __init__(self) -> None:
        super().__init__()
        self.title("房价整理工作台")
        self.call("tk", "appname", "房价整理工作台")
        self.geometry("1280x820")
        self.minsize(1120, 720)

        self.settings = _load_gui_settings()
        self.last_input_dir = _saved_directory(self.settings.get("last_input_dir"))
        self.file_var = tk.StringVar()
        self.interval_var = tk.StringVar(value=_saved_interval(self.settings.get("interval")))
        self.all_sheets_var = tk.BooleanVar(value=bool(self.settings.get("all_sheets", True)))
        self.selected_sheet_var = tk.StringVar(value=self.SHEET_PLACEHOLDER)
        self.status_var = tk.StringVar(value="请选择 Excel 文件")
        saved_output = Path(str(self.settings.get("last_output", ""))).expanduser()
        self.last_output: Path | None = saved_output if saved_output.exists() else None
        self.normalized_output: Path | None = None
        self.converted_sheets: list[str] = []
        self.is_processing = False
        self.action_buttons: list[RoundedButton] = []
        self.file_button: ttk.Button | None = None
        self.refresh_sheets_button: ttk.Button | None = None
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()

        sv_ttk.set_theme("light")
        self._configure_styles()
        self._build_ui()
        self.after(100, self._drain_events)
        self.after_idle(self._preload_processing_modules)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── UI construction ─────────────────────────────────────────────

    def _configure_styles(self) -> None:
        self.configure(bg="#F4F7FA")
        style = ttk.Style(self)
        base_font = ("PingFang SC", 12)
        small_font = ("PingFang SC", 11)

        style.configure("App.TFrame", background="#F4F7FA")
        style.configure("Surface.TFrame", background="#FFFFFF")
        style.configure("Title.TLabel", background="#FFFFFF", foreground="#172033", font=("PingFang SC", 22, "bold"))
        style.configure("Subtitle.TLabel", background="#F4F7FA", foreground="#667085", font=small_font)
        style.configure("Body.TLabel", background="#FFFFFF", foreground="#172033", font=("PingFang SC", 12, "bold"))
        style.configure("Muted.TLabel", background="#FFFFFF", foreground="#667085", font=("PingFang SC", 10))
        style.configure("Status.TLabel", background="#EAF7F4", foreground="#0F766E", font=("PingFang SC", 11, "bold"), padding=(12, 5))
        style.configure("Section.TLabelframe", background="#FFFFFF", borderwidth=1, relief="solid")
        style.configure("Section.TLabelframe.Label", background="#FFFFFF", foreground="#172033", font=("PingFang SC", 12, "bold"))
        style.configure("Primary.TButton", font=("PingFang SC", 12, "bold"), padding=(18, 8))
        style.configure("Secondary.TButton", font=small_font, padding=(12, 7))
        style.configure("Compact.TButton", font=small_font, padding=(10, 6))
        style.configure("File.TButton", font=("PingFang SC", 12, "bold"), padding=(14, 7))
        style.configure("TEntry", font=base_font, padding=(8, 5))
        style.configure("TCombobox", font=base_font, padding=(8, 5))
        style.configure(
            "Treeview",
            rowheight=31,
            font=("PingFang SC", 11),
            background="#FFFFFF",
            fieldbackground="#FFFFFF",
            borderwidth=1,
        )
        style.configure("Treeview.Heading", font=("PingFang SC", 11, "bold"), foreground="#172033", padding=(8, 8))

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        shell = tk.Frame(self, bg="#F4F7FA")
        shell.grid(row=0, column=0, sticky="nsew")
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(1, weight=1)

        self._build_header(shell)

        content = tk.Frame(shell, bg="#F4F7FA", padx=20, pady=18)
        content.grid(row=1, column=0, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(2, weight=1)

        work_panel = tk.Frame(
            content,
            bg="#FFFFFF",
            highlightbackground="#E7ECF2",
            highlightthickness=1,
            padx=16,
            pady=16,
        )
        work_panel.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        work_panel.columnconfigure(0, weight=1)
        work_panel.columnconfigure(2, minsize=380)

        left_panel = tk.Frame(work_panel, bg="#FFFFFF")
        left_panel.grid(row=0, column=0, sticky="ew", padx=(8, 16))
        left_panel.columnconfigure(1, weight=1)

        tk.Label(left_panel, text="Excel 文件", bg="#FFFFFF", fg="#172033", font=("PingFang SC", 13, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 10)
        )
        ttk.Entry(left_panel, textvariable=self.file_var).grid(row=1, column=0, columnspan=2, sticky="ew", padx=(0, 12))
        self.file_button = ttk.Button(left_panel, text="选择文件", command=self._browse_file, style="File.TButton")
        self.file_button.grid(row=1, column=2, sticky="e")

        tk.Frame(left_panel, bg="#EEF2F6", height=1).grid(row=2, column=0, columnspan=3, sticky="ew", pady=15)

        controls_row = tk.Frame(left_panel, bg="#FFFFFF")
        controls_row.grid(row=3, column=0, columnspan=3, sticky="ew")
        controls_row.columnconfigure(1, weight=1)

        interval_frame = tk.Frame(controls_row, bg="#FFFFFF")
        interval_frame.grid(row=0, column=0, sticky="w", padx=(0, 42))
        tk.Label(interval_frame, text="总价区间", bg="#FFFFFF", fg="#172033", font=("PingFang SC", 12, "bold")).grid(
            row=0, column=0, sticky="w", padx=(0, 12)
        )
        ttk.Entry(interval_frame, textvariable=self.interval_var, width=6).grid(row=0, column=1, padx=(0, 6))
        tk.Label(interval_frame, text="万元", bg="#FFFFFF", fg="#172033", font=("PingFang SC", 12)).grid(row=0, column=2, padx=(0, 24))
        ttk.Checkbutton(interval_frame, text="扫描全部工作表", variable=self.all_sheets_var).grid(row=0, column=3)

        self.sheet_picker = tk.Frame(controls_row, bg="#FFFFFF")
        self.sheet_picker.columnconfigure(0, weight=1)
        tk.Label(
            self.sheet_picker,
            text="选择要分析的表",
            bg="#FFFFFF",
            fg="#172033",
            font=("PingFang SC", 12, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.refresh_sheets_button = ttk.Button(
            self.sheet_picker,
            text="刷新列表",
            command=lambda: self._reload_analysis_sheets(show_message=True),
            style="Compact.TButton",
            width=8,
        )
        self.refresh_sheets_button.grid(row=0, column=1, sticky="e", pady=(0, 6))
        self.sheet_combo = ttk.Combobox(
            self.sheet_picker,
            textvariable=self.selected_sheet_var,
            state="readonly",
            values=[self.SHEET_PLACEHOLDER],
            postcommand=lambda: self._reload_analysis_sheets(show_message=False),
        )
        self.sheet_combo.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.sheet_combo.bind("<<ComboboxSelected>>", lambda _event: self._refresh_preview())

        tk.Frame(work_panel, bg="#EEF2F6", width=1).grid(row=0, column=1, sticky="ns", padx=(0, 16))

        action_panel = tk.Frame(work_panel, bg="#FFFFFF")
        action_panel.grid(row=0, column=2, sticky="nsew")
        action_panel.columnconfigure(0, weight=1)
        action_panel.columnconfigure(1, weight=1)

        normalize_button = self._primary_button(action_panel, "整理标准表", self._normalize_only)
        normalize_button.grid(row=0, column=0, columnspan=2, sticky="ew", ipady=9, pady=(0, 12))
        self.action_buttons.append(normalize_button)

        analyze_button = self._outline_button(action_panel, "生成分析表", self._analyze_selected)
        analyze_button.grid(row=1, column=0, sticky="ew", padx=(0, 10), pady=(0, 10))
        self.action_buttons.append(analyze_button)

        open_output_button = self._outline_button(action_panel, "打开结果", self._open_last_output)
        open_output_button.grid(row=1, column=1, sticky="ew", pady=(0, 10))
        self.action_buttons.append(open_output_button)

        open_folder_button = self._outline_button(action_panel, "打开文件夹", self._open_last_folder)
        open_folder_button.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.action_buttons.append(open_folder_button)

        result_frame = tk.Frame(
            content,
            bg="#FFFFFF",
            highlightbackground="#E7ECF2",
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        result_frame.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        result_frame.columnconfigure(1, weight=1)

        title_frame = tk.Frame(result_frame, bg="#FFFFFF")
        title_frame.grid(row=0, column=0, sticky="nw", padx=(0, 22))
        tk.Frame(title_frame, bg="#0F766E", width=4, height=24).grid(row=0, column=0, rowspan=2, sticky="ns", padx=(0, 10))
        tk.Label(title_frame, text="分析摘要", bg="#FFFFFF", fg="#172033", font=("PingFang SC", 14, "bold")).grid(row=0, column=1, sticky="w")
        tk.Label(
            title_frame,
            text="生成分析表后显示关键指标",
            bg="#FFFFFF",
            fg="#667085",
            font=("PingFang SC", 10),
        ).grid(row=1, column=1, sticky="w", pady=(8, 0))

        self.summary_frame = tk.Frame(result_frame, bg="#FFFFFF")
        self.summary_frame.grid(row=0, column=1, sticky="ew")
        for idx in range(5):
            self.summary_frame.columnconfigure(idx, weight=1, uniform="summary")
        self.summary_labels: dict[str, tk.Label] = {}
        self._build_summary_card()

        workspace = tk.Frame(
            content,
            bg="#FFFFFF",
            highlightbackground="#E7ECF2",
            highlightthickness=1,
        )
        workspace.grid(row=2, column=0, sticky="nsew")
        workspace.columnconfigure(0, weight=1)
        workspace.rowconfigure(1, weight=1)

        tab_bar = tk.Frame(workspace, bg="#FFFFFF")
        tab_bar.grid(row=0, column=0, sticky="ew", padx=20, pady=(10, 0))
        self.preview_tab = self._tab_label(tab_bar, "整理预览", True, lambda: self._show_tab("preview"))
        self.preview_tab.grid(row=0, column=0, padx=(0, 26), sticky="w")
        self.log_tab = self._tab_label(tab_bar, "处理日志", False, lambda: self._show_tab("log"))
        self.log_tab.grid(row=0, column=1, sticky="w")

        self.preview_panel = tk.Frame(workspace, bg="#FFFFFF")
        self.preview_panel.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self.preview_panel.rowconfigure(0, weight=1)
        self.preview_panel.columnconfigure(0, weight=1)

        self.preview_tree = ttk.Treeview(self.preview_panel, show="headings", selectmode="browse")
        self.preview_tree.grid(row=0, column=0, sticky="nsew")
        self.preview_tree.tag_configure("odd", background="#FFFFFF")
        self.preview_tree.tag_configure("even", background="#F8FAFC")

        tree_yscroll = ttk.Scrollbar(self.preview_panel, orient="vertical", command=self.preview_tree.yview)
        tree_yscroll.grid(row=0, column=1, sticky="ns")
        tree_xscroll = ttk.Scrollbar(self.preview_panel, orient="horizontal", command=self.preview_tree.xview)
        tree_xscroll.grid(row=1, column=0, sticky="ew")
        self.preview_tree.configure(yscrollcommand=tree_yscroll.set, xscrollcommand=tree_xscroll.set)

        self.log_panel = tk.Frame(workspace, bg="#FFFFFF")
        self.log_panel.rowconfigure(0, weight=1)
        self.log_panel.columnconfigure(0, weight=1)

        self.log_text = tk.Text(
            self.log_panel,
            height=16,
            wrap="word",
            bg="#FFFFFF",
            fg="#344054",
            insertbackground="#172033",
            relief="flat",
            padx=12,
            pady=10,
            font=("PingFang SC", 12),
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")
        log_y = ttk.Scrollbar(self.log_panel, orient="vertical", command=self.log_text.yview)
        log_y.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=log_y.set)

        status_bar = tk.Frame(
            shell,
            bg="#FFFFFF",
            highlightbackground="#E7ECF2",
            highlightthickness=1,
            padx=18,
            pady=10,
        )
        status_bar.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 14))
        status_bar.columnconfigure(1, weight=1)

        tk.Label(status_bar, textvariable=self.status_var, bg="#FFFFFF", fg="#475467", font=("PingFang SC", 11)).grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(status_bar, mode="indeterminate", length=460)
        self.progress.grid(row=0, column=1, sticky="ew", padx=(24, 12))
        self.progress_label = tk.Label(status_bar, text="待处理", bg="#FFFFFF", fg="#475467", font=("PingFang SC", 11))
        self.progress_label.grid(row=0, column=2, sticky="e")

    def _build_header(self, parent: tk.Widget) -> None:
        header = tk.Frame(
            parent,
            bg="#FFFFFF",
            height=60,
            highlightbackground="#E7ECF2",
            highlightthickness=1,
        )
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        header.columnconfigure(0, weight=1)

        title = tk.Frame(header, bg="#FFFFFF")
        title.grid(row=0, column=0, sticky="w", padx=22)
        tk.Label(title, text="房价整理工作台", bg="#FFFFFF", fg="#172033", font=("PingFang SC", 22, "bold")).grid(row=0, column=0)

    def _preload_processing_modules(self) -> None:
        thread = threading.Thread(target=self._preload_processing_modules_worker, daemon=True)
        thread.start()

    def _preload_processing_modules_worker(self) -> None:
        try:
            _load_heavy_modules()
        except Exception as exc:
            self.events.put(("log", f"后台预热失败，首次处理时会重试: {exc}"))

    def _current_settings(self) -> dict[str, Any]:
        settings: dict[str, Any] = {
            "last_input_dir": str(self.last_input_dir),
            "interval": self.interval_var.get().strip() or "50",
            "all_sheets": self.all_sheets_var.get(),
        }
        if self.last_output and self.last_output.exists():
            settings["last_output"] = str(self.last_output)
        return settings

    def _save_current_settings(self) -> None:
        _save_gui_settings(self._current_settings())

    def _on_close(self) -> None:
        self._save_current_settings()
        self.destroy()

    def _primary_button(self, parent: tk.Widget, text: str, command) -> tk.Button:
        return RoundedButton(
            parent,
            text=text,
            command=command,
            fill="#087A7D",
            hover_fill="#066D70",
            text_color="#FFFFFF",
            font=("PingFang SC", 13, "bold"),
            height=48,
            radius=12,
        )

    def _outline_button(
        self,
        parent: tk.Widget,
        text: str,
        command,
        min_width: int | None = None,
    ) -> RoundedButton:
        return RoundedButton(
            parent,
            text=text,
            command=command,
            fill="#FFFFFF",
            hover_fill="#F4FAFB",
            text_color="#0C6B8E",
            border="#C8D6E1",
            font=("PingFang SC", 12, "bold"),
            height=44,
            radius=10,
            min_width=min_width or 168,
        )

    def _tab_label(self, parent: tk.Widget, text: str, active: bool, command) -> tk.Frame:
        tab = tk.Frame(parent, bg="#FFFFFF", cursor="hand2")
        label = tk.Label(
            tab,
            text=text,
            bg="#FFFFFF",
            fg="#0F766E" if active else "#172033",
            font=("PingFang SC", 12, "bold"),
            padx=6,
            pady=8,
            cursor="hand2",
        )
        label.grid(row=0, column=0)
        underline = tk.Frame(tab, bg="#0F766E" if active else "#FFFFFF", height=3)
        underline.grid(row=1, column=0, sticky="ew")
        tab._label = label  # type: ignore[attr-defined]
        tab._underline = underline  # type: ignore[attr-defined]
        tab.bind("<Button-1>", lambda _event: command())
        label.bind("<Button-1>", lambda _event: command())
        return tab

    def _show_tab(self, tab_name: str) -> None:
        active_preview = tab_name == "preview"
        self.preview_panel.grid_forget()
        self.log_panel.grid_forget()
        if active_preview:
            self.preview_panel.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        else:
            self.log_panel.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))

        for tab, is_active in [(self.preview_tab, active_preview), (self.log_tab, not active_preview)]:
            tab._label.configure(fg="#0F766E" if is_active else "#172033")  # type: ignore[attr-defined]
            tab._underline.configure(bg="#0F766E" if is_active else "#FFFFFF")  # type: ignore[attr-defined]

    def _build_summary_card(self) -> None:
        """Build the summary card labels (initially hidden)."""
        fields = [
            ("total_units", "套数"),
            ("buildings", "楼幢"),
            ("unit_types", "户型"),
            ("price_range", "总价区间"),
            ("area_range", "面积区间"),
        ]
        for idx, (key, label) in enumerate(fields):
            card = tk.Frame(
                self.summary_frame,
                bg="#FBFCFE",
                highlightbackground="#E8EEF4",
                highlightthickness=1,
                padx=15,
                pady=10,
            )
            card.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 8, 0))
            tk.Label(card, text=label, bg="#FBFCFE", fg="#667085", font=("PingFang SC", 10)).grid(row=0, column=0, sticky="w")
            value_label = tk.Label(card, text="—", bg="#FBFCFE", fg="#087A7D", font=("PingFang SC", 15, "bold"))
            value_label.grid(row=1, column=0, sticky="w", pady=(3, 0))
            self.summary_labels[key] = value_label

    def _show_summary(self, stats: dict) -> None:
        """Show the summary card with analysis results."""
        self.summary_labels["total_units"].configure(text=f"{stats['total_units']} 套")
        self.summary_labels["buildings"].configure(text=f"{stats['buildings']} 栋")
        self.summary_labels["unit_types"].configure(text=f"{stats['unit_types']} 种")
        self.summary_labels["price_range"].configure(text=stats["price_range"])
        self.summary_labels["area_range"].configure(text=stats["area_range"])

    def _hide_summary(self) -> None:
        for label in self.summary_labels.values():
            label.configure(text="—")

    # ── File browsing ────────────────────────────────────────────────

    def _browse_file(self) -> None:
        if self.is_processing:
            messagebox.showinfo("正在处理", "当前任务还没完成，请稍后再选择新文件。")
            return
        path = filedialog.askopenfilename(
            title="选择一房一价 Excel",
            initialdir=str(self.last_input_dir),
            filetypes=[("Excel 文件", "*.xlsx *.xls"), ("所有文件", "*.*")],
        )
        if path:
            self.last_input_dir = Path(path).expanduser().parent
            self.file_var.set(path)
            self._reset_result_state()
            self._log(f"已选择: {path}")
            self.status_var.set("已选择 Excel 文件，请先整理标准表")
            self._save_current_settings()

    def _reset_result_state(self) -> None:
        self.progress.stop()
        self.progress_label.configure(text="待处理")
        self.last_output = None
        self.normalized_output = None
        self.converted_sheets = []
        self.selected_sheet_var.set(self.SHEET_PLACEHOLDER)
        self.sheet_combo.configure(values=[self.SHEET_PLACEHOLDER])
        self._set_sheet_picker_visible(False)
        self._hide_summary()
        self._set_preview_message("请先整理标准表。")

    def _validate_inputs(self) -> tuple[Path, int] | None:
        file_path = Path(self.file_var.get()).expanduser()
        if not file_path.exists():
            messagebox.showerror("文件不存在", "请先选择有效的 Excel 文件。")
            return None
        try:
            interval = int(self.interval_var.get())
        except ValueError:
            messagebox.showerror("参数错误", "总价区间请输入整数，例如 50。")
            return None
        if interval <= 0:
            messagebox.showerror("参数错误", "总价区间必须大于 0。")
            return None
        return file_path, interval

    def _confirm_overwrite(self, *paths: Path) -> bool:
        existing = [p for p in paths if p.exists()]
        if not existing:
            return True
        names = "\n".join(p.name for p in existing)
        return messagebox.askyesno("文件已存在", f"以下文件将被覆盖:\n{names}\n\n是否继续？")

    # ── Worker dispatch ──────────────────────────────────────────────

    def _run_all(self) -> None:
        if self.is_processing:
            return
        validated = self._validate_inputs()
        if validated is None:
            return
        file_path, _ = validated
        final_path = default_output_path(file_path, "整理分析后")
        if not self._confirm_overwrite(final_path):
            return
        self._save_current_settings()
        preferred_sheet = self.selected_sheet_var.get()
        if preferred_sheet == self.SHEET_PLACEHOLDER:
            preferred_sheet = ""
        self._start_worker(lambda: self._run_all_worker(*validated, preferred_sheet), "整理并分析中...")

    def _normalize_only(self) -> None:
        if self.is_processing:
            return
        validated = self._validate_inputs()
        if validated is None:
            return
        file_path, _ = validated
        output_path = default_output_path(file_path, "整理后")
        if not self._confirm_overwrite(output_path):
            return
        self._save_current_settings()
        self._start_worker(lambda: self._normalize_only_worker(file_path), "整理中...")

    def _normalize_only_worker(self, file_path: Path) -> None:
        modules = _load_heavy_modules()
        normalize_workbook = modules["normalize_workbook"]
        output_path = default_output_path(file_path, "整理后")
        converted, skipped = normalize_workbook(
            input_path=file_path,
            output_path=output_path,
            all_sheets=self.all_sheets_var.get(),
            default_house_type=None,
        )
        self._report_normalize(converted, skipped)
        self.last_output = output_path
        self.normalized_output = output_path
        self.events.put(("normalized", {
            "path": output_path,
            "sheets": [item.output_sheet for item in converted],
            "skipped": skipped,
            "message": self._build_normalize_message(output_path, converted, skipped),
        }))

    def _run_all_worker(self, file_path: Path, interval: int, preferred_sheet: str) -> None:
        modules = _load_heavy_modules()
        normalize_workbook = modules["normalize_workbook"]
        analyze_sheet = modules["analyze_sheet"]
        remove_default_normalized_output = modules["remove_default_normalized_output"]
        final_path = default_output_path(file_path, "整理分析后")
        converted, skipped = normalize_workbook(
            input_path=file_path,
            output_path=final_path,
            all_sheets=self.all_sheets_var.get(),
            default_house_type=None,
        )
        self._report_normalize(converted, skipped)
        if not converted:
            raise RuntimeError(self._build_no_match_message(skipped))

        output_sheets = [item.output_sheet for item in converted]
        target_sheet = preferred_sheet if preferred_sheet in output_sheets else converted[0].output_sheet
        summary = analyze_sheet(final_path, target_sheet, final_path, interval)
        removed_path = remove_default_normalized_output(file_path, final_path)
        self._log_from_worker(f"分析工作表: {target_sheet}")
        self._log_from_worker(
            f"分析完成: {summary['total_units']} 套，{summary['buildings']} 栋楼，{summary['unit_types']} 种户型"
        )
        if removed_path:
            self._log_from_worker(f"已清理中间文件: {removed_path}")
        self._log_from_worker(f"输出文件: {final_path}")
        self.last_output = final_path
        self.normalized_output = final_path
        self.events.put(("normalized", {
            "path": final_path,
            "sheets": [item.output_sheet for item in converted],
            "skipped": skipped,
            "message": f"整理完成: {final_path}",
        }))
        self.events.put(("done", {"message": f"分析完成: {final_path}", "summary": summary}))

    def _analyze_selected(self) -> None:
        if self.is_processing:
            return
        validated = self._validate_inputs()
        if validated is None:
            return
        _, interval = validated
        if self.normalized_output is None or not self.normalized_output.exists():
            messagebox.showinfo("请先整理", '请先点击"整理标准表"，生成可分析的数据来源。')
            return
        self._reload_analysis_sheets(show_message=False)
        target_sheet = self.selected_sheet_var.get()
        if not target_sheet or target_sheet == self.SHEET_PLACEHOLDER:
            messagebox.showinfo("暂无可分析数据", '请先整理出一个标准表。')
            return
        self._save_current_settings()
        self._start_worker(
            lambda: self._analyze_selected_worker(self.normalized_output, target_sheet, interval),
            "分析中...",
        )

    def _analyze_selected_worker(
        self,
        normalized_path: Path,
        target_sheet: str,
        interval: int,
    ) -> None:
        analyze_sheet = _load_heavy_modules()["analyze_sheet"]
        summary = analyze_sheet(normalized_path, target_sheet, normalized_path, interval)
        self._log_from_worker(f"分析工作表: {target_sheet}")
        self._log_from_worker(
            f"分析完成: {summary['total_units']} 套，{summary['buildings']} 栋楼，{summary['unit_types']} 种户型"
        )
        self.last_output = normalized_path
        self.events.put(("done", {"message": f"分析完成: {normalized_path}", "summary": summary}))

    def _report_normalize(self, converted, skipped) -> None:
        if converted:
            self._log_from_worker("已整理:")
            for item in converted:
                self._log_from_worker(
                    f"  {item.source_sheet} -> {item.output_sheet}: {item.rows} 套 ({item.parser})"
                )
        if skipped:
            self._log_from_worker("已跳过:")
            for item in skipped:
                self._log_from_worker(f"  {item.source_sheet}: {self._short_reason(item.reason)}")

    def _short_reason(self, reason: str) -> str:
        if reason == "空工作表":
            return reason
        parts = [part.strip() for part in reason.split(";") if part.strip()]
        if not parts:
            return "未匹配到支持的表格结构"
        return "；".join(parts[:2]) + ("；..." if len(parts) > 2 else "")

    def _build_no_match_message(self, skipped) -> str:
        if not skipped:
            return "没有识别到可整理的工作表。请确认文件里包含一房一价格式的明细。"

        lines = [
            "没有识别到可整理的工作表。",
            "请检查是否包含这些关键列：幢号、单元号或门牌号、室号或房号、面积、单价、总价。",
            "",
            "各表跳过原因：",
        ]
        for item in skipped[:6]:
            lines.append(f"- {item.source_sheet}: {self._short_reason(item.reason)}")
        if len(skipped) > 6:
            lines.append(f"- 另有 {len(skipped) - 6} 个表已跳过，详情见处理日志。")
        return "\n".join(lines)

    def _build_normalize_message(self, output_path: Path, converted, skipped) -> str:
        if converted:
            return f"整理完成: {output_path}"
        if skipped:
            return "没有识别到可整理的工作表，已在下方列出跳过原因。"
        return "没有识别到可整理的工作表。"

    # ── Worker lifecycle ─────────────────────────────────────────────

    def _start_worker(self, target, status: str) -> None:
        if self.is_processing:
            return
        self._set_processing_state(True)
        self.status_var.set(status)
        self.progress_label.configure(text="处理中")
        self._log(status)
        self.progress.start(15)
        thread = threading.Thread(target=self._worker_wrapper, args=(target,), daemon=True)
        thread.start()

    def _stop_progress(self) -> None:
        self.progress.stop()
        self.progress_label.configure(text="完成")
        self._set_processing_state(False)

    def _set_processing_state(self, processing: bool) -> None:
        self.is_processing = processing
        for button in self.action_buttons:
            button.set_enabled(not processing)
        if self.file_button is not None:
            self.file_button.configure(state="disabled" if processing else "normal")
        if self.refresh_sheets_button is not None:
            self.refresh_sheets_button.configure(state="disabled" if processing else "normal")
        self.sheet_combo.configure(state="disabled" if processing else "readonly")

    def _worker_wrapper(self, target) -> None:
        try:
            target()
        except Exception as exc:
            self.events.put(("error", str(exc)))

    # ── Open results ─────────────────────────────────────────────────

    def _open_last_output(self) -> None:
        if self.last_output and self.last_output.exists():
            _open_path(self.last_output)
            return
        messagebox.showinfo("暂无结果", "还没有可打开的输出文件。")

    def _open_last_folder(self) -> None:
        if self.last_output and self.last_output.exists():
            _open_path(self.last_output.parent)
            return
        messagebox.showinfo("暂无结果", "还没有可打开的输出文件夹。")

    # ── Logging ──────────────────────────────────────────────────────

    def _log_from_worker(self, message: str) -> None:
        self.events.put(("log", message))

    def _log(self, message: str) -> None:
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")

    # ── Preview (Treeview) ───────────────────────────────────────────

    def _clear_preview(self) -> None:
        self.preview_tree.delete(*self.preview_tree.get_children())
        self.preview_tree["columns"] = ()

    def _set_preview_message(self, message: str) -> None:
        self._clear_preview()
        self.preview_tree["columns"] = ("msg",)
        self.preview_tree.heading("msg", text="提示")
        self.preview_tree.column("msg", width=600, anchor="w")
        self.preview_tree.insert("", "end", values=(message,))

    def _read_preview_rows(self, path: Path, sheet_name: str, limit: int = 50) -> tuple[list[str], list[list[object]]]:
        from openpyxl import load_workbook

        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            worksheet = workbook[sheet_name]
            rows = worksheet.iter_rows(values_only=True)
            header = next(rows, None)
            if header is None:
                return [], []
            columns = [str(value) if value is not None else f"列{idx + 1}" for idx, value in enumerate(header)]
            data_rows = [list(row) for _, row in zip(range(limit), rows)]
            return columns, data_rows
        finally:
            workbook.close()

    def _find_analyzable_sheets(self, path: Path) -> list[str]:
        from openpyxl import load_workbook

        workbook = load_workbook(path, read_only=True, data_only=True)
        try:
            sheets: list[str] = []
            for sheet_name in workbook.sheetnames:
                if sheet_name in REPORT_SHEET_NAMES:
                    continue
                worksheet = workbook[sheet_name]
                first_row = next(worksheet.iter_rows(min_row=1, max_row=1, values_only=True), ())
                if _is_analyzable_header(first_row):
                    sheets.append(sheet_name)
            return sheets
        finally:
            workbook.close()

    def _apply_analysis_sheets(self, sheets: list[str], *, refresh_preview: bool) -> None:
        self.converted_sheets = sheets
        if sheets:
            self.sheet_combo.configure(values=sheets)
            current = self.selected_sheet_var.get()
            self.selected_sheet_var.set(current if current in sheets else sheets[0])
            self._set_sheet_picker_visible(True)
            if refresh_preview:
                self._refresh_preview()
        else:
            self.sheet_combo.configure(values=[self.SHEET_PLACEHOLDER])
            self.selected_sheet_var.set(self.SHEET_PLACEHOLDER)
            self._set_sheet_picker_visible(True)
            self._set_preview_message("当前结果文件里没有找到可分析的标准表。请确认已保存修改，并保留幢号、单元号、室号、面积、总价这些表头。")

    def _reload_analysis_sheets(self, *, show_message: bool) -> list[str]:
        if self.normalized_output is None or not self.normalized_output.exists():
            if show_message:
                messagebox.showinfo("暂无整理结果", "请先点击“整理标准表”，生成整理后的文件。")
            return []
        try:
            sheets = self._find_analyzable_sheets(self.normalized_output)
        except Exception as exc:
            if show_message:
                messagebox.showerror("刷新失败", f"读取整理结果失败，请确认 Excel 已保存。\n\n{exc}")
            return self.converted_sheets

        known_sheets = [sheet for sheet in self.converted_sheets if sheet in sheets]
        sheets = known_sheets + [sheet for sheet in sheets if sheet not in known_sheets]
        self._apply_analysis_sheets(sheets, refresh_preview=True)
        if show_message:
            if sheets:
                self.status_var.set(f"已刷新分析来源: {len(sheets)} 个可分析表")
            else:
                self.status_var.set("没有找到可分析的标准表")
        return sheets

    def _format_preview_value(self, value: object) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)

    def _refresh_preview(self) -> None:
        if self.normalized_output is None:
            self._set_preview_message("还没有整理结果。")
            return
        sheet_name = self.selected_sheet_var.get()
        if not sheet_name or sheet_name == self.SHEET_PLACEHOLDER:
            self._set_preview_message("请选择一个整理后的数据来源。")
            return
        try:
            columns, rows = self._read_preview_rows(self.normalized_output, sheet_name)
        except Exception as exc:
            self._set_preview_message(f"读取预览失败: {exc}")
            return

        if not columns:
            self._set_preview_message("这个整理结果表是空的。")
            return

        self._clear_preview()
        self.preview_tree["columns"] = columns
        for col in columns:
            self.preview_tree.heading(col, text=str(col))
            self.preview_tree.column(col, width=90, anchor="center", minwidth=60)

        # Widen specific columns
        wide_cols = {"面积": 80, "单价": 100, "总价": 100, "幢号": 70, "户型": 90}
        for col, w in wide_cols.items():
            if col in columns:
                self.preview_tree.column(col, width=w)

        for idx, row in enumerate(rows):
            values = [self._format_preview_value(value) for value in row[:len(columns)]]
            if len(values) < len(columns):
                values.extend([""] * (len(columns) - len(values)))
            tag = "even" if idx % 2 else "odd"
            self.preview_tree.insert("", "end", values=values, tags=(tag,))

    # ── Event loop ───────────────────────────────────────────────────

    def _handle_normalized_event(self, payload: dict) -> None:
        path = Path(payload["path"])
        sheets = list(payload["sheets"])
        skipped = payload.get("skipped", [])
        self.normalized_output = path
        self.last_output = path
        if sheets:
            self._apply_analysis_sheets(sheets, refresh_preview=True)
        else:
            self.converted_sheets = []
            self.sheet_combo.configure(values=[self.SHEET_PLACEHOLDER])
            self.selected_sheet_var.set(self.SHEET_PLACEHOLDER)
            self._set_sheet_picker_visible(False)
            self._set_preview_message(self._build_no_match_message(skipped))
        message = str(payload["message"])
        self._log(message)
        self.status_var.set(message)
        self._save_current_settings()

    def _set_sheet_picker_visible(self, visible: bool) -> None:
        if visible:
            self.sheet_picker.grid(row=0, column=1, sticky="ew")
        else:
            self.sheet_picker.grid_remove()

    def _drain_events(self) -> None:
        while True:
            try:
                kind, message = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self._log(str(message))
            elif kind == "normalized":
                self._stop_progress()
                self._handle_normalized_event(message)
            elif kind == "done":
                self._stop_progress()
                payload = message
                self._log(payload["message"])
                self.status_var.set(payload["message"])
                if "summary" in payload:
                    self._show_summary(payload["summary"])
                self._save_current_settings()
                messagebox.showinfo("完成", payload["message"])
            elif kind == "error":
                self._stop_progress()
                self._log("错误: " + str(message))
                self.status_var.set("处理失败")
                self.progress_label.configure(text="失败")
                messagebox.showerror("处理失败", str(message))
        self.after(100, self._drain_events)


def main() -> None:
    from house_price_tool.analyzer.config import setup_logging
    setup_logging()
    app = HousePriceToolApp()
    app.mainloop()


if __name__ == "__main__":
    main()
