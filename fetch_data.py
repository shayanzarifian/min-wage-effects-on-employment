"""Fetch and verify the authors' Harvard Dataverse replication archive."""

import hashlib
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import time_ns
from urllib.error import URLError
from urllib.request import Request, urlopen

ARCHIVE = Path(__file__).resolve().parent / "data" / "raw" / "minwage_dubeRESTATv2.zip"
URL = "https://dataverse.harvard.edu/api/access/datafile/2304888"
SHA256 = "8c02c15bf1ac880ce678a52e5a99b1d5f4887a2edfad840d5f6cdab81e146303"


def verify(path):
    checksum = hashlib.sha256()
    with path.open("rb") as archive:
        for block in iter(lambda: archive.read(1024 * 1024), b""):
            checksum.update(block)
    if checksum.hexdigest() != SHA256:
        raise ValueError(f"SHA-256 mismatch for {path.name}")


def main():
    if ARCHIVE.is_file():
        try:
            verify(ARCHIVE)
        except ValueError as error:
            raise SystemExit(f"{error}. Move the file aside and rerun the download.") from error
        print(f"Verified existing archive: {ARCHIVE}")
        return

    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading the authors' replication archive to {ARCHIVE}", flush=True)
    # Ask Dataverse for a fresh signed redirect instead of using a cached one.
    request = Request(f"{URL}?download={time_ns()}",
                      headers={"User-Agent": "min-wage-replication/1.0"})
    with NamedTemporaryFile(dir=ARCHIVE.parent, suffix=".part", delete=False) as download:
        temporary = Path(download.name)
        try:
            with download, urlopen(request, timeout=60) as response:
                shutil.copyfileobj(response, download)
            verify(temporary)
            temporary.replace(ARCHIVE)
        except (URLError, OSError, ValueError) as error:
            raise SystemExit(f"Could not fetch or verify the Dataverse archive: {error}") from error
        finally:
            temporary.unlink(missing_ok=True)
    print("Archive downloaded and verified.")


if __name__ == "__main__":
    main()
