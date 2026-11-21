"""SCRUM-113: orquestador del ETL con etapas simuladas (sin red ni base de datos)."""

import json

import pytest

from pipeline import etl


class FakeConn:
    enabled = True


class Disabled:
    enabled = False


@pytest.fixture(autouse=True)
def fake_registry(monkeypatch):
    reg = {"UPV": FakeConn, "UV": FakeConn, "UCLM": FakeConn, "DIALNETCRIS": Disabled}
    monkeypatch.setattr("connectors.base.registry", lambda: reg)
    monkeypatch.delenv("ETL_DISABLED_CONNECTORS", raising=False)


def _args(*argv):
    return etl.parse_args(["--date", "2026-11-23", "--database-url", "postgresql://u:secret@h/db", *argv])


def _runner(fail=lambda cmd: False):
    calls = []

    def run(cmd):
        calls.append(cmd)
        return (1, "boom") if fail(cmd) else (0, "")

    return run, calls


def test_connectors_respect_blocked_disabled_and_config(monkeypatch):
    monkeypatch.setenv("ETL_DISABLED_CONNECTORS", "uv")
    enabled, excluded = etl.enabled_connectors()
    assert enabled == ["UPV"]
    assert set(excluded) == {"UCLM", "DIALNETCRIS", "UV"}


def test_all_stages_ok(tmp_path):
    runner, calls = _runner()
    code, summary = etl.run(_args(), runner, tmp_path)
    assert code == 0
    names = [s["name"] for s in summary["stages"]]
    assert names == etl.STAGE_NAMES
    scraped = [c[c.index("--only") + 1] for c in calls if "pipeline.scrape" in c]
    assert scraped == ["UPV", "UV"]  # UCLM bloqueado, Dialnet enabled=False
    saved = json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))
    assert saved["counts"]["ok"] >= 8
    assert "secret" not in json.dumps(saved)
    assert not (tmp_path / "etl.lock").exists()


def test_only_and_skip(tmp_path):
    runner, calls = _runner()
    _, summary = etl.run(_args("--only", "opportunities"), runner, tmp_path)
    assert [s["name"] for s in summary["stages"]] == ["opportunities"]
    assert len(calls) == 3
    _, summary = etl.run(_args("--skip", "scrape", "affinity"), runner, tmp_path)
    assert "scrape" not in [s["name"] for s in summary["stages"]]


def test_failing_source_continues_and_noncritical_exit_zero(tmp_path):
    runner, calls = _runner(lambda cmd: "UPV" in cmd or "pipeline.opportunities.aei" in cmd)
    code, summary = etl.run(_args(), runner, tmp_path)
    by = {s["name"]: s for s in summary["stages"]}
    assert by["scrape"]["status"] == "partial"
    assert by["opportunities"]["status"] == "partial"
    assert any("pipeline.opportunities.bdns" in c for c in calls)  # siguió con BDNS
    assert by["cordis"]["status"] == "ok"
    assert code == 0


def test_critical_failure_sets_exit_code(tmp_path):
    runner, _ = _runner(lambda cmd: "pipeline.load" in cmd)
    code, summary = etl.run(_args(), runner, tmp_path)
    assert code == 1
    assert summary["critical_failed"] == ["load"]
    assert summary["stages"][-1]["name"] == "affinity"  # las demás etapas se ejecutaron


def test_runner_exception_is_recorded(tmp_path):
    def runner(cmd):
        raise OSError("no such file")

    code, summary = etl.run(_args("--only", "quality"), runner, tmp_path)
    assert summary["stages"][0]["status"] == "failed"
    assert "no such file" in summary["stages"][0]["errors"][0]
    assert code == 0


def test_db_stages_skipped_without_database_url(tmp_path):
    runner, _ = _runner()
    args = etl.parse_args(["--only", "load", "opportunities"])
    args.database_url = None
    code, summary = etl.run(args, runner, tmp_path)
    assert {s["status"] for s in summary["stages"]} == {"skipped"}


def test_lock_prevents_overlap(tmp_path):
    runner, _ = _runner()
    with etl.RunLock(tmp_path / "etl.lock"), pytest.raises(etl.LockError):
        etl.run(_args("--only", "quality"), runner, tmp_path)
