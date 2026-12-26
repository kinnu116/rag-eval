import os
import zipfile
from pathlib import Path
from typing import Tuple
from fastapi import HTTPException, status
from backend.app.core.config import settings

class ZipSecurityError(HTTPException):
    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail
        )

def is_symlink_member(member: zipfile.ZipInfo) -> bool:
    """
    Check if a zipfile member is a symbolic link using UNIX file mode in external_attr.
    0o120000 is S_IFLNK in POSIX standard.
    """
    mode = (member.external_attr >> 16) & 0o170000
    return mode == 0o120000

def safe_extract_zip(
    archive_path: Path,
    extract_to: Path,
    max_files: int = settings.MAX_FILE_COUNT,
    max_uncompressed_bytes: int = settings.MAX_UNCOMPRESSED_SIZE_MB * 1024 * 1024
) -> Tuple[int, int]:
    """
    Safely inspect and extract a ZIP archive.
    Enforces:
    1. Valid ZIP structure
    2. File count limit (defense against zip bombs)
    3. Total uncompressed size limit (defense against 42.zip decompression bombs)
    4. Zip-slip protection (path traversal check)
    5. Rejection of symbolic links

    Returns:
        (extracted_files_count, total_uncompressed_bytes)
    """
    extract_to = extract_to.resolve()
    extract_to.mkdir(parents=True, exist_ok=True)

    if not zipfile.is_zipfile(archive_path):
        raise ZipSecurityError("Uploaded file is not a valid ZIP archive.")

    try:
        with zipfile.ZipFile(archive_path, 'r') as zf:
            infolist = zf.infolist()
            
            # 1. File count check
            if len(infolist) > max_files:
                raise ZipSecurityError(
                    f"ZIP contains {len(infolist)} files, exceeding safety limit of {max_files} files."
                )

            total_uncompressed = 0
            for member in infolist:
                # 2. Symlink rejection
                if is_symlink_member(member):
                    raise ZipSecurityError(
                        f"Security violation: Archive contains forbidden symbolic link '{member.filename}'."
                    )

                # 3. Uncompressed size limit check
                total_uncompressed += member.file_size
                if total_uncompressed > max_uncompressed_bytes:
                    max_mb = max_uncompressed_bytes // (1024 * 1024)
                    raise ZipSecurityError(
                        f"Uncompressed size exceeds maximum safety limit of {max_mb} MB."
                    )

                # 4. Zip-slip traversal check
                # Normalize target path and ensure it remains strictly within extraction root
                dest_path = (extract_to / member.filename).resolve()
                try:
                    dest_path.relative_to(extract_to)
                except ValueError:
                    raise ZipSecurityError(
                        f"Security violation: Path traversal detected in '{member.filename}' (Zip-Slip attempt)."
                    )

            # All security checks passed -> proceed to extract
            zf.extractall(extract_to)

            return len(infolist), total_uncompressed

    except zipfile.BadZipFile as e:
        raise ZipSecurityError(f"Corrupted or invalid ZIP archive: {str(e)}")
