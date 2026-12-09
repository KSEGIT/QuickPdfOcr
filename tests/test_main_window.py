"""Regression tests for the main window's OCR thread lifecycle."""

import pytest
from PySide6.QtCore import QEventLoop, QTimer

from ui.main_window import MainWindow


@pytest.fixture
def window(qapp):
    """A fresh MainWindow, torn down after each test so state from one test
    cannot leak into the next."""
    win = MainWindow()
    yield win
    win.deleteLater()


def test_repeated_ocr_runs_cleanup_and_allow_the_next_run(qapp, window, sample_pdf, monkeypatch):
    """Exercise native worker teardown repeatedly in one Qt event loop."""
    completed = 0
    runs = 300

    class FastProcessor:
        def __init__(self, languages=None):
            pass

        def process(self, path, *, output_file, progress_callback):
            progress_callback("Reading page")
            return "OCR result" if completed % 2 == 0 else ""

    monkeypatch.setattr("components.ocr_worker.PdfOcrProcessor", FastProcessor)
    loop = QEventLoop()
    failures = []

    def advance():
        nonlocal completed
        if window.ocr_thread is not None:
            return
        if not window.start_ocr_btn.isEnabled():
            failures.append("OCR controls stayed disabled")
            loop.quit()
            return
        if completed % 2 == 0:
            if window.text_area.toPlainText() != "OCR result":
                failures.append("OCR result was lost")
        elif "No text could be extracted" not in window.progress_label.text():
            failures.append("OCR error was lost")
        completed += 1
        if failures or completed == runs:
            loop.quit()
            return
        window.open_file(str(sample_pdf))
        window._start_ocr()

    poll = QTimer()
    poll.timeout.connect(advance)
    watchdog = QTimer()
    watchdog.setSingleShot(True)
    watchdog.timeout.connect(loop.quit)
    window.open_file(str(sample_pdf))
    window._start_ocr()
    poll.start(0)
    watchdog.start(10000)
    loop.exec()
    poll.stop()
    watchdog.stop()

    assert not failures
    assert completed == runs
