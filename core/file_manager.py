"""Crash-safe, hash-verified PDF filing for completed WhatsApp jobs."""
from __future__ import annotations
import hashlib
import shutil
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class FileManager:
    def __init__(self, project_root: Path, database):
        self.project_root = Path(project_root)
        self.database = database

    def _folder(self, name: str) -> Path:
        value = self.project_root / name
        value.mkdir(parents=True, exist_ok=True)
        return value

    @staticmethod
    def _unique_destination(folder: Path, filename: str) -> Path:
        candidate = folder / filename
        if not candidate.exists():
            return candidate
        stem, suffix = candidate.stem, candidate.suffix
        counter = 1
        while True:
            candidate = folder / f"{stem} ({counter}){suffix}"
            if not candidate.exists():
                return candidate
            counter += 1

    def desired_folder(self, targets) -> str | None:
        statuses = [row["status"] for row in targets]
        if not statuses or any(status in ("PENDING", "SENDING") for status in statuses):
            return None
        if all(status == "SENT" for status in statuses):
            return "Sent"
        if all(status == "PROBLEM" for status in statuses):
            return "Problem"
        # Partial success, uncertain sends, or explicit review always go to Review.
        if any(status in ("SENT", "UNKNOWN", "NEEDS_REVIEW") for status in statuses):
            return "Review"
        return "Problem"

    def reconcile_job(self, job_id: int) -> tuple[str, str]:
        job, targets = self.database.get_job_with_targets(job_id)
        if not job:
            raise KeyError(f"Job not found: {job_id}")
        if targets:
            folder_name = self.desired_folder(targets)
        else:
            # Unaddressable or unreadable PDFs have a terminal filing state too:
            # no eligible party number -> Problem; OCR/manual check -> Review.
            if job["status"] in ("NO_RECIPIENT", "READ_ERROR"):
                folder_name = "Problem"
            elif job["status"] == "OCR_REQUIRED":
                folder_name = "Review"
            else:
                folder_name = None
        if folder_name is None:
            return "WAITING", "At least one recipient is still pending or sending."
        current_path = Path(job["file_path"])
        expected_hash = job["file_hash"] or ""
        if not current_path.is_file():
            # A previous interrupted move may have completed before the DB update.
            managed = Path(job["managed_path"]) if job["managed_path"] else None
            if managed and managed.is_file() and (not expected_hash or sha256_file(managed) == expected_hash):
                self.database.update_file_management(job_id, managed, managed, folder_name.upper(), "")
                return folder_name.upper(), str(managed)
            # If the move completed but the managed_path write did not, locate the
            # exact original by its SHA-256 in the intended folder (never by name).
            if expected_hash:
                destination_dir = self._folder(folder_name)
                for candidate in destination_dir.glob("*.pdf"):
                    try:
                        if sha256_file(candidate) == expected_hash:
                            self.database.update_file_management(job_id, candidate, candidate, folder_name.upper(), "")
                            return folder_name.upper(), str(candidate)
                    except OSError:
                        continue
            self.database.update_file_management(job_id, current_path, job["managed_path"], "MOVE_ERROR",
                                                 "Original PDF is missing; no hash-matching managed copy was found.")
            return "MOVE_ERROR", "Original PDF missing; manual recovery required."
        if expected_hash and sha256_file(current_path) != expected_hash:
            self.database.update_file_management(job_id, current_path, job["managed_path"], "MOVE_ERROR",
                                                 "PDF hash mismatch; file was not moved.")
            return "MOVE_ERROR", "PDF hash mismatch; file was not moved."
        destination_dir = self._folder(folder_name)
        if current_path.parent.resolve() == destination_dir.resolve():
            self.database.update_file_management(job_id, current_path, current_path, folder_name.upper(), "")
            return folder_name.upper(), str(current_path)
        destination = self._unique_destination(destination_dir, current_path.name)
        try:
            shutil.move(str(current_path), str(destination))
            if expected_hash and sha256_file(destination) != expected_hash:
                # Roll back if verification fails.
                if not current_path.exists():
                    shutil.move(str(destination), str(current_path))
                raise OSError("Moved file failed SHA-256 verification; rollback attempted.")
            self.database.update_file_management(job_id, destination, destination, folder_name.upper(), "")
            return folder_name.upper(), str(destination)
        except Exception as exc:
            self.database.update_file_management(job_id, current_path, job["managed_path"], "MOVE_ERROR", str(exc)[:500])
            return "MOVE_ERROR", str(exc)[:500]

    def reconcile_all(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for job in self.database.job_file_records():
            job_id = job["id"]
            state, _ = self.reconcile_job(job_id)
            counts[state] = counts.get(state, 0) + 1
        return counts
