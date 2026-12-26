import ast
import re
from typing import Dict, List, Any
from backend.app.services.analyzer.context import ProjectScanContext

def extract_ast_routes(tree: ast.AST, file_path: str) -> List[Dict[str, Any]]:
    routes = []
    
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
            
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Call):
                func = decorator.func
                method = None
                path = "/"
                
                # Check @app.get(...), @router.post(...)
                if isinstance(func, ast.Attribute):
                    attr_name = func.attr.lower()
                    if attr_name in ["get", "post", "put", "delete", "patch", "options"]:
                        method = attr_name.upper()
                    elif attr_name == "route":
                        method = "GET" # Flask default
                        # check methods=['POST'] kwarg
                        for kw in decorator.keywords:
                            if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple)):
                                methods_list = [
                                    elt.value for elt in kw.value.elts 
                                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                                ]
                                if methods_list:
                                    method = ",".join(methods_list)

                    # Extract path from first argument
                    if decorator.args and isinstance(decorator.args[0], ast.Constant):
                        path = str(decorator.args[0].value)

                if method:
                    routes.append({
                        "method": method,
                        "path": path,
                        "handler": node.name,
                        "file": file_path
                    })

    return routes

def detect_routes(ctx: ProjectScanContext) -> List[Dict[str, Any]]:
    """
    Detect declared API endpoints via AST inspection and regex.
    """
    detected_routes = []

    for rel_path in ctx.relative_files:
        if rel_path.endswith(".py"):
            tree = ctx.get_python_ast(rel_path)
            if tree:
                try:
                    found = extract_ast_routes(tree, rel_path)
                    detected_routes.extend(found)
                except Exception:
                    pass
        elif rel_path.endswith((".js", ".ts")):
            content = ctx.get_file_content(rel_path)
            # Regex for express routes: app.get('/...', ...), router.post('/...', ...)
            for match in re.finditer(r'(?:app|router)\.(get|post|put|delete)\s*\(\s*[\'"]([^\'"]+)[\'"]', content, re.IGNORECASE):
                detected_routes.append({
                    "method": match.group(1).upper(),
                    "path": match.group(2),
                    "handler": "anonymous",
                    "file": rel_path
                })

    return detected_routes
