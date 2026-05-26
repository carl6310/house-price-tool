import pytest
from unittest.mock import patch, MagicMock
from house_price_tool.cli import build_parser, main
import sys

def test_cli_normalize_args():
    parser = build_parser()
    args = parser.parse_args(["normalize", "input.xlsx", "-o", "out.xlsx"])
    assert args.command == "normalize"
    assert args.file == "input.xlsx"
    assert args.output == "out.xlsx"

def test_cli_analyze_args():
    parser = build_parser()
    args = parser.parse_args(["analyze", "input.xlsx", "-s", "sheet1"])
    assert args.command == "analyze"
    assert args.file == "input.xlsx"
    assert args.sheet == "sheet1"

@patch("house_price_tool.cli._check_input_file")
@patch("house_price_tool.cli.normalize_workbook")
def test_cmd_normalize_execution(mock_normalize, mock_check):
    mock_check.return_value = MagicMock()
    mock_item = MagicMock()
    mock_item.source_sheet = "s"
    mock_item.output_sheet = "o"
    mock_item.rows = 10
    mock_item.parser = "p"
    mock_normalize.return_value = ([mock_item], [])

    with patch.object(sys, "argv", ["house-price-tool", "normalize", "input.xlsx"]):
        main()

    mock_normalize.assert_called_once()

@patch("house_price_tool.cli._check_input_file")
@patch("house_price_tool.cli.analyze_sheet")
def test_cmd_analyze_execution(mock_analyze, mock_check):
    mock_check.return_value = MagicMock()
    mock_analyze.return_value = {'total_units': 10, 'buildings': 1, 'unit_types': 1}

    with patch.object(sys, "argv", ["house-price-tool", "analyze", "input.xlsx", "-s", "Sheet1"]):
        main()

    mock_analyze.assert_called_once()

@patch("house_price_tool.cli._check_input_file")
@patch("house_price_tool.cli.normalize_workbook")
@patch("house_price_tool.cli.analyze_sheet")
def test_cmd_run_execution(mock_analyze, mock_normalize, mock_check):
    mock_check.return_value = MagicMock()

    mock_item = MagicMock()
    mock_item.output_sheet = "normalized_sheet"
    mock_normalize.return_value = ([mock_item], [])

    mock_analyze.return_value = {'total_units': 10, 'buildings': 1, 'unit_types': 1}

    with patch.object(sys, "argv", ["house-price-tool", "run", "input.xlsx"]):
        main()

    mock_normalize.assert_called_once()
    mock_analyze.assert_called_once()

@patch("house_price_tool.cli._check_input_file")
@patch("house_price_tool.cli.normalize_workbook")
def test_cmd_normalize_error(mock_normalize, mock_check):
    mock_check.return_value = MagicMock()
    mock_normalize.side_effect = Exception("Test error")

    with patch.object(sys, "argv", ["house-price-tool", "normalize", "input.xlsx"]):
        with pytest.raises(SystemExit) as e:
            main()
        assert e.value.code == 1
