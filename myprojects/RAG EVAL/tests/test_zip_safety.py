import io
import zipfile
import pytest
from pathlib import Path
from backend.app.services.zip_service import safe_extract_zip, ZipSecurityError

def test_safe_zip_extraction(tmp_path):
    zip_bytes = io.BytesIO()
    with zipfile.ZipFile(zip_bytes, "w") as zf:
        zf.writestr("hello.txt", "Hello World")
        zf.writestr("sub/nested.txt", "Nested content")
        
    zip_file = tmp_path / "valid.zip"
    zip_file.write_bytes(zip_bytes.getvalue())
    
    extract_to = tmp_path / "extracted"
    count, total_bytes = safe_extract_zip(zip_file, extract_to)
    
    assert count == 2
    assert (extract_to / "hello.txt").exists()
    assert (extract_to / "sub" / "nested.txt").exists()

def test_zip_slip_rejection(tmp_path):
    zip_bytes = io.BytesIO()
    with zipfile.ZipFile(zip_bytes, "w") as zf:
        # Zip slip relative path traversal attempt
        zf.writestr("../evil.txt", "Malicious content escaping sandbox")
        
    zip_file = tmp_path / "zipslip.zip"
    zip_file.write_bytes(zip_bytes.getvalue())
    
    extract_to = tmp_path / "extracted_slip"
    with pytest.raises(ZipSecurityError) as exc_info:
        safe_extract_zip(zip_file, extract_to)
        
    assert "Path traversal detected" in str(exc_info.value.detail)

def test_zip_file_count_limit(tmp_path):
    zip_bytes = io.BytesIO()
    with zipfile.ZipFile(zip_bytes, "w") as zf:
        for i in range(15):
            zf.writestr(f"file_{i}.txt", f"data {i}")
            
    zip_file = tmp_path / "many_files.zip"
    zip_file.write_bytes(zip_bytes.getvalue())
    
    extract_to = tmp_path / "extracted_many"
    # Set limit to 10 files
    with pytest.raises(ZipSecurityError) as exc_info:
        safe_extract_zip(zip_file, extract_to, max_files=10)
        
    assert "exceeding safety limit" in str(exc_info.value.detail)

def test_zip_uncompressed_size_limit(tmp_path):
    zip_bytes = io.BytesIO()
    with zipfile.ZipFile(zip_bytes, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # 1MB of zeroes compressed into a few bytes
        zf.writestr("large_zeroes.dat", b"\x00" * (1024 * 1024))
        
    zip_file = tmp_path / "bomb.zip"
    zip_file.write_bytes(zip_bytes.getvalue())
    
    extract_to = tmp_path / "extracted_bomb"
    # Set limit to 500 KB (500 * 1024 bytes)
    with pytest.raises(ZipSecurityError) as exc_info:
        safe_extract_zip(zip_file, extract_to, max_uncompressed_bytes=500 * 1024)
        
    assert "Uncompressed size exceeds" in str(exc_info.value.detail)

def test_symlink_rejection(tmp_path):
    zip_bytes = io.BytesIO()
    with zipfile.ZipFile(zip_bytes, "w") as zf:
        zi = zipfile.ZipInfo("symlink_entry")
        # Set posix symlink mode: S_IFLNK (0o120000)
        zi.external_attr = 0o120777 << 16
        zf.writestr(zi, "/etc/passwd")

    zip_file = tmp_path / "symlink.zip"
    zip_file.write_bytes(zip_bytes.getvalue())

    extract_to = tmp_path / "extracted_symlink"
    with pytest.raises(ZipSecurityError) as exc_info:
        safe_extract_zip(zip_file, extract_to)

    assert "forbidden symbolic link" in str(exc_info.value.detail)
