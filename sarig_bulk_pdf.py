"""Download public PDF resources from a SARIG Catalogue search."""

import argparse
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


SEARCH_URL = "https://catalog.sarig.sa.gov.au/api/3/action/package_search"
PAGE_SIZE = 50
RETRYABLE = (429, 500, 502, 503, 504)


def search_datasets(session, query, filter_query):
    params = {"q": query, "rows": PAGE_SIZE, "start": 0, "sort": "score desc, id asc"}
    if filter_query:
        params["fq"] = filter_query

    while True:
        response = session.get(SEARCH_URL, params=params, timeout=(5, 30))
        response.raise_for_status()
        payload = response.json()
        if not payload["success"]:
            raise RuntimeError(f"CKAN search failed: {payload.get('error')}")

        result = payload["result"]
        datasets = result["results"]
        if not datasets:
            return

        yield from datasets

        params["start"] += len(datasets)
        if params["start"] >= result["count"]:
            return


def pdf_resources(session, query, filter_query):
    for dataset in search_datasets(session, query, filter_query):
        for resource in dataset.get("resources", []):
            resource_id = resource.get("id", "")
            url = urlsplit(resource.get("url") or "")
            is_pdf = (
                (resource.get("format") or "").strip().lower() in {"pdf", "application/pdf"}
                or (resource.get("mimetype") or "").split(";")[0].strip().lower() == "application/pdf"
                or url.path.lower().endswith(".pdf")
            )
            if is_pdf and url.scheme in {"http", "https"} and re.fullmatch(r"[\da-fA-F-]{36}", resource_id):
                yield dataset, resource, resource_id.lower()


def download_pdf(session, url, destination):
    """Check the PDF signature and replace the destination after a complete download."""
    partial = None
    try:
        with session.get(url, stream=True, timeout=(5, 60)) as response:
            response.raise_for_status()
            if response.status_code != 200:
                raise ValueError(f"Expected a full response, got HTTP {response.status_code}")

            content_type = response.headers.get("Content-Type", "").partition(";")[0].strip().lower()
            if content_type in {"text/html", "application/xhtml+xml"}:
                raise ValueError("Expected a PDF but received an HTML response")

            chunks = response.iter_content(chunk_size=64 * 1024)
            beginning = bytearray()
            for chunk in chunks:
                beginning.extend(chunk)
                if len(beginning) >= 1024:
                    break
            if b"%PDF-" not in beginning[:1024]:
                raise ValueError("The response does not have a PDF signature")

            with NamedTemporaryFile(dir=destination.parent, suffix=".part", delete=False) as file:
                partial = Path(file.name)
                file.write(beginning)
                for chunk in chunks:
                    file.write(chunk)

        partial.replace(destination)
    finally:
        if partial is not None:
            partial.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="CKAN search query, for example groundwater")
    parser.add_argument("--fq", help="Optional CKAN filter query")
    parser.add_argument("--out", type=Path, default=Path("sarig_pdfs"))
    parser.add_argument("--limit", type=int, default=20, help="Maximum PDFs to list or attempt")
    parser.add_argument("--dry-run", action="store_true", help="List selected PDFs without downloading")
    parser.add_argument("--refresh", action="store_true", help="Download selected PDFs even if files exist")
    args = parser.parse_args(argv)
    if args.limit < 1:
        parser.error("--limit must be at least 1")

    if not args.dry_run:
        args.out.mkdir(parents=True, exist_ok=True)

    retry = Retry(total=3, backoff_factor=1, status_forcelist=RETRYABLE, allowed_methods={"GET"})
    seen = set()
    selected = downloaded = failed = 0

    with requests.Session() as session:
        session.headers["User-Agent"] = "SARIG-CKAN-Example/1.0"
        session.mount("https://", HTTPAdapter(max_retries=retry))
        session.mount("http://", HTTPAdapter(max_retries=retry))

        for dataset, resource, resource_id in pdf_resources(session, args.query, args.fq):
            target = args.out / f"{resource_id}.pdf"
            if resource_id in seen or (not args.refresh and target.is_file()):
                continue

            seen.add(resource_id)
            selected += 1
            title = resource.get("name") or dataset.get("title", "")
            print(f"{dataset['name']} | {title} | {target.name}", flush=True)
            if not args.dry_run:
                try:
                    download_pdf(session, resource["url"], target)
                except (OSError, ValueError, requests.RequestException) as error:
                    failed += 1
                    print(f"  Failed: {error}", file=sys.stderr, flush=True)
                else:
                    downloaded += 1

            if selected == args.limit:
                break

    if args.dry_run:
        label = "PDFs listed for download or refresh" if args.refresh else "Pending PDFs listed"
        print(f"{label}: {selected}")
    else:
        print(f"Downloaded: {downloaded}. Failed: {failed}.")
    return int(failed > 0)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (requests.RequestException, OSError, RuntimeError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        raise SystemExit(1)
