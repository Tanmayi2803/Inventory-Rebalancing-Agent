"""Phase 1: loading and cleaning must never change the original CSV files."""

from __future__ import annotations

from app import config
from app.data_loader import load_and_clean
from tests.conftest import file_checksums


def test_source_csvs_are_byte_identical_after_load_and_clean():
    before = file_checksums(config.DATA_DIR)
    load_and_clean(config.DATA_DIR)
    after = file_checksums(config.DATA_DIR)
    assert before == after
