from pathlib import Path

from house_price_tool.workbook import (
    PROJECT_ROOT,
    base_output_stem,
    default_output_path,
    is_generated_output,
    remove_default_normalized_output,
)


def test_remove_default_normalized_output_deletes_only_sibling(tmp_path, monkeypatch):
    import house_price_tool.workbook as workbook

    monkeypatch.setattr(workbook, "OUTPUT_DIR", tmp_path)
    source = Path("/tmp/source.xlsx")
    final_path = tmp_path / "source_整理分析后.xlsx"
    normalized_path = tmp_path / "source_整理后.xlsx"
    final_path.write_text("final")
    normalized_path.write_text("normalized")

    removed = remove_default_normalized_output(source, final_path)

    assert removed == normalized_path
    assert final_path.exists()
    assert not normalized_path.exists()


def test_remove_default_normalized_output_keeps_requested_output(tmp_path, monkeypatch):
    import house_price_tool.workbook as workbook

    monkeypatch.setattr(workbook, "OUTPUT_DIR", tmp_path)
    source = Path("/tmp/source.xlsx")
    normalized_path = tmp_path / "source_整理后.xlsx"
    normalized_path.write_text("normalized")

    removed = remove_default_normalized_output(source, normalized_path)

    assert removed is None
    assert normalized_path.exists()


def test_default_output_path_uses_project_outputs(monkeypatch, tmp_path):
    import house_price_tool.workbook as workbook

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(workbook, "OUTPUT_DIR", PROJECT_ROOT / "outputs")

    output = default_output_path(Path("/tmp/source.xlsx"), "整理后")

    assert output == PROJECT_ROOT / "outputs" / "source_整理后.xlsx"


def test_default_output_path_does_not_chain_generated_suffixes(monkeypatch, tmp_path):
    import house_price_tool.workbook as workbook

    monkeypatch.setattr(workbook, "OUTPUT_DIR", tmp_path)

    assert base_output_stem(Path("source_整理后_整理后.xlsx")) == "source"
    assert default_output_path(Path("source_整理后.xlsx"), "整理后") == tmp_path / "source_整理后.xlsx"
    assert default_output_path(Path("source_整理后.xlsx"), "整理分析后") == tmp_path / "source_整理分析后.xlsx"


def test_is_generated_output_detects_tool_results():
    assert is_generated_output(Path("source_整理后.xlsx"))
    assert is_generated_output(Path("source_整理分析后_整理后.xlsx"))
    assert not is_generated_output(Path("source.xlsx"))
