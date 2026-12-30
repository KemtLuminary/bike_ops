from bikeops.cli import main


def test_cli_demo_runs_and_writes_outputs(tmp_path):
    assert main(["--demo", "--out", str(tmp_path), "--month", "6"]) == 0
    assert len(list(tmp_path.glob("*.png"))) >= 4
    assert "CROSS-CHECK" in (tmp_path / "summary.txt").read_text()


def test_cli_bad_inputs_return_error_code(tmp_path, capsys):
    assert main([]) == 2
    assert main(["--data-dir", str(tmp_path)]) == 2          # files missing
    assert main(["--demo", "--out", str(tmp_path), "--month", "13"]) == 2
