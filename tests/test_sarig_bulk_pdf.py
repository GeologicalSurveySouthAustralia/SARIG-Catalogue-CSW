import io
import json
import os
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock, patch

from requests.exceptions import ChunkedEncodingError

import sarig_bulk_pdf


RESOURCE_ID = "8a9619f9-18ad-4015-9c67-0918c1b28ed9"
URL = "https://example.invalid/report.pdf"
ORIGINAL = b"%PDF-1.4\noriginal file"
UPDATED = b"%PDF-1.4\nupdated file"


def session_for(*chunks, content_type="application/octet-stream", status=200):
    def iter_content(chunk_size):
        for chunk in chunks:
            if isinstance(chunk, Exception):
                raise chunk
            yield chunk

    session = MagicMock()
    session.__enter__.return_value = session
    response = session.get.return_value.__enter__.return_value
    response.headers = {"Content-Type": content_type}
    response.status_code = status
    response.iter_content.side_effect = iter_content
    return session


class PdfDownloadTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name)
        self.pdf = self.output / f"{RESOURCE_ID}.pdf"
        self.pdf.write_bytes(ORIGINAL)

    def assert_saved_pdf(self, expected):
        self.assertEqual(self.pdf.read_bytes(), expected)
        self.assertEqual(list(self.output.iterdir()), [self.pdf])

    def test_http_200_html_preserves_existing_pdf(self):
        session = session_for(b"<html>Service unavailable</html>", content_type="text/html; charset=UTF-8")
        with self.assertRaisesRegex(ValueError, "HTML response"):
            sarig_bulk_pdf.download_pdf(session, URL, self.pdf)
        self.assert_saved_pdf(ORIGINAL)

    def test_missing_pdf_signature_preserves_existing_pdf(self):
        session = session_for(b'{"error": "Service unavailable"}')
        with self.assertRaisesRegex(ValueError, "PDF signature"):
            sarig_bulk_pdf.download_pdf(session, URL, self.pdf)
        self.assert_saved_pdf(ORIGINAL)

    def test_interrupted_stream_preserves_existing_pdf(self):
        session = session_for(UPDATED + b"0" * 1024, ChunkedEncodingError("Download interrupted"))
        with self.assertRaises(ChunkedEncodingError):
            sarig_bulk_pdf.download_pdf(session, URL, self.pdf)
        self.assert_saved_pdf(ORIGINAL)

    def test_partial_http_response_preserves_existing_pdf(self):
        session = session_for(UPDATED, status=206)
        with self.assertRaisesRegex(ValueError, "HTTP 206"):
            sarig_bulk_pdf.download_pdf(session, URL, self.pdf)
        self.assert_saved_pdf(ORIGINAL)

    def test_signature_split_across_chunks_replaces_existing_pdf(self):
        session = session_for(UPDATED[:4], UPDATED[4:])
        sarig_bulk_pdf.download_pdf(session, URL, self.pdf)
        self.assert_saved_pdf(UPDATED)

    def test_notebook_rejects_html_from_resource_url(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "Search and Download CSW Data Example.ipynb"
        notebook = json.loads(path.read_text(encoding="utf-8"))
        download_cell = next(
            "".join(cell["source"]) for cell in notebook["cells"]
            if cell["cell_type"] == "code" and "package_show" in "".join(cell["source"])
        )
        session = session_for(b"<html>Service unavailable</html>", content_type="text/html")
        package_response = MagicMock()
        package_response.json.return_value = {
            "success": True,
            "result": {"resources": [{"id": RESOURCE_ID, "url": URL}]},
        }
        session.get.side_effect = [package_response, session.get.return_value]

        working_directory = Path.cwd()
        os.chdir(self.output)
        try:
            with patch.object(sarig_bulk_pdf.requests, "Session", return_value=session):
                with self.assertRaisesRegex(ValueError, "HTML response"):
                    exec(compile(download_cell, str(path), "exec"), {})
        finally:
            os.chdir(working_directory)
        self.assertFalse((self.output / "download" / "RB7900133.pdf").exists())

    def run_cli(self, session, *flags):
        resource = {"id": RESOURCE_ID, "url": URL}
        match = ({"name": "groundwater-report"}, resource, RESOURCE_ID)
        with ExitStack() as stack:
            stack.enter_context(patch.object(sarig_bulk_pdf.requests, "Session", return_value=session))
            stack.enter_context(patch.object(sarig_bulk_pdf, "pdf_resources", return_value=iter([match, match])))
            output = stack.enter_context(redirect_stdout(io.StringIO()))
            errors = stack.enter_context(redirect_stderr(io.StringIO()))
            status = sarig_bulk_pdf.main(["groundwater", "--out", str(self.output), *flags])
        return status, output.getvalue(), errors.getvalue()

    def test_default_run_skips_existing_resource(self):
        session = session_for(UPDATED)
        status, output, _ = self.run_cli(session)
        self.assertEqual(status, 0)
        self.assertIn("Downloaded: 0. Failed: 0.", output)
        session.get.assert_not_called()
        self.assert_saved_pdf(ORIGINAL)

    def test_refresh_dry_run_lists_existing_resource_without_fetching_it(self):
        session = session_for(UPDATED)
        status, output, _ = self.run_cli(session, "--refresh", "--dry-run")
        self.assertEqual(status, 0)
        self.assertIn("PDFs listed for download or refresh: 1", output)
        session.get.assert_not_called()
        self.assert_saved_pdf(ORIGINAL)

    def test_refresh_replaces_existing_resource_once(self):
        session = session_for(UPDATED)
        status, output, _ = self.run_cli(session, "--refresh")
        self.assertEqual(status, 0)
        self.assertIn("Downloaded: 1. Failed: 0.", output)
        session.get.assert_called_once()
        self.assert_saved_pdf(UPDATED)

    def test_refresh_failure_reports_error_and_preserves_existing_pdf(self):
        session = session_for(b"<html>Service unavailable</html>", content_type="text/html")
        status, output, errors = self.run_cli(session, "--refresh")
        self.assertEqual(status, 1)
        self.assertIn("Downloaded: 0. Failed: 1.", output)
        self.assertIn("HTML response", errors)
        self.assert_saved_pdf(ORIGINAL)
