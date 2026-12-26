import ast
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

# Ignore common noisy directories during analysis
EXCLUDED_DIRS = {
    ".git", ".svn", ".hg", "__pycache__", "venv", ".venv", "env",
    "node_modules", ".pytest_cache", ".ruff_cache", ".mypy_cache",
    "dist", "build", "egg-info", ".idea", ".vscode"
}

class ProjectScanContext:
    """
    Holds scan context and pre-computed file contents and ASTs for safe,
    efficient static analysis across multiple detector modules.
    """
    def __init__(self, root_dir: Path):
        self.root_dir = root_dir.resolve()
        self.files: List[Path] = []
        self.relative_files: List[str] = []
        self._contents: Dict[str, str] = {}
        self._asts: Dict[str, Optional[ast.AST]] = {}
        self._scan_files()

    def _scan_files(self) -> None:
        if not self.root_dir.exists() or not self.root_dir.is_dir():
            return

        for path in self.root_dir.rglob("*"):
            if path.is_file():
                # Check if any parent component is in EXCLUDED_DIRS
                rel = path.relative_to(self.root_dir)
                parts = set(rel.parts[:-1])
                if not parts.intersection(EXCLUDED_DIRS):
                    self.files.append(path)
                    self.relative_files.append(rel.as_posix())

    def get_file_content(self, relative_path: str, max_bytes: int = 200_000) -> str:
        """
        Safely retrieve text content of a file up to max_bytes.
        """
        if relative_path in self._contents:
            return self._contents[relative_path]

        full_path = self.root_dir / relative_path
        if not full_path.exists() or not full_path.is_file():
            return ""

        try:
            with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read(max_bytes)
                self._contents[relative_path] = content
                return content
        except Exception:
            return ""

    def get_python_ast(self, relative_path: str) -> Optional[ast.AST]:
        """
        Parse and cache AST for a Python source file.
        """
        if relative_path in self._asts:
            return self._asts[relative_path]

        if not relative_path.endswith(".py"):
            self._asts[relative_path] = None
            return None

        content = self.get_file_content(relative_path)
        if not content:
            self._asts[relative_path] = None
            return None

        try:
            tree = ast.parse(content, filename=relative_path)
            self._asts[relative_path] = tree
            return tree
        except SyntaxError:
            self._asts[relative_path] = None
            return None
