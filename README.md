# 房价整理工作台

这个目录是新的干净主线项目。旧项目继续保留，这里只迁移可复用的整理和分析逻辑。

## 目标

把各种奇怪的一房一价 Excel 先整理成统一标准表，再交给分析模块生成报表。

```text
原始 Excel
  -> normalize: 奇怪格式转标准长表
  -> analyze: 标准长表生成分析 Sheet
```

## 标准字段

标准表字段固定为：

```text
序号、幢号、单元号、室号、房屋类型、面积、单价、总价、户型
```

如果原始表里叫 `门牌号`，整理时会写入标准表的 `单元号`。

## 当前支持格式

- 楼层矩阵表：多个门牌横向排列，表头包含 `层次(实际) / 室号 / 建筑面积 / 单价 / 总价`
- 实际楼层矩阵表：楼幢可能写成 `3#`，左侧为 `实际楼层`，横向重复 `室号 / 建筑面积 / 单价 / 总价`
- 楼层横向房号表：表头包含 `楼层`，横向重复 `房号 / 面积 / 单价 / 总价`，也支持省略 `房号` 表头和同 sheet 多楼幢区块
- 横向叠墅表：按 `上叠 / 下叠` 分块，行里包含 `房号 / 建面 / 单价 / 总价`
- 竖向明细块表：表头包含 `房号 / 户型 / 室号或实际楼层 / 预测面积 / 单价 / 总价`
- 已经是标准长表的 sheet

## 使用

### 图形界面

本机可直接打开项目文件夹，双击 `房价整理工作台.app`，选择 Excel 后点击 `整理标准表`。

如果 `.app` 无法启动，可临时双击 `启动房价工具.command` 作为备用入口；`.command` 会额外打开一个终端窗口。

日常建议：

1. 先点 `整理标准表`
2. 在 `分析来源` 里确认/选择要分析的标准表
3. 打开整理后的 Excel，编辑 `户型` 并保存
4. 回到工具点 `生成分析表`

输出规则：

- `整理标准表` 会生成一个 `原文件名_整理后.xlsx`。
- `生成分析表` 会把分析结果继续写入这个整理文件，不再额外生成第二个文件。
- 命令行 `run` 仍可一步生成 `原文件名_整理分析后.xlsx`，但图形界面默认按“先整理、改户型、再分析”的流程走。

重建 Mac 启动器：

```bash
cd /Users/gtjunshi/Desktop/house-price-tool
python3 scripts/build_mac_app.py
```

说明：Git 仓库不提交本地生成的 `.app`、`build/` 和 `outputs/`。clone 到新机器后需要先按上面的命令重建 `.app`。

也可以从命令行打开：

```bash
cd /Users/gtjunshi/Desktop/house-price-tool
PYTHONPATH=src python3 -m house_price_tool.gui
```

### 命令行

整理全部可识别 sheet：

```bash
cd /Users/gtjunshi/Desktop/house-price-tool
PYTHONPATH=src python3 -m house_price_tool normalize /path/input.xlsx --all
```

分析标准表：

```bash
PYTHONPATH=src python3 -m house_price_tool analyze /path/normalized.xlsx -s Sheet1_整理后 -i 50
```

一步完成：

```bash
PYTHONPATH=src python3 -m house_price_tool run /path/input.xlsx --all -i 50
```

`run` 默认只输出一个 `原文件名_整理分析后.xlsx`。如果需要保留单独的整理阶段文件，再显式传 `--normalized-output`。

命令行默认输出统一放在项目目录的 `outputs/` 里，避免散落在微信下载目录或桌面。
双击 `.app` 启动时，输出放在 `~/Library/Application Support/HousePriceTool/outputs/`，可直接用界面里的 `打开结果` 或 `打开文件夹` 查看。

## 设计原则

- normalizer 负责识别各种原始表
- analyzer 只处理标准长表
- 新格式只新增 parser，不改分析流程
