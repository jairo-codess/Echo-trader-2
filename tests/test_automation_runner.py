import src.automation_runner as runner


def test_scan_cycle_skips_when_market_closed(monkeypatch):
    monkeypatch.setattr(
        runner, "get_market_status",
        lambda: {"session": "CLOSED"},
    )
    monkeypatch.setattr(
        runner, "scan_watchlist",
        lambda market: (_ for _ in ()).throw(
            AssertionError("scanner must not run while closed")
        ),
    )

    result = runner.run_scan_cycle()

    assert result["success"] is True
    assert result["scanned"] is False
    assert result["symbols_scanned"] == 0
    assert result["orders_submitted"] is False


def test_scan_cycle_scans_during_regular_session(monkeypatch):
    monkeypatch.setattr(
        runner, "get_market_status",
        lambda: {"session": "REGULAR"},
    )
    monkeypatch.setattr(
        runner, "scan_watchlist",
        lambda market: [{"symbol": "NVDA", "decision": "NO TRADE"}],
    )
    monkeypatch.setattr(
        runner, "rank_opportunities",
        lambda results, market: {
            "all_results": results,
            "ranked": [],
            "qualified_count": 0,
            "status": "NO QUALIFIED OPPORTUNITIES",
        },
    )
    monkeypatch.setattr(runner, "log_decision", lambda **kwargs: None)
    monkeypatch.setattr(runner, "log_event", lambda *args, **kwargs: None)

    result = runner.run_scan_cycle()

    assert result["success"] is True
    assert result["scanned"] is True
    assert result["symbols_scanned"] == 1
    assert result["qualified_count"] == 0
    assert result["duration_seconds"] >= 0
    assert result["orders_submitted"] is False
    assert result["paper_only"] is True


def test_provider_reg_alias_is_normalized_before_scanning(monkeypatch):
    monkeypatch.setattr(
        runner, "get_market_status",
        lambda: {"session": "REG"},
    )
    seen = {}
    monkeypatch.setattr(
        runner, "scan_watchlist",
        lambda market: seen.update(market=market) or [],
    )
    monkeypatch.setattr(
        runner, "rank_opportunities",
        lambda results, market: {
            "all_results": [],
            "ranked": [],
            "qualified_count": 0,
            "status": "NO QUALIFIED OPPORTUNITIES",
        },
    )
    monkeypatch.setattr(runner, "log_event", lambda *args, **kwargs: None)

    result = runner.run_scan_cycle()

    assert result["scanned"] is True
    assert seen["market"]["session"] == "REGULAR"


def test_scan_cycle_fails_closed_when_market_status_unknown(monkeypatch):
    monkeypatch.setattr(
        runner, "get_market_status",
        lambda: {"session": "UNKNOWN"},
    )
    monkeypatch.setattr(
        runner, "scan_watchlist",
        lambda market: (_ for _ in ()).throw(
            AssertionError("scanner must not run on unknown status")
        ),
    )

    result = runner.run_scan_cycle()

    assert result["scanned"] is False
    assert result["orders_submitted"] is False


def test_scan_interval_defaults_to_one_minute(monkeypatch):
    monkeypatch.delenv("ECHO_SCAN_INTERVAL_SECONDS", raising=False)
    assert runner.scan_interval_seconds() == 60


def test_scan_interval_cannot_be_faster_than_one_minute(monkeypatch):
    monkeypatch.setenv("ECHO_SCAN_INTERVAL_SECONDS", "1")
    assert runner.scan_interval_seconds() == 60


def test_worker_requires_explicit_enable(monkeypatch):
    monkeypatch.delenv("ECHO_AUTO_SCAN_ENABLED", raising=False)
    try:
        runner.run_forever()
    except RuntimeError as exc:
        assert "disabled" in str(exc).lower()
    else:
        raise AssertionError("worker must remain disabled by default")

def test_scan_cycle_fails_closed_when_market_status_provider_raises(monkeypatch):
    monkeypatch.setattr(
        runner, "get_market_status",
        lambda: (_ for _ in ()).throw(RuntimeError("provider unavailable")),
    )
    monkeypatch.setattr(
        runner, "scan_watchlist",
        lambda market: (_ for _ in ()).throw(
            AssertionError("scanner must not run when status provider fails")
        ),
    )
    monkeypatch.setattr(runner, "log_event", lambda *args, **kwargs: None)

    result = runner.run_scan_cycle()

    assert result["success"] is True
    assert result["scanned"] is False
    assert result["session"] == "UNKNOWN"
    assert result["orders_submitted"] is False


def test_scan_cycle_reports_scanner_failure_without_orders(monkeypatch):
    monkeypatch.setattr(
        runner, "get_market_status",
        lambda: {"session": "REGULAR"},
    )
    monkeypatch.setattr(
        runner, "scan_watchlist",
        lambda market: (_ for _ in ()).throw(RuntimeError("data provider failed")),
    )
    monkeypatch.setattr(runner, "log_event", lambda *args, **kwargs: None)

    result = runner.run_scan_cycle()

    assert result["success"] is False
    assert result["scanned"] is False
    assert "data provider failed" in result["reason"]
    assert result["orders_submitted"] is False
    assert result["paper_only"] is True


def test_scan_interval_is_capped_at_one_hour(monkeypatch):
    monkeypatch.setenv("ECHO_SCAN_INTERVAL_SECONDS", "999999")
    assert runner.scan_interval_seconds() == 3600
