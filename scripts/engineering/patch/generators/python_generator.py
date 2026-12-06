"""
Python code generator.

Generates patches for Python files including:
- SQLAlchemy/Django models (add/modify fields)
- Pydantic models
- Dataclasses
- FastAPI/Flask endpoints
"""

import ast
import io
import re
import tokenize
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
import logging

from .base import (
    BaseGenerator,
    register_generator,
    ChangeSpec,
    ChangeType,
    FieldSpec,
    Patch,
)

logger = logging.getLogger(__name__)


@register_generator
class PythonGenerator(BaseGenerator):
    """Generate patches for Python files."""

    name = "python"
    extensions = {".py"}
    symbol_types = {"entity", "entity_field", "class", "model", "dataclass"}

    # Type mappings from generic types to Python types
    TYPE_MAP = {
        "string": "str",
        "text": "str",
        "int": "int",
        "integer": "int",
        "long": "int",
        "bigint": "int",
        "float": "float",
        "double": "float",
        "decimal": "Decimal",
        "boolean": "bool",
        "bool": "bool",
        "date": "date",
        "datetime": "datetime",
        "timestamp": "datetime",
        "time": "time",
        "uuid": "UUID",
        "binary": "bytes",
        "blob": "bytes",
        "list": "List",
        "dict": "Dict",
    }

    # SQLAlchemy type mappings
    SQLALCHEMY_TYPE_MAP = {
        "str": "String",
        "string": "String",
        "text": "Text",
        "int": "Integer",
        "integer": "Integer",
        "long": "BigInteger",
        "float": "Float",
        "double": "Float",
        "decimal": "Numeric",
        "bool": "Boolean",
        "boolean": "Boolean",
        "date": "Date",
        "datetime": "DateTime",
        "time": "Time",
        "uuid": "UUID",
        "binary": "LargeBinary",
        "bytes": "LargeBinary",
    }

    def generate(
        self,
        change_spec: ChangeSpec,
        symbol: Dict[str, Any],
        file_content: str,
    ) -> List[Patch]:
        """Generate patches for a Python file."""
        patches = []

        if change_spec.change_type == ChangeType.ADD_FIELD:
            patches.extend(self._add_field(change_spec, symbol, file_content))
        elif change_spec.change_type == ChangeType.REMOVE_FIELD:
            patches.extend(self._remove_field(change_spec, symbol, file_content))
        elif change_spec.change_type == ChangeType.RENAME_FIELD:
            patches.extend(self._rename_field(change_spec, symbol, file_content))
        elif change_spec.change_type == ChangeType.MODIFY_FIELD:
            patches.extend(self._modify_field(change_spec, symbol, file_content))

        return patches

    def _add_field(
        self,
        change_spec: ChangeSpec,
        symbol: Dict[str, Any],
        file_content: str,
    ) -> List[Patch]:
        """Add a field to a Python class/model."""
        patches = []
        field_spec = change_spec.field_spec
        if not field_spec:
            return patches

        lines = file_content.split("\n")
        file_path = symbol.get("file_path", "")
        metadata = symbol.get("metadata", {})

        # Detect the class type (SQLAlchemy, Pydantic, dataclass, plain)
        class_type = self._detect_class_type(lines, symbol)

        # Find class body
        class_start, class_end = self._find_class_body(lines, symbol)
        if class_start < 0:
            return patches

        # Find field insertion point
        insert_line = self._find_field_insertion_point(lines, class_start, class_end, class_type)
        indentation = self._detect_indentation(lines, class_start, class_end)

        # Build field declaration based on class type
        if class_type == "sqlalchemy":
            field_lines = self._build_sqlalchemy_field(field_spec, indentation)
        elif class_type == "pydantic":
            field_lines = self._build_pydantic_field(field_spec, indentation)
        elif class_type == "dataclass":
            field_lines = self._build_dataclass_field(field_spec, indentation)
        else:
            field_lines = self._build_plain_field(field_spec, indentation)

        patches.append(Patch(
            file_path=file_path,
            line_start=insert_line + 1,
            line_end=insert_line,
            old_content="",
            new_content="\n".join(field_lines),
            description=f"Add field '{field_spec.name}'",
            symbol_id=symbol.get("id"),
            confidence="high",
        ))

        return patches

    def _remove_field(
        self,
        change_spec: ChangeSpec,
        symbol: Dict[str, Any],
        file_content: str,
    ) -> List[Patch]:
        """Remove a field from a Python class."""
        patches = []
        field_name = change_spec.old_name or (change_spec.field_spec.name if change_spec.field_spec else None)
        if not field_name:
            return patches

        lines = file_content.split("\n")
        file_path = symbol.get("file_path", "")

        # Find field line
        for i, line in enumerate(lines):
            # Match: field_name = ... or field_name: ...
            if re.match(rf"^\s+{field_name}\s*[:=]", line):
                patches.append(Patch(
                    file_path=file_path,
                    line_start=i + 1,
                    line_end=i + 1,
                    old_content=line,
                    new_content="",
                    description=f"Remove field '{field_name}'",
                    symbol_id=symbol.get("id"),
                    confidence="high",
                ))
                break

        return patches

    def _camel_to_snake(self, name: str) -> str:
        """Convert camelCase to snake_case for Python naming conventions.

        Handles acronyms correctly: userID -> user_id, HTMLParser -> html_parser.
        """
        # First pass: handle transitions between consecutive uppercase and uppercase+lowercase
        result = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
        # Second pass: handle transitions from lowercase/digit to uppercase
        result = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", result)
        return result.lower()

    def _rename_field(
        self,
        change_spec: ChangeSpec,
        symbol: Dict[str, Any],
        file_content: str,
    ) -> List[Patch]:
        """Rename a field within the affected symbol, converting to snake_case."""
        patches = []
        old_name = change_spec.old_name
        new_name = change_spec.new_name
        scope_lines = self.rename_scope_lines(symbol, file_content)
        if not old_name or not new_name:
            return patches

        # Convert both names to snake_case for Python
        old_name_py = self._camel_to_snake(old_name)
        new_name_py = self._camel_to_snake(new_name)

        physical_lines, line_offsets = self.source_layout(file_content)
        lines = [line.rstrip("\r\n") for line in physical_lines]
        tree = ast.parse(file_content.removeprefix("\ufeff"))
        type_subscripts = self.type_subscripts(tree)
        file_path = symbol.get("file_path", "")

        # Try both the original name and the snake_case version for matching
        # (source might already be snake_case or camelCase)
        old_names = list(dict.fromkeys([old_name_py, old_name]))  # dedupe, prefer snake
        target_name = new_name_py
        declarations, keys, attributes = set(), set(), {}
        for node in ast.walk(tree):
            if ((isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id in old_names)
                    or (isinstance(node, (ast.arg, ast.keyword)) and node.arg in old_names)):
                declarations.add(self.source_range(node, physical_lines, line_offsets)[0])
            elif isinstance(node, ast.Attribute) and node.attr in old_names:
                end = self.source_range(node, physical_lines, line_offsets)[1]
                start = end - len(node.attr)
                if file_content[start:end] != node.attr:
                    raise ValueError(f"Rename refused: cannot locate Python attribute at {file_path}:{node.end_lineno}")
                # Keep the existing edit boundary: trivia between dot and field is
                # covered by the refusal guard, rather than newly made editable.
                if file_content[start - 1:start] != ".":
                    continue
                attributes.setdefault((node.end_lineno, node.attr), []).append(
                    (start - line_offsets[node.end_lineno - 1], end - line_offsets[node.end_lineno - 1]))
            elif (isinstance(node, ast.Subscript) and node not in type_subscripts
                    and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str)
                    and node.slice.value in old_names):
                keys.add(self.source_range(node.slice, physical_lines, line_offsets))

        documentation = self._documentation_rename_spans(file_content, tree, scope_lines, old_names)
        for i, line in enumerate(lines):
            if i + 1 not in scope_lines:
                continue
            edits = list(documentation.get(i + 1, []))

            for oname in old_names:
                # Field declaration: old_name = ... or old_name: ...
                declaration = re.match(rf"^(\s+)({re.escape(oname)})(\s*[:=])", line)
                if declaration and line_offsets[i] + declaration.start(2) in declarations:
                    edits.append(declaration.span(2))
                    break

                # AST attribute spans include f-string expressions, never literal text.
                spans = attributes.get((i + 1, oname), [])
                if spans:
                    edits.extend(spans)
                    break

                # Keep annotation/type strings, including on lines with runtime keys.
                key_edits = [
                    (match.start() + 2, match.end() - 2)
                    for match in re.finditer(rf"\[(?P<quote>['\"]){re.escape(oname)}(?P=quote)\]", line)
                    if (line_offsets[i] + match.start() + 1, line_offsets[i] + match.end() - 1) in keys
                ]
                if key_edits and oname != target_name:
                    edits.extend(key_edits)
                    break

            # Every span refers to the original line. A longer code replacement must
            # not shift a trailing comment or another documentation/code replacement.
            new_line = line
            for start, end in sorted(set(edits), reverse=True):
                new_line = new_line[:start] + target_name + new_line[end:]
            if new_line != line:
                patches.append(Patch(
                    file_path=file_path,
                    line_start=i + 1,
                    line_end=i + 1,
                    old_content=line,
                    new_content=new_line,
                    description=f"Rename '{old_name}' to '{target_name}' (snake_case)",
                    symbol_id=symbol.get("id"),
                    confidence="high" if "self." in line else "medium",
                ))

        return patches

    @staticmethod
    def _documentation_rename_spans(file_content, tree, scope_lines, old_names):
        """Original spans for scoped comments and docstrings of classes and their functions."""
        pattern = re.compile(r"\.(?P<field>" + "|".join(re.escape(name) for name in old_names) + r")(?![\w$])")
        edits = {}

        def add_matches(line_number, text, column):
            if line_number in scope_lines:
                edits.setdefault(line_number, []).extend(
                    (column + match.start("field"), column + match.end("field"))
                    for match in pattern.finditer(text)
                )

        # Token columns count characters. Normalize only the tokenizer's view so CRLF,
        # lone CR and BOM input retain the original physical lines and source columns.
        source = file_content.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
        try:
            for token in tokenize.generate_tokens(io.StringIO(source).readline):
                if token.type == tokenize.COMMENT:
                    row, column = token.start
                    column += int(row == 1 and file_content.startswith("\ufeff"))
                    add_matches(row, token.string, column)
        except tokenize.TokenError as error:
            raise ValueError(f"Rename refused: cannot tokenize Python comments ({error})") from error

        lines, offsets = PythonGenerator.source_layout(file_content)
        declarations = {}
        for owner in ast.walk(tree):
            if isinstance(owner, ast.ClassDef):
                # Class scope includes conditional methods and their nested helpers.
                # Deduplicate declarations also reached through a nested class.
                declarations.update((node, None) for node in ast.walk(owner)
                                    if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)))
        for declaration in declarations:
            first = declaration.body[0] if declaration.body else None
            if not (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                continue
            docstring = first.value
            start, end = PythonGenerator.source_range(docstring, lines, offsets)
            for row in range(docstring.lineno, docstring.end_lineno + 1):
                line = lines[row - 1].rstrip("\r\n")
                left = max(0, start - offsets[row - 1])
                right = min(len(line), end - offsets[row - 1])
                add_matches(row, line[left:right], left)
        return edits

    @staticmethod
    def source_lines(file_content: str) -> List[str]:
        """Physical Python lines, retaining CRLF/CR/LF and ignoring Unicode separators."""
        return re.split(r"(?<=\n)|(?<=\r)(?!\n)", file_content)

    @staticmethod
    def source_layout(file_content: str):
        lines = PythonGenerator.source_lines(file_content)
        offsets, offset = [], 0
        for line in lines:
            offsets.append(offset)
            offset += len(line)
        return lines, offsets

    @staticmethod
    def source_range(node, lines, offsets):
        """Convert AST UTF-8 columns to source characters, retaining BOM and line endings."""
        def position(line_number, column):
            text = lines[line_number - 1]
            bom = int(line_number == 1 and text.startswith("\ufeff"))
            return offsets[line_number - 1] + bom + len(text[bom:].encode("utf-8")[:column].decode("utf-8"))

        return position(node.lineno, node.col_offset), position(node.end_lineno, node.end_col_offset)

    @staticmethod
    def _annotation_expressions(tree) -> List[ast.AST]:
        expressions = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.arg, ast.AnnAssign)) and node.annotation is not None:
                expressions.append(node.annotation)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns is not None:
                expressions.append(node.returns)
            elif isinstance(node, getattr(ast, "TypeAlias", ())):
                expressions.append(node.value)
            elif type(node).__name__ in {"TypeVar", "ParamSpec", "TypeVarTuple"}:
                for attribute in ("bound", "default_value"):
                    expression = getattr(node, attribute, None)
                    if expression is not None:
                        expressions.append(expression)
        return expressions

    @staticmethod
    def type_subscripts(tree) -> Set[ast.Subscript]:
        """Recognize annotation positions and unambiguous imported/builtin type syntax.

        Rebound names outside annotations stay uncertain; this does not infer receiver
        types or follow assignments that alias a typing construct.
        """
        excluded = {node for expression in PythonGenerator._annotation_expressions(tree)
                    for node in ast.walk(expression) if isinstance(node, ast.Subscript)}
        type_names, type_modules, builtin_modules, rebound = set(), set(), set(), set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                names = {item.asname or item.name for item in node.names if item.name != "*"}
                (type_names if node.module in {"typing", "typing_extensions"} else rebound).update(names)
            elif isinstance(node, ast.Import):
                for item in node.names:
                    name = item.asname or item.name.split(".")[0]
                    if item.name in {"typing", "typing_extensions"}:
                        type_modules.add(name)
                    elif item.name == "builtins":
                        builtin_modules.add(name)
                    else:
                        rebound.add(name)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                rebound.add(node.id)
            elif isinstance(node, ast.arg):
                rebound.add(node.arg)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                rebound.add(node.name)
            elif isinstance(node, ast.ExceptHandler) or type(node).__name__ in {"MatchAs", "MatchStar"}:
                rebound.add(node.name)
            elif type(node).__name__ == "MatchMapping":
                rebound.add(node.rest)
        builtin_types = {"list", "dict", "tuple", "type", "set"}
        type_names = (type_names | builtin_types) - rebound
        type_modules -= rebound
        builtin_modules -= rebound
        for node in ast.walk(tree):
            if not isinstance(node, ast.Subscript):
                continue
            value = node.value
            if isinstance(value, ast.Name) and value.id in type_names:
                excluded.add(node)
            elif isinstance(value, ast.Attribute) and isinstance(value.value, ast.Name):
                if (value.value.id in type_modules
                        or (value.value.id in builtin_modules and value.attr in builtin_types)):
                    excluded.add(node)
        return excluded

    @staticmethod
    def declaration_start(node) -> int:
        """The first decorator belongs to the declaration's scope."""
        return min([node.lineno] + [item.lineno for item in node.decorator_list])

    @staticmethod
    def rename_scope_lines(symbol: Dict[str, Any], file_content: str) -> Set[int]:
        """Resolve 1-based rename lines without entering unrelated Python classes.

        Estate records the declaration's name and start line; together they distinguish
        duplicate and nested declarations. Current AST boundaries keep added sibling
        classes outside the target even when the stored end line is stale. Legacy
        symbols without a start line must still name exactly one declaration.
        """
        symbol_type = symbol.get("type")
        if symbol_type in {"file", "module"}:
            return set(range(1, len(PythonGenerator.source_lines(file_content)) + 1))
        if symbol_type in {"class", "entity", "model", "orm_model", "dataclass"}:
            node_types = (ast.ClassDef,)
            kind = "class"
        elif symbol_type in {"function", "method", "constructor"}:
            node_types = (ast.FunctionDef, ast.AsyncFunctionDef)
            kind = "function"
        else:
            raise ValueError(f"Rename refused: unsupported Python symbol type {symbol_type!r}")

        tree = ast.parse(file_content.removeprefix("\ufeff"))
        start = symbol.get("line_start")
        candidates = [
            node for node in ast.walk(tree)
            if isinstance(node, node_types) and node.name == symbol.get("name")
            and (not start or start in {node.lineno, PythonGenerator.declaration_start(node)})
        ]
        if len(candidates) != 1:
            location = f" at line {start}" if start else ""
            raise ValueError(
                f"Rename refused: {symbol.get('id', symbol.get('name'))} does not identify "
                f"a unique Python {kind}{location}; refresh the graph"
            )
        target = candidates[0]
        scope_lines = set(range(PythonGenerator.declaration_start(target), target.end_lineno + 1))
        for node in ast.walk(target):
            if isinstance(node, ast.ClassDef) and node is not target:
                # A nested class owns its own fields, including its method bodies.
                first = PythonGenerator.declaration_start(node)
                scope_lines.difference_update(range(first, node.end_lineno + 1))
        return scope_lines

    def _modify_field(
        self,
        change_spec: ChangeSpec,
        symbol: Dict[str, Any],
        file_content: str,
    ) -> List[Patch]:
        """Modify a field's type or default value."""
        # Combination of remove and add
        remove_patches = self._remove_field(change_spec, symbol, file_content)
        add_patches = self._add_field(change_spec, symbol, file_content)
        return remove_patches + add_patches

    # Helper methods

    def _map_type(self, generic_type: str, language: str = None) -> str:
        """Map generic type to Python type."""
        return self.TYPE_MAP.get(generic_type.lower(), generic_type)

    def _detect_class_type(self, lines: List[str], symbol: Dict[str, Any]) -> str:
        """Detect if class is SQLAlchemy, Pydantic, dataclass, or plain."""
        class_name = symbol.get("name", "")

        for i, line in enumerate(lines):
            # Check for decorators and base classes
            if "@dataclass" in line:
                return "dataclass"
            if f"class {class_name}" in line:
                if "(Base)" in line or "(db.Model)" in line or "DeclarativeBase" in line:
                    return "sqlalchemy"
                if "(BaseModel)" in line or "(pydantic" in line.lower():
                    return "pydantic"
                # Check previous line for decorators
                if i > 0 and "@dataclass" in lines[i - 1]:
                    return "dataclass"

        # Check for Column() usage (SQLAlchemy)
        content = "\n".join(lines)
        if "Column(" in content or "mapped_column(" in content:
            return "sqlalchemy"
        if "Field(" in content and "pydantic" in content.lower():
            return "pydantic"

        return "plain"

    def _find_class_body(self, lines: List[str], symbol: Dict[str, Any]) -> tuple:
        """Find the start and end of the class body."""
        class_name = symbol.get("name", "")
        start = -1
        end = len(lines) - 1
        indent_level = -1

        for i, line in enumerate(lines):
            if f"class {class_name}" in line:
                start = i
                # Find the indentation level of class members
                for j in range(i + 1, len(lines)):
                    stripped = lines[j].strip()
                    if stripped and not stripped.startswith("#"):
                        indent_level = len(lines[j]) - len(lines[j].lstrip())
                        break
                continue

            if start >= 0 and indent_level >= 0:
                # Check if we've left the class (less indentation or new class)
                stripped = line.strip()
                if stripped and not stripped.startswith("#"):
                    current_indent = len(line) - len(line.lstrip())
                    if current_indent < indent_level and stripped:
                        end = i - 1
                        break
                    if line.startswith("class ") and i > start:
                        end = i - 1
                        break

        return start, end

    def _find_field_insertion_point(
        self,
        lines: List[str],
        class_start: int,
        class_end: int,
        class_type: str
    ) -> int:
        """Find where to insert a new field."""
        last_field_line = class_start + 1

        for i in range(class_start + 1, class_end + 1):
            line = lines[i].strip()

            # Skip empty lines, comments, docstrings
            if not line or line.startswith("#") or line.startswith('"""') or line.startswith("'''"):
                continue

            # Check for field patterns based on class type
            if class_type == "sqlalchemy":
                if "=" in line and ("Column(" in line or "mapped_column(" in line or "relationship(" in line):
                    last_field_line = i
            elif class_type == "pydantic" or class_type == "dataclass":
                if ":" in line and not line.startswith("def "):
                    last_field_line = i
            else:
                # Plain class - look for assignments
                if "=" in line and not line.startswith("def "):
                    last_field_line = i

            # Stop at methods
            if line.startswith("def "):
                break

        return last_field_line

    def _detect_indentation(
        self,
        lines: List[str],
        class_start: int,
        class_end: int
    ) -> str:
        """Detect the indentation used in the class body."""
        for i in range(class_start + 1, min(class_end + 1, len(lines))):
            line = lines[i]
            if line.strip() and not line.strip().startswith("#"):
                return self._get_indentation(line)
        return "    "  # Default to 4 spaces

    def _build_sqlalchemy_field(
        self,
        field_spec: FieldSpec,
        indentation: str
    ) -> List[str]:
        """Build SQLAlchemy column definition."""
        python_type = self._map_type(field_spec.type)
        sa_type = self.SQLALCHEMY_TYPE_MAP.get(field_spec.type.lower(), "String")

        # Build Column arguments
        args = [sa_type]

        if field_spec.column_name:
            args.insert(0, f'"{field_spec.column_name}"')

        kwargs = []
        if not field_spec.nullable:
            kwargs.append("nullable=False")
        if field_spec.default:
            kwargs.append(f"default={field_spec.default}")

        args_str = ", ".join(args + kwargs)

        return [f"{indentation}{field_spec.name} = Column({args_str})"]

    def _build_pydantic_field(
        self,
        field_spec: FieldSpec,
        indentation: str
    ) -> List[str]:
        """Build Pydantic field definition."""
        python_type = self._map_type(field_spec.type)

        if field_spec.nullable:
            type_hint = f"Optional[{python_type}]"
        else:
            type_hint = python_type

        # Build Field arguments
        kwargs = []
        if field_spec.default is not None:
            kwargs.append(f"default={field_spec.default}")
        elif field_spec.nullable:
            kwargs.append("default=None")
        if field_spec.description:
            kwargs.append(f'description="{field_spec.description}"')

        if kwargs:
            return [f"{indentation}{field_spec.name}: {type_hint} = Field({', '.join(kwargs)})"]
        elif field_spec.default is not None:
            return [f"{indentation}{field_spec.name}: {type_hint} = {field_spec.default}"]
        elif field_spec.nullable:
            return [f"{indentation}{field_spec.name}: {type_hint} = None"]
        else:
            return [f"{indentation}{field_spec.name}: {type_hint}"]

    def _build_dataclass_field(
        self,
        field_spec: FieldSpec,
        indentation: str
    ) -> List[str]:
        """Build dataclass field definition."""
        python_type = self._map_type(field_spec.type)

        if field_spec.nullable:
            type_hint = f"Optional[{python_type}]"
        else:
            type_hint = python_type

        # Build field arguments
        kwargs = []
        if field_spec.default is not None:
            kwargs.append(f"default={field_spec.default}")
        elif field_spec.nullable:
            kwargs.append("default=None")

        if kwargs:
            return [f"{indentation}{field_spec.name}: {type_hint} = field({', '.join(kwargs)})"]
        elif field_spec.default is not None:
            return [f"{indentation}{field_spec.name}: {type_hint} = {field_spec.default}"]
        elif field_spec.nullable:
            return [f"{indentation}{field_spec.name}: {type_hint} = None"]
        else:
            return [f"{indentation}{field_spec.name}: {type_hint}"]

    def _build_plain_field(
        self,
        field_spec: FieldSpec,
        indentation: str
    ) -> List[str]:
        """Build plain Python class field."""
        if field_spec.default is not None:
            return [f"{indentation}{field_spec.name} = {field_spec.default}"]
        else:
            return [f"{indentation}{field_spec.name} = None"]
