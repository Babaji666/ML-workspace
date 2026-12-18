"""Exact-byte snapshots, CSV validation, and explicit workspace initialization."""

import csv
import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from ml_workspace.errors import IntegrityFailure, InvalidInput, NotFound

MAX_UPLOAD_BYTES = 100 * 1024 * 1024


@dataclass(frozen=True)
class Workspace:
    root: Path

    @classmethod
    def initialize(cls, root: Path) -> "Workspace":
        root = root.resolve()
        root.mkdir(parents=True, exist_ok=True)
        config = root / "workspace.json"
        try:
            with config.open("x", encoding="utf-8") as handle:
                json.dump({"schema_version": 1}, handle)
        except FileExistsError:
            pass
        workspace = cls.open(root)
        workspace.blobs.mkdir(exist_ok=True)
        return workspace

    @classmethod
    def open(cls, root: Path) -> "Workspace":
        root = root.resolve()
        try:
            config = json.loads((root / "workspace.json").read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise NotFound("Workspace is missing. Run 'mlw init' first.") from error
        except (ValueError, OSError) as error:
            raise InvalidInput("Cannot read workspace configuration.") from error
        if not isinstance(config, dict) or config.get("schema_version") != 1:
            raise InvalidInput("Unsupported workspace configuration version.")
        return cls(root)

    @property
    def blobs(self) -> Path:
        return self.root / "blobs"

    @property
    def database(self) -> Path:
        return self.root / "metadata.sqlite3"


class MissingBlob(IntegrityFailure):
    pass


class DamagedBlob(IntegrityFailure):
    pass


class BlobStore:
    def __init__(self, workspace: Workspace):
        self.root = workspace.blobs

    def path(self, digest: str) -> Path:
        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise InvalidInput("Invalid SHA-256 digest.")
        return self.root / digest[:2] / digest

    def put(self, source: BinaryIO, *, require_csv: bool = False) -> tuple[str, int]:
        """Publish complete bytes without replacing an existing content address."""
        digest = hashlib.sha256()
        size = 0
        descriptor, name = tempfile.mkstemp(prefix="upload-", dir=self.root)
        temporary = Path(name)
        try:
            with os.fdopen(descriptor, "wb") as target:
                while chunk := source.read(1024 * 1024):
                    size += len(chunk)
                    if size > MAX_UPLOAD_BYTES:
                        raise InvalidInput("File exceeds the 100 MiB import limit.")
                    target.write(chunk)
                    digest.update(chunk)
                target.flush()
                os.fsync(target.fileno())
            if require_csv:
                self._validate_csv(temporary)
            fingerprint = digest.hexdigest()
            destination = self.path(fingerprint)
            destination.parent.mkdir(exist_ok=True)
            try:
                # A hard link publishes the complete file atomically and never overwrites.
                os.link(temporary, destination)
            except FileExistsError:
                self.verify(fingerprint)
            return fingerprint, size
        finally:
            temporary.unlink(missing_ok=True)

    def read_verified(self, digest: str, size: int) -> bytes:
        """Hash the exact bytes returned for a size-limited scientific record."""
        if not 0 <= size <= 1024 * 1024:
            raise InvalidInput("Invalid scientific record size.")
        try:
            with self.path(digest).open("rb") as handle:
                payload = handle.read(size + 1)
        except FileNotFoundError as error:
            raise MissingBlob(f"Stored content is missing for {digest}.") from error
        if len(payload) != size or hashlib.sha256(payload).hexdigest() != digest:
            raise DamagedBlob(f"Stored content failed its integrity check for {digest}.")
        return payload

    def verify(self, digest: str) -> None:
        try:
            with self.path(digest).open("rb") as handle:
                actual = hashlib.file_digest(handle, "sha256").hexdigest()
        except FileNotFoundError as error:
            raise MissingBlob(f"Stored content is missing for {digest}.") from error
        if actual != digest:
            raise DamagedBlob(f"Stored content failed its integrity check for {digest}.")

    def inventory(self) -> tuple[set[str], list[str]]:
        """Enumerate published content and staged uploads without opening upload files."""
        published = set()
        uploads = []
        try:
            entries = list(self.root.iterdir())
        except FileNotFoundError:
            return published, uploads
        for entry in entries:
            if entry.name.startswith("upload-") and entry.is_file():
                uploads.append(entry.relative_to(self.root.parent).as_posix())
            elif entry.is_dir() and not entry.is_symlink():
                published.update(path.name for path in entry.iterdir() if path.is_file())
        return published, sorted(uploads)

    @staticmethod
    def _validate_csv(temporary: Path) -> None:
        """The first slice supports UTF-8, a header, and comma-separated records."""
        try:
            with temporary.open(encoding="utf-8-sig", newline="") as handle:
                reader = csv.reader(handle, strict=True)
                header = next(reader, None)
                if not header or any(not column.strip() for column in header):
                    raise InvalidInput("CSV must have a non-empty header for each column.")
                if len(set(header)) != len(header):
                    raise InvalidInput("CSV column names must be unique.")
                rows = 0
                for row in reader:
                    if len(row) != len(header):
                        raise InvalidInput(
                            f"CSV record {reader.line_num} has the wrong column count."
                        )
                    rows += 1
                if not rows:
                    raise InvalidInput("CSV must contain at least one data row.")
        except (UnicodeError, csv.Error) as error:
            raise InvalidInput(f"Expected a valid UTF-8 CSV with a header: {error}") from error
