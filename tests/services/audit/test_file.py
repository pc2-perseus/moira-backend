import logging

from moira.services.audit.file import FileAuditLog


def test_file_contains_only_audit_lines(tmp_path):
    path = tmp_path / "logs" / "audit.log"
    audit_log = FileAuditLog(path=path)
    try:
        logging.getLogger().error("root noise")
        logging.getLogger("uvicorn.error").error("server noise")
        audit_log.write(["first", "second"])
    finally:
        audit_log.close()

    assert path.read_text().splitlines() == ["first", "second"]


def test_audit_lines_do_not_propagate(tmp_path, caplog):
    audit_log = FileAuditLog(path=tmp_path / "audit.log")
    try:
        with caplog.at_level(logging.INFO):
            audit_log.write(["line"])
    finally:
        audit_log.close()

    assert caplog.records == []
