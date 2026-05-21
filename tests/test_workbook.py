from pathlib import Path

from house_price_tool.workbook import remove_default_normalized_output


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
