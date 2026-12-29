# new-generator — author a new language generator

Create a new language generator for wicked-patch with scaffolding, tests, and validation.

## Arguments

- `language` (required): Language name (e.g., "scala", "swift", "elixir")
- `framework` (optional): ORM/framework to target (e.g., "Slick", "CoreData", "Ecto")
- `extensions` (optional): File extensions (e.g., ".scala", defaults to lowercase language)

## Instructions

When this workflow is invoked, follow these steps to create a complete generator:

### Step 1: Gather Information

If not provided, ask the user:
1. What ORM/framework should this generator target?
2. What file extensions should it handle?
3. What are the common class/entity patterns in this language?

### Step 2: Create the Generator

In a Garden source checkout, create `scripts/engineering/patch/generators/{language}_generator.py`.
`wicked-garden path` can look up an existing file or directory only.

Use this template structure (adapt for the specific language):

```python
"""
{Language} code generator.

Generates patches for {Language} files including:
- {Framework} models (add/modify fields)
- Classes (add properties)
- [Other patterns specific to this language]

{Framework} format: [Example of generated code]
"""

import re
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
class {Language}Generator(BaseGenerator):
    """Generate patches for {Language} files."""

    name = "{language}"
    extensions = {"{extensions}"}
    symbol_types = {"class", "entity", "model", ...}

    # Type mappings from generic types to {Language} types
    TYPE_MAP = {
        "string": "{StringType}",
        "str": "{StringType}",
        "text": "{StringType}",
        "int": "{IntType}",
        "integer": "{IntType}",
        "long": "{LongType}",
        "bigint": "{LongType}",
        "float": "{FloatType}",
        "double": "{DoubleType}",
        "decimal": "{DecimalType}",
        "boolean": "{BoolType}",
        "bool": "{BoolType}",
        "date": "{DateType}",
        "datetime": "{DateTimeType}",
        "timestamp": "{TimestampType}",
        "uuid": "{UUIDType}",
        "binary": "{BinaryType}",
        "json": "{JsonType}",
    }

    def generate(
        self,
        change_spec: ChangeSpec,
        symbol: Dict[str, Any],
        file_content: str,
    ) -> List[Patch]:
        """Generate patches for a {Language} file."""
        patches = []

        if change_spec.change_type == ChangeType.ADD_FIELD:
            patches.extend(self._add_field(change_spec, symbol, file_content))
        elif change_spec.change_type == ChangeType.REMOVE_FIELD:
            patches.extend(self._remove_field(change_spec, symbol, file_content))
        elif change_spec.change_type == ChangeType.RENAME_FIELD:
            patches.extend(self._rename_field(change_spec, symbol, file_content))

        return patches

    def _add_field(self, change_spec, symbol, file_content) -> List[Patch]:
        # Implement field addition logic
        pass

    def _remove_field(self, change_spec, symbol, file_content) -> List[Patch]:
        # Implement field removal logic
        pass

    def _rename_field(self, change_spec, symbol, file_content) -> List[Patch]:
        # Implement field rename logic
        pass

    def _map_type(self, generic_type: str, language: str = None) -> str:
        """Map generic type to {Language} type."""
        return self.TYPE_MAP.get(generic_type.lower(), generic_type)
```

### Step 3: Update __init__.py

Add import to `scripts/engineering/patch/generators/__init__.py`:

```python
from . import {language}_generator
```

### Step 4: Create Golden Test Fixture

Create `scripts/engineering/patch/tests/fixtures/{language}_add_field.json`:

```json
{
  "name": "{language}_add_field",
  "description": "Add a new field to a {Framework} model",
  "generator": "{language}",
  "input": {
    "change_type": "add_field",
    "field_spec": {
      "name": "email",
      "type": "String",
      "nullable": false
    },
    "sample_content": "[Minimal valid {Language} class/entity code]",
    "symbol": {
      "id": "path/to/file.{ext}::ClassName",
      "name": "ClassName",
      "type": "class",
      "file_path": "path/to/file.{ext}",
      "line_start": 1,
      "line_end": 10
    }
  },
  "expected": {
    "patch_count_min": 1,
    "must_contain": [
      "email",
      "[expected type]",
      "[expected annotation/decorator]"
    ],
    "must_not_contain": [
      "undefined"
    ]
  }
}
```

### Step 5: Update Test File

Add to `scripts/engineering/patch/tests/test_conformance.py`:

1. Add contract test in `TestGeneratorContract`:
```python
def test_{language}_generator_contract(self):
    """{Language} generator passes all contract tests."""
    from generators.{language}_generator import {Language}Generator

    sample = """[minimal valid code]"""
    report = run_conformance_tests({Language}Generator, sample)
    assert report.passed, report.summary()
```

2. Add a separate pytest case alongside the contract tests. Read the fixture
   you created, build its `ChangeSpec` and `FieldSpec`, call the generator, and
   assert the expected patch count and text. The contract runner does not load
   golden fixtures automatically.

3. Add to `samples` in `run_all_tests`:
```python
".{ext}": "[minimal sample code]",
```

4. Add import in `run_all_tests`:
```python
from generators import {language}_generator
```

### Step 6: Run Tests

These tests are part of the Garden source, not of the installed package. Set `GARDEN_CHECKOUT` to
your source checkout, install the test dependencies there and run both checks.
```bash
cd "$GARDEN_CHECKOUT/scripts/engineering/patch"
python3 tests/test_conformance.py
python3 -m pytest tests/ -q
```

Verify:
- Contract tests pass for the new generator
- Golden test passes
- No regressions in other generators

### Step 7: Report Results

Output a summary:
```
## New Generator: {Language}

- **File**: `generators/{language}_generator.py`
- **Extensions**: {extensions}
- **Framework**: {Framework}
- **Tests**: PASS/FAIL

### Type Mappings
| Generic | {Language} |
|---------|-----------|
| String  | {type}    |
| Integer | {type}    |
| ...     | ...       |

### Example Output
[Show example of generated code for add_field]
```

## Examples

```
new-generator scala Slick
new-generator swift CoreData .swift
new-generator elixir Ecto .ex,.exs
```
