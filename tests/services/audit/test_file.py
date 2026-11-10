import logging

import pytest

from moira.services.audit.file import FileAuditLog


def test_file_contains_only_audit_lines(tmp_path):
    path = tmp_path / "logs" / "audit.log"
    with FileAuditLog(path=path) as audit_log:
        stream = audit_log._handler.stream
        logging.getLogger().error("root noise")
        logging.getLogger("uvicorn.error").error("server noise")
        audit_log.write(["first", "second"])

    assert path.read_text().splitlines() == ["first", "second"]
    assert stream.closed
    assert audit_log._handler not in audit_log._logger.handlers


def test_audit_lines_do_not_propagate(tmp_path, caplog):
    with (
        FileAuditLog(path=tmp_path / "audit.log") as audit_log,
        caplog.at_level(logging.INFO),
    ):
        audit_log.write(["line"])

    assert caplog.records == []


def test_context_closes_handler_on_error(tmp_path):
    path = tmp_path / "audit.log"
    with (
        pytest.raises(RuntimeError, match="operation failed"),
        FileAuditLog(path=path) as audit_log,
    ):
        stream = audit_log._handler.stream
        audit_log.write(["before failure"])
        raise RuntimeError("operation failed")

    assert stream.closed
    assert audit_log._handler not in audit_log._logger.handlers
    assert path.read_text().splitlines() == ["before failure"]


def test_resource_shutdown_closes_handler(container):
    audit_log = container.audit_log()
    stream = audit_log._handler.stream

    container.audit_log.shutdown()

    assert stream.closed
    assert audit_log._handler not in audit_log._logger.handlers
    assert not container.audit_log.initialized
