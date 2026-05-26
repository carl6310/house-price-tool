from __future__ import annotations

import logging
from dataclasses import dataclass, field

logger = logging.getLogger("house_price_tool")

# --- Constants ---
COLS_PER_ROOM = 6


def setup_logging() -> None:
    """Configure logging. Call once from CLI/GUI entry point.

    Idempotent: skips handler creation if the logger already has handlers,
    and only renames level names on the first call.
    """
    # Avoid overwriting global logging level names on repeated calls
    if not getattr(setup_logging, "_level_names_set", False):
        logging.addLevelName(logging.INFO, "信息")
        logging.addLevelName(logging.WARNING, "警告")
        logging.addLevelName(logging.ERROR, "错误")
        setup_logging._level_names_set = True

    # Avoid duplicate handlers when called multiple times
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)


@dataclass
class AppConfig:
    output_sheets: dict[str, str] = field(default_factory=lambda: {
        "all_price_ranges": "所有总价区间",
        "price_area_dist": "总价面积分布",
        "price_detail": "详细价格表",
        "price_distribution": "房价分布",
        "unit_type_stats": "户型统计表",
        "price_check": "核价异常",
    })
    column_names: list[str] = field(default_factory=lambda: [
        "单元号",
        "室号",
        "总价",
        "面积",
        "幢号",
        "户型",
    ])
    style_name: str = "ReportStyle"
