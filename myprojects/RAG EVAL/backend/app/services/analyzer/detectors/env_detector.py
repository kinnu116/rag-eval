import ast
import re
from typing import List, Set
from backend.app.services.analyzer.context import ProjectScanContext

ENV_FILE_NAMES = [".env", ".env.example", ".env.template", "template.env", "env.example"]

def detect_env_vars(ctx: ProjectScanContext) -> List[str]:
    """
    Detect environment variable names needed by the project.
    """
    env_keys: Set[str] = set()

    # 1. Parse env example/template files
    for rel_path in ctx.relative_files:
        base_name = rel_path.split("/")[-1].lower()
        if base_name in ENV_FILE_NAMES:
            content = ctx.get_file_content(rel_path)
            for line in content.splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                match = re.match(r"^([A-Z0-9_]+)\s*=", line)
                if match:
                    env_keys.add(match.group(1))

    # 2. Parse code references: os.getenv("..."), os.environ.get("..."), os.environ["..."]
    for rel_path in ctx.relative_files:
        if not rel_path.endswith((".py", ".js", ".ts")):
            continue
        content = ctx.get_file_content(rel_path)
        
        # Python matches
        for m in re.finditer(r'(?:os\.getenv|os\.environ\.get|os\.environ\[)\s*\(\s*[\'"]([A-Za-z0-9_]+)[\'"]', content):
            env_keys.add(m.group(1))
            
        # JS matches: process.env.KEY
        for m in re.finditer(r'process\.env\.([A-Za-z0-9_]+)', content):
            env_keys.add(m.group(1))

    return sorted(list(env_keys))
