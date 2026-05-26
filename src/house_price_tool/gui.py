from __future__ import annotations

import json
import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any
import logging
import traceback

import sv_ttk

from house_price_tool.theme import Colors, Fonts
from house_price_tool.workbook import default_output_path


SETTINGS_PATH = Path.home() / "Library" / "Application Support" / "HousePriceTool" / "settings.json"
REPORT_SHEET_NAMES = {"所有总价区间", "总价面积分布", "详细价格表", "房价分布", "户型统计表", "核价异常"}
STANDARD_PREVIEW_COLUMNS = ("序号", "幢号", "单元号", "室号", "房屋类型", "面积", "单价", "总价", "户型")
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
    except OSError as exc:
        logging.warning("设置保存失败: %s", exc)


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

    def set_text(self, text: str) -> None:
        self._text = text
        self._redraw()

    def set_command(self, command) -> None:
        self._command = command


class _TabFrame(tk.Frame):
    """Tab frame with properly typed label and underline references."""

    def __init__(self, parent: tk.Widget, **kwargs) -> None:
        super().__init__(parent, **kwargs)
        self.tab_label: tk.Label | None = None
        self.tab_underline: tk.Frame | None = None


class HousePriceToolApp(tk.Tk):
    SHEET_PLACEHOLDER = "请先整理标准表"

    def __init__(self) -> None:
        super().__init__()
        self.title("房价整理工作台")
        self.call("tk", "appname", "房价整理工作台")
        self.geometry("1280x840")
        self.minsize(1120, 740)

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
        self.workflow_step = 1
        self.action_buttons: list[RoundedButton] = []
        self.main_action_button: RoundedButton | None = None
        self.open_excel_button: RoundedButton | None = None
        self.refresh_check_button: RoundedButton | None = None
        self.open_folder_button: RoundedButton | None = None
        self.renormalize_button: RoundedButton | None = None
        self.step_widgets: list[dict[str, tk.Label]] = []
        self.validation_labels: dict[str, tk.Label] = {}
        self.output_hint_var = tk.StringVar(value="输出会保存到项目 outputs 文件夹")
        self.action_hint_var = tk.StringVar(value="选择原始 Excel 后，先整理成标准长表。")
        self.file_button: ttk.Button | None = None
        self.refresh_sheets_button: ttk.Button | None = None
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self._analyzable_sheets_cache: dict[str, list[str]] = {}

        sv_ttk.set_theme("light")
        self._configure_styles()
        self._build_ui()
        self.after(100, self._drain_events)
        self.after_idle(self._preload_processing_modules)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind_all("<Command-o>", lambda _e: self._browse_file())
        self.bind_all("<Return>", lambda _e: self._on_enter_key())

    # ── UI construction ─────────────────────────────────────────────

    def _configure_styles(self) -> None:
        self.configure(bg=Colors.BG_PAGE)
        style = ttk.Style(self)

        style.configure("App.TFrame", background=Colors.BG_PAGE)
        style.configure("Surface.TFrame", background=Colors.BG_SURFACE)
        style.configure("Title.TLabel", background=Colors.BG_SURFACE, foreground=Colors.TEXT_PRIMARY, font=Fonts.TITLE)
        style.configure("Subtitle.TLabel", background=Colors.BG_PAGE, foreground=Colors.TEXT_MUTED, font=Fonts.SMALL)
        style.configure("Body.TLabel", background=Colors.BG_SURFACE, foreground=Colors.TEXT_PRIMARY, font=Fonts.BODY_BOLD)
        style.configure("Muted.TLabel", background=Colors.BG_SURFACE, foreground=Colors.TEXT_MUTED, font=Fonts.CAPTION)
        style.configure("Status.TLabel", background=Colors.STATUS_BG, foreground=Colors.STATUS_FG, font=Fonts.SMALL_BOLD, padding=(12, 5))
        style.configure("Section.TLabelframe", background=Colors.BG_SURFACE, borderwidth=1, relief="solid")
        style.configure("Section.TLabelframe.Label", background=Colors.BG_SURFACE, foreground=Colors.TEXT_PRIMARY, font=Fonts.BODY_BOLD)
        style.configure("Primary.TButton", font=Fonts.BODY_BOLD, padding=(18, 8))
        style.configure("Secondary.TButton", font=Fonts.SMALL, padding=(12, 7))
        style.configure("Compact.TButton", font=Fonts.SMALL, padding=(10, 6))
        style.configure("File.TButton", font=Fonts.BODY_BOLD, padding=(14, 7))
        style.configure("TEntry", font=Fonts.BODY, padding=(8, 5))
        style.configure("TCombobox", font=Fonts.BODY, padding=(8, 5))
        style.configure(
            "Treeview",
            rowheight=30,
            font=Fonts.SMALL,
            background=Colors.BG_SURFACE,
            fieldbackground=Colors.BG_SURFACE,
            borderwidth=0,
        )
        style.configure("Treeview.Heading", font=Fonts.CAPTION_BOLD, foreground=Colors.TEXT_HEADING, padding=(8, 6))

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        shell = tk.Frame(self, bg="#F7F8FA")
        shell.grid(row=0, column=0, sticky="nsew")
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(1, weight=1)

        self._build_header(shell)

        content = tk.Frame(shell, bg="#F7F8FA", padx=20, pady=12)
        content.grid(row=1, column=0, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(2, weight=1)

        work_panel = tk.Frame(
            content,
            bg="#FFFFFF",
            highlightthickness=0,
            padx=22,
            pady=18,
        )
        work_panel.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        work_panel.columnconfigure(0, weight=1)
        work_panel.columnconfigure(2, minsize=380)

        left_panel = tk.Frame(work_panel, bg="#FFFFFF")
        left_panel.grid(row=0, column=0, sticky="ew", padx=(8, 16))
        left_panel.columnconfigure(1, weight=1)

        tk.Label(left_panel, text="1. 导入文件与处理设置", bg="#FFFFFF", fg="#172033", font=("PingFang SC", 13, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 10)
        )
        ttk.Entry(left_panel, textvariable=self.file_var).grid(row=1, column=0, columnspan=2, sticky="ew", padx=(0, 12))
        self.file_button = ttk.Button(left_panel, text="选择文件", command=self._browse_file, style="File.TButton")
        self.file_button.grid(row=1, column=2, sticky="e")

        tk.Frame(left_panel, bg="#EFF3F6", height=1).grid(row=2, column=0, columnspan=3, sticky="ew", pady=12)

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

        tk.Label(
            left_panel,
            textvariable=self.output_hint_var,
            bg="#FFFFFF",
            fg="#667085",
            font=("PingFang SC", 10),
        ).grid(row=4, column=0, columnspan=3, sticky="w", pady=(10, 0))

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
        self.sheet_combo.bind("<<ComboboxSelected>>", lambda _event: self._on_sheet_selected())

        tk.Frame(work_panel, bg="#EFF3F6", width=1).grid(row=0, column=1, sticky="ns", padx=(0, 18))

        action_panel = tk.Frame(work_panel, bg="#FFFFFF")
        action_panel.grid(row=0, column=2, sticky="nsew")
        action_panel.columnconfigure(0, weight=1)
        action_panel.columnconfigure(1, weight=1)

        tk.Label(action_panel, text="下一步", bg="#FFFFFF", fg="#172033", font=("PingFang SC", 13, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        tk.Label(
            action_panel,
            textvariable=self.action_hint_var,
            bg="#FFFFFF",
            fg="#667085",
            font=("PingFang SC", 10),
            wraplength=360,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(5, 12))
        self.main_action_button = self._primary_button(action_panel, "整理标准表", self._normalize_only)
        self.main_action_button.grid(row=2, column=0, columnspan=2, sticky="ew", ipady=2, pady=(0, 12))
        self.action_buttons.append(self.main_action_button)

        self.open_excel_button = self._outline_button(action_panel, "打开 Excel 补户型", self._open_last_output)
        self.open_excel_button.grid(row=3, column=0, sticky="ew", padx=(0, 10), pady=(0, 10))
        self.action_buttons.append(self.open_excel_button)

        self.refresh_check_button = self._outline_button(action_panel, "刷新校验", self._refresh_quality)
        self.refresh_check_button.grid(row=3, column=1, sticky="ew", pady=(0, 10))
        self.action_buttons.append(self.refresh_check_button)

        self.open_folder_button = self._outline_button(action_panel, "打开文件夹", self._open_last_folder)
        self.open_folder_button.grid(row=4, column=0, sticky="ew", padx=(0, 10))
        self.action_buttons.append(self.open_folder_button)

        self.renormalize_button = self._outline_button(action_panel, "重新整理", self._normalize_only)
        self.renormalize_button.grid(row=4, column=1, sticky="ew")
        self.action_buttons.append(self.renormalize_button)

        for button in (self.open_excel_button, self.refresh_check_button, self.open_folder_button, self.renormalize_button):
            button.grid_remove()

        middle = tk.Frame(content, bg="#F7F8FA")
        middle.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        middle.columnconfigure(0, weight=3)
        middle.columnconfigure(1, weight=2)

        result_frame = tk.Frame(
            middle,
            bg="#FFFFFF",
            highlightbackground="#EDF1F4",
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        result_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        result_frame.rowconfigure(1, weight=1)
        result_frame.columnconfigure(0, weight=1)
        tk.Label(result_frame, text="2. 整理结果与识别状态", bg="#FFFFFF", fg="#172033", font=("PingFang SC", 13, "bold")).grid(
            row=0, column=0, sticky="w", pady=(0, 8)
        )
        self.recognition_tree = ttk.Treeview(
            result_frame,
            show="headings",
            height=4,
            columns=("source", "output", "parser", "status", "rows", "note"),
        )
        self.recognition_tree.grid(row=1, column=0, sticky="ew")
        for key, label, width in [
            ("source", "工作表", 96),
            ("output", "输出表", 120),
            ("parser", "识别类型", 122),
            ("status", "状态", 76),
            ("rows", "套数", 62),
            ("note", "说明", 230),
        ]:
            self.recognition_tree.heading(key, text=label)
            self.recognition_tree.column(key, width=width, anchor="w" if key == "note" else "center")

        validation_frame = tk.Frame(
            middle,
            bg="#FFFFFF",
            highlightbackground="#EDF1F4",
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        validation_frame.grid(row=0, column=1, sticky="nsew")
        validation_frame.columnconfigure(1, weight=1)
        tk.Label(validation_frame, text="3. 校验户型", bg="#FFFFFF", fg="#172033", font=("PingFang SC", 13, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 8)
        )
        self.validation_labels = {}
        for row, (key, label) in enumerate([
            ("source", "当前分析来源"),
            ("total", "总记录数"),
            ("complete", "户型完整数"),
            ("missing", "户型缺失数"),
            ("required", "必要字段"),
            ("advice", "建议操作"),
        ], start=1):
            tk.Label(validation_frame, text=label, bg="#FFFFFF", fg="#667085", font=("PingFang SC", 10)).grid(
                row=row, column=0, sticky="nw", pady=3, padx=(0, 10)
            )
            value = tk.Label(
                validation_frame,
                text="—",
                bg="#FFFFFF",
                fg="#172033",
                font=("PingFang SC", 10, "bold" if key in {"missing", "advice"} else "normal"),
                justify="left",
                wraplength=310,
            )
            value.grid(row=row, column=1, sticky="w", pady=3)
            self.validation_labels[key] = value

        workspace = tk.Frame(
            content,
            bg="#FFFFFF",
            highlightbackground="#EDF1F4",
            highlightthickness=1,
        )
        workspace.grid(row=2, column=0, sticky="nsew")
        workspace.columnconfigure(0, weight=1)
        workspace.rowconfigure(1, weight=1)

        tab_bar = tk.Frame(workspace, bg="#FFFFFF")
        tab_bar.grid(row=0, column=0, sticky="ew", padx=20, pady=(10, 0))
        self.preview_tab = self._tab_label(tab_bar, "标准表预览", True, lambda: self._show_tab("preview"))
        self.preview_tab.grid(row=0, column=0, padx=(0, 26), sticky="w")
        self.log_tab = self._tab_label(tab_bar, "查看处理日志", False, lambda: self._show_tab("log"))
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
            highlightbackground="#EDF1F4",
            highlightthickness=1,
            padx=18,
            pady=8,
        )
        status_bar.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 10))
        status_bar.columnconfigure(1, weight=1)

        tk.Label(status_bar, textvariable=self.status_var, bg="#FFFFFF", fg="#475467", font=("PingFang SC", 11)).grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(status_bar, mode="indeterminate", length=460)
        self.progress.grid(row=0, column=1, sticky="ew", padx=(24, 12))
        self.progress_label = tk.Label(status_bar, text="待处理", bg="#FFFFFF", fg="#475467", font=("PingFang SC", 11))
        self.progress_label.grid(row=0, column=2, sticky="e")
        self._update_step_state(1)
        self._update_recognition_table()
        self._set_preview_message("选择 Excel 并整理后，这里会显示标准长表预览。")
        self._update_action_state()
        self._update_validation_card()

    def _build_header(self, parent: tk.Widget) -> None:
        header = tk.Frame(
            parent,
            bg="#FFFFFF",
            height=88,
            highlightbackground="#EDF1F4",
            highlightthickness=1,
        )
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        header.columnconfigure(0, weight=1)

        title = tk.Frame(header, bg="#FFFFFF")
        title.grid(row=0, column=0, sticky="w", padx=24, pady=(12, 0))
        tk.Label(title, text="房价整理工作台", bg="#FFFFFF", fg="#172033", font=("PingFang SC", 20, "bold")).grid(row=0, column=0, sticky="w")
        tk.Label(
            title,
            text="原始 Excel → 标准长表 → 户型校验 → 分析 Sheet",
            bg="#FFFFFF",
            fg="#667085",
            font=("PingFang SC", 11),
        ).grid(row=1, column=0, sticky="w", pady=(5, 0))

        stepper = tk.Frame(header, bg="#FFFFFF")
        stepper.grid(row=0, column=1, sticky="e", padx=24, pady=(19, 0))
        steps = ["导入文件", "整理标准表", "校验户型", "生成分析表"]
        self.step_widgets = []
        for idx, label in enumerate(steps, start=1):
            dot = tk.Label(stepper, text=str(idx), bg="#EEF2F6", fg="#98A2B3", width=3, font=("PingFang SC", 10, "bold"))
            dot.grid(row=0, column=(idx - 1) * 3, padx=(0, 6))
            text = tk.Label(stepper, text=label, bg="#FFFFFF", fg="#98A2B3", font=("PingFang SC", 10))
            text.grid(row=0, column=(idx - 1) * 3 + 1, padx=(0, 12))
            self.step_widgets.append({"dot": dot, "text": text})
            if idx < len(steps):
                tk.Frame(stepper, bg="#D0D5DD", width=36, height=2).grid(row=0, column=(idx - 1) * 3 + 2, padx=(0, 12))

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

    def _on_enter_key(self) -> None:
        """Handle Enter key press – trigger the current main action."""
        if self.is_processing or self.main_action_button is None:
            return
        if self.main_action_button._enabled:
            self.main_action_button._command()

    def _show_toast(self, message: str, duration_ms: int = 4000) -> None:
        """Show a non-blocking toast notification that auto-dismisses."""
        toast = tk.Toplevel(self)
        toast.overrideredirect(True)
        toast.attributes("-topmost", True)
        toast.configure(bg=Colors.STEP_DONE_BG)
        lbl = tk.Label(
            toast,
            text=f"  ✅  {message}  ",
            bg=Colors.STEP_DONE_BG,
            fg=Colors.ACCENT,
            font=Fonts.BODY_BOLD,
            padx=20,
            pady=12,
        )
        lbl.pack()
        toast.update_idletasks()
        tw = toast.winfo_reqwidth()
        x = self.winfo_x() + (self.winfo_width() - tw) // 2
        y = self.winfo_y() + 40
        toast.geometry(f"+{x}+{y}")

        def _fade_out(alpha: float = 1.0) -> None:
            if alpha <= 0:
                toast.destroy()
                return
            toast.attributes("-alpha", alpha)
            toast.after(50, lambda: _fade_out(alpha - 0.05))

        toast.after(duration_ms, _fade_out)

    def _primary_button(self, parent: tk.Widget, text: str, command) -> RoundedButton:
        return RoundedButton(
            parent,
            text=text,
            command=command,
            fill="#2F7D7A",
            hover_fill="#276E6B",
            text_color="#FFFFFF",
            font=("PingFang SC", 12, "bold"),
            height=44,
            radius=8,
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
            hover_fill="#F7FAFA",
            text_color="#2F6F7A",
            border="#D6E0E6",
            font=("PingFang SC", 11, "bold"),
            height=40,
            radius=8,
            min_width=min_width or 168,
        )

    def _tab_label(self, parent: tk.Widget, text: str, active: bool, command) -> _TabFrame:
        tab = _TabFrame(parent, bg=Colors.BG_SURFACE, cursor="hand2")
        label = tk.Label(
            tab,
            text=text,
            bg=Colors.BG_SURFACE,
            fg=Colors.ACCENT if active else Colors.TEXT_PRIMARY,
            font=Fonts.BODY_BOLD,
            padx=6,
            pady=8,
            cursor="hand2",
        )
        label.grid(row=0, column=0)
        underline = tk.Frame(tab, bg=Colors.ACCENT if active else Colors.BG_SURFACE, height=3)
        underline.grid(row=1, column=0, sticky="ew")
        tab.tab_label = label
        tab.tab_underline = underline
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
            tab.tab_label.configure(fg=Colors.ACCENT if is_active else Colors.TEXT_PRIMARY)
            tab.tab_underline.configure(bg=Colors.ACCENT if is_active else Colors.BG_SURFACE)

    def _show_summary(self, stats: dict) -> None:
        """Reflect analysis completion in the validation card."""
        if self.validation_labels:
            self.validation_labels["advice"].configure(
                text=f"分析已完成：{stats['total_units']} 套，{stats['buildings']} 栋楼，{stats['unit_types']} 种户型"
            )
        self._update_step_state(4)
        self._update_action_state()

    def _hide_summary(self) -> None:
        self._update_validation_card()

    def _update_step_state(self, current_step: int) -> None:
        self.workflow_step = max(1, min(4, current_step))
        for idx, widgets in enumerate(self.step_widgets, start=1):
            dot = widgets["dot"]
            text = widgets["text"]
            if idx < self.workflow_step:
                dot.configure(text="✓", bg="#DDF4EF", fg="#0F766E")
                text.configure(fg="#0F766E", font=("PingFang SC", 10, "bold"))
            elif idx == self.workflow_step:
                dot.configure(text=str(idx), bg="#0F766E", fg="#FFFFFF")
                text.configure(fg="#0F766E", font=("PingFang SC", 10, "bold"))
            else:
                dot.configure(text=str(idx), bg="#EEF2F6", fg="#98A2B3")
                text.configure(fg="#98A2B3", font=("PingFang SC", 10))

    def _update_action_state(self) -> None:
        if self.main_action_button is None:
            return
        if self.is_processing:
            self.action_hint_var.set("正在处理当前文件，请等待进度完成。")
            self.main_action_button.set_enabled(False)
            return

        if self.workflow_step >= 4 and self.last_output and self.last_output.exists():
            self.main_action_button.set_text("打开结果")
            self.main_action_button.set_command(self._open_last_output)
            self.action_hint_var.set("分析表已生成，可以直接打开结果或查看输出文件夹。")
        elif self.normalized_output and self.selected_sheet_var.get() != self.SHEET_PLACEHOLDER:
            self.main_action_button.set_text("生成分析表")
            self.main_action_button.set_command(self._analyze_selected)
            self.action_hint_var.set("建议先打开 Excel 补齐户型，保存后刷新校验，再生成分析表。")
        else:
            self.main_action_button.set_text("整理标准表")
            self.main_action_button.set_command(self._normalize_only)
            self.action_hint_var.set("选择原始 Excel 后，先整理成标准长表。")

        has_normalized = bool(self.normalized_output and self.normalized_output.exists())
        has_result = bool(has_normalized and self.last_output and self.last_output.exists())
        has_file = bool(self.file_var.get().strip())
        self.main_action_button.set_enabled(has_file)
        button_states = [
            (self.open_excel_button, has_normalized),
            (self.refresh_check_button, has_normalized),
            (self.open_folder_button, has_result),
            (self.renormalize_button, has_normalized),
        ]
        for button, enabled in button_states:
            if button is not None:
                if enabled:
                    button.grid()
                else:
                    button.grid_remove()
                button.set_enabled(enabled)

    def _update_recognition_table(self, converted=None, skipped=None) -> None:
        if not hasattr(self, "recognition_tree"):
            return
        self.recognition_tree.delete(*self.recognition_tree.get_children())
        if not converted and not skipped:
            self.recognition_tree.insert("", "end", values=("等待导入", "—", "—", "未开始", "—", "整理后会显示每个工作表的识别结果"))
            return
        if converted:
            for item in converted:
                self.recognition_tree.insert(
                    "",
                    "end",
                    values=(item.source_sheet, item.output_sheet, item.parser, "已整理", item.rows, "可作为分析来源"),
                )
        if skipped:
            for item in skipped:
                self.recognition_tree.insert(
                    "",
                    "end",
                    values=(item.source_sheet, "—", "—", "已跳过", "—", self._short_reason(item.reason)),
                )

    def _quality_for_sheet(self, path: Path, sheet_name: str) -> dict[str, object]:
        columns, rows = self._read_preview_rows(path, sheet_name, limit=100000)
        required = ["幢号", "单元号", "室号", "面积", "总价"]
        col_index = {name: idx for idx, name in enumerate(columns)}
        total = len(rows)
        house_type_idx = col_index.get("户型")
        missing_house_type = 0
        complete_house_type = 0
        # Map required field names to their column indices (None if missing)
        required_indices: dict[str, int | None] = {name: col_index.get(name) for name in required}
        required_blanks: dict[str, int] = {name: 0 for name in required if required_indices[name] is not None}

        # Single pass over all rows for both house type and required field checks
        _empty = {"-", "—", "nan", "None", ""}
        for row in rows:
            # House type check
            if house_type_idx is not None:
                value = row[house_type_idx] if house_type_idx < len(row) else None
                text = "" if value is None else str(value).strip()
                if text and text not in _empty:
                    complete_house_type += 1
                else:
                    missing_house_type += 1
            # Required field blanks
            for name, idx in required_indices.items():
                if idx is None:
                    continue
                value = row[idx] if idx < len(row) else None
                if value is None or str(value).strip() == "":
                    required_blanks[name] += 1

        if house_type_idx is None:
            missing_house_type = total

        required_issues: list[str] = []
        for name in required:
            idx = required_indices[name]
            if idx is None:
                required_issues.append(f"缺少列 {name}")
            elif required_blanks.get(name, 0):
                required_issues.append(f"{name} 空 {required_blanks[name]} 条")
        return {
            "total": total,
            "complete": complete_house_type,
            "missing": missing_house_type,
            "required": required_issues,
        }

    def _update_validation_card(self) -> None:
        if not self.validation_labels:
            return
        source = self.selected_sheet_var.get()
        if self.normalized_output is None or source == self.SHEET_PLACEHOLDER:
            values = {
                "source": "—",
                "total": "—",
                "complete": "—",
                "missing": "—",
                "required": "—",
                "advice": "先导入 Excel 并整理标准表。",
            }
        else:
            try:
                quality = self._quality_for_sheet(self.normalized_output, source)
                missing = int(quality["missing"])
                required = quality["required"]
                advice = "户型完整，可以生成分析表。"
                if missing:
                    advice = "请打开 Excel 补齐户型，保存后点击刷新校验。"
                if required:
                    advice = "必要字段存在缺失，请先检查标准表。"
                values = {
                    "source": source,
                    "total": f"{quality['total']} 条",
                    "complete": f"{quality['complete']} 条",
                    "missing": f"{missing} 条",
                    "required": "正常" if not required else "；".join(required[:3]),
                    "advice": advice,
                }
            except Exception as exc:
                values = {
                    "source": source,
                    "total": "—",
                    "complete": "—",
                    "missing": "—",
                    "required": "读取失败",
                    "advice": f"请确认 Excel 已保存并关闭占用：{exc}",
                }
        for key, value in values.items():
            self.validation_labels[key].configure(text=value)

    def _on_sheet_selected(self) -> None:
        self._refresh_preview()
        self._update_validation_card()
        self._update_step_state(3)
        self._update_action_state()

    def _refresh_quality(self) -> None:
        self._reload_analysis_sheets(show_message=True)
        self._update_validation_card()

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
            self.output_hint_var.set(f"输出目录：{default_output_path(Path(path), '整理后').parent}")
            self._update_step_state(1)
            self._update_action_state()
            self._save_current_settings()

    def _reset_result_state(self) -> None:
        self._analyzable_sheets_cache.clear()
        self.progress.stop()
        self.progress_label.configure(text="待处理")
        self.last_output = None
        self.normalized_output = None
        self.converted_sheets = []
        self.selected_sheet_var.set(self.SHEET_PLACEHOLDER)
        self.sheet_combo.configure(values=[self.SHEET_PLACEHOLDER])
        self._set_sheet_picker_visible(False)
        self._update_recognition_table()
        self._hide_summary()
        self._set_preview_message("请先整理标准表。")
        self._update_step_state(1)
        self._update_action_state()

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
        self.events.put(("normalized", {
            "path": output_path,
            "sheets": [item.output_sheet for item in converted],
            "converted": converted,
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
        self.events.put(("normalized", {
            "path": final_path,
            "sheets": [item.output_sheet for item in converted],
            "converted": converted,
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
        self.events.put(("done", {"message": f"分析完成: {normalized_path}", "summary": summary, "output_path": str(normalized_path)}))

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
        self._update_action_state()
        if "整理" in status:
            self._update_step_state(2)
        elif "分析" in status:
            self._update_step_state(4)
        self.progress.start(15)
        thread = threading.Thread(target=self._worker_wrapper, args=(target,), daemon=True)
        thread.start()

    def _stop_progress(self) -> None:
        self.progress.stop()
        self.progress_label.configure(text="完成")
        self._set_processing_state(False)

    def _set_processing_state(self, processing: bool) -> None:
        self.is_processing = processing
        if self.file_button is not None:
            self.file_button.configure(state="disabled" if processing else "normal")
        if self.refresh_sheets_button is not None:
            self.refresh_sheets_button.configure(state="disabled" if processing else "normal")
        self.sheet_combo.configure(state="disabled" if processing else "readonly")
        if processing:
            for button in self.action_buttons:
                button.set_enabled(False)
        else:
            self._update_action_state()

    def _worker_wrapper(self, target) -> None:
        try:
            target()
        except Exception as exc:
            tb = traceback.format_exc()
            self.events.put(("log", f"错误详情:\n{tb}"))
            self.events.put(("error", self._format_worker_error(exc)))

    def _format_worker_error(self, exc: Exception) -> str:
        message = str(exc)
        if isinstance(exc, PermissionError) or "Operation not permitted" in message:
            file_path = self.file_var.get().strip()
            detail = f"\n\n文件：{file_path}" if file_path else ""
            return (
                "macOS 阻止了工具访问这个 Excel 文件。"
                "\n\n可以这样处理："
                "\n1. 如果文件正被 WPS/Excel 打开，先关闭后再试。"
                "\n2. 把文件放到普通文件夹后，用界面里的“选择文件”重新选择。"
                "\n3. 到 系统设置 → 隐私与安全性 → 文件和文件夹/完全磁盘访问权限，允许 Python 或 房价整理工作台 访问桌面文件。"
                f"{detail}"
            )
        return message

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
        self.preview_tree["columns"] = STANDARD_PREVIEW_COLUMNS
        for col in STANDARD_PREVIEW_COLUMNS:
            self.preview_tree.heading(col, text=col)
            self.preview_tree.column(col, width=90, anchor="center", minwidth=60)
        values = [message] + [""] * (len(STANDARD_PREVIEW_COLUMNS) - 1)
        self.preview_tree.insert("", "end", values=values)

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
        # Use mtime-based cache to avoid re-reading unchanged files
        cache_key = f"{path}:{path.stat().st_mtime_ns}" if path.exists() else ""
        if cache_key and cache_key in self._analyzable_sheets_cache:
            return list(self._analyzable_sheets_cache[cache_key])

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
            if cache_key:
                self._analyzable_sheets_cache[cache_key] = list(sheets)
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
            self._update_validation_card()
        else:
            self.sheet_combo.configure(values=[self.SHEET_PLACEHOLDER])
            self.selected_sheet_var.set(self.SHEET_PLACEHOLDER)
            self._set_sheet_picker_visible(True)
            self._set_preview_message("当前结果文件里没有找到可分析的标准表。请确认已保存修改，并保留幢号、单元号、室号、面积、总价这些表头。")
            self._update_validation_card()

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
        converted = payload.get("converted", [])
        skipped = payload.get("skipped", [])
        self.normalized_output = path
        self.last_output = path
        self._update_recognition_table(converted, skipped)
        if sheets:
            self._apply_analysis_sheets(sheets, refresh_preview=True)
            self._update_step_state(3)
            self._update_validation_card()
        else:
            self.converted_sheets = []
            self.sheet_combo.configure(values=[self.SHEET_PLACEHOLDER])
            self.selected_sheet_var.set(self.SHEET_PLACEHOLDER)
            self._set_sheet_picker_visible(False)
            self._set_preview_message(self._build_no_match_message(skipped))
            self._update_step_state(2)
        message = str(payload["message"])
        self._log(message)
        self.status_var.set(message)
        self.output_hint_var.set(f"当前结果：{path}")
        self._update_action_state()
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
                if "output_path" in payload:
                    self.last_output = Path(payload["output_path"])
                self._log(payload["message"])
                self.status_var.set(payload["message"])
                if "summary" in payload:
                    self._show_summary(payload["summary"])
                self._save_current_settings()
                self._show_toast(payload["message"])
            elif kind == "error":
                self._stop_progress()
                if self.normalized_output and self.normalized_output.exists():
                    self._update_step_state(3)
                elif self.file_var.get().strip():
                    self._update_step_state(1)
                self._log("错误: " + str(message))
                self.status_var.set("处理失败")
                self.progress_label.configure(text="失败")
                self._update_action_state()
                messagebox.showerror("处理失败", str(message))
        self.after(100, self._drain_events)


def main() -> None:
    from house_price_tool.analyzer.config import setup_logging
    setup_logging()
    app = HousePriceToolApp()
    app.mainloop()


if __name__ == "__main__":
    main()
