# wicked-patch — output samples, examples & language reference

Verbose material moved out of `SKILL.md` (Tier-2 slim-body cap). The SKILL body
keeps the argument lists, the full CLI invocations, the sub-action table, and the
`remove` DELETES warning. In the examples, replace `patch.py` with
`wicked-garden run scripts/engineering/patch/patch.py`. These are local examples.
A brokered worker omits `--db` and follows the seat instructions in the skill.
For each save, set `PATCH_OUT` to an empty, permitted directory outside the
checkout. The command also writes `manifest.json` there.

## How it works

```
ChangeSpec (add field "email" to User)
           │
           ▼
   ┌───────────────────┐
   │ Propagation Engine │  ← Uses wicked-garden:search lineage graph
   └───────────────────┘
           │
    ┌──────┼──────┬──────────┐
    ▼      ▼      ▼          ▼
  Java   Python   SQL      JSP
   │       │       │         │
   ▼       ▼       ▼         ▼
Patches  Patches Patches  Patches
```

## Quick start

```bash
# 1. In a personal checkout, translate your existing local Estate index.
wicked-garden run scripts/engineering/patch/estate_db.py --out .wicked/patch-symbols.db

# 2. Add a field to an entity
patch.py --db .wicked/patch-symbols.db add-field "Entity.java::User" --name email --type String

# 3. Rename a field everywhere
patch.py --db .wicked/patch-symbols.db rename "Entity.java::User" --old status --new state

# 4. See propagation plan
patch.py --db .wicked/patch-symbols.db plan "Entity.java::User" --change add_field
```

## patch-plan — examples & sample output

Examples: `patch.py --db .wicked/patch-symbols.db plan "User.java::User" --change add_field` ·
`patch.py --db .wicked/patch-symbols.db plan "Order.java::Order" --change rename_field --json`

```
═══════════════════════════════════════════════════════════
PROPAGATION PLAN
═══════════════════════════════════════════════════════════

Source: User
  Type: entity
  File: /path/to/User.java
  Line: 22

Direct Impacts (3):
  • email (entity_field) @ User.java
  • name (entity_field) @ User.java
  • id (entity_field) @ User.java

Downstream Impacts (5):
  • USER_EMAIL (column) @ migration.sql
  • user-form.jsp (ui_binding) @ user-form.jsp
  ...

───────────────────────────────────────────────────────────
Total: 9 symbols in 4 files
═══════════════════════════════════════════════════════════
```

## add-field — examples & sample output

```bash
# Add email field to User entity
patch.py --db .wicked/patch-symbols.db add-field "User.java::User" --name email --type String --column USER_EMAIL

# Add required date field
patch.py --db .wicked/patch-symbols.db add-field "Order.java::Order" --name createdAt --type datetime --required

# Save patches for review
patch.py --db .wicked/patch-symbols.db add-field "Entity.java::Entity" --name foo --type String -o "$PATCH_OUT/patches.json"
```

For a JPA entity, `add-field … --name email --type String --column USER_EMAIL --required` generates:

```java
// User.java
@Column(name = "USER_EMAIL")
@NotNull
private String email;

public String getEmail() { return this.email; }
public void setEmail(String email) { this.email = email; }
```

```sql
-- migration.sql
ALTER TABLE USERS ADD COLUMN USER_EMAIL VARCHAR(255) NOT NULL;
```

Output shows generated patches grouped by file:

```
═══════════════════════════════════════════════════════════
GENERATED PATCHES
═══════════════════════════════════════════════════════════

Change: add_field
Target: User.java::User
Files affected: 3
Patches: 5

PATCHES:

  User.java
    [45-44] Add field 'email' (String)
    [98-97] Add getter for 'email'
    [99-98] Add setter for 'email'

  user-form.jsp
    [67-66] Add form field for 'email'

  migration.sql
    [10-9] Add column 'EMAIL' to 'USERS'

═══════════════════════════════════════════════════════════
```

## rename & remove — examples

```bash
# rename
patch.py --db .wicked/patch-symbols.db rename "User.java::User" --old status --new userStatus
patch.py --db .wicked/patch-symbols.db rename "Order.java::Order" --old date --new orderDate -o "$PATCH_OUT/patches.json"

# remove
patch.py --db .wicked/patch-symbols.db remove "User.java::User" --field legacyStatus
patch.py --db .wicked/patch-symbols.db remove "Entity.java::Entity" --field oldField --verbose   # preview
```

Rename requires sources tracked in one Git repository. Only stored relationships connect types;
matching names alone do not authorize editing a different type. Before returning patches, rename
checks the proposed result for old dot-attribute reads in Git-classified tracked text, including
common snake/camel/Pascal spellings and get/set/is accessor names. In Python it also checks literal
string subscript keys, including `asdict(obj)["field"]` and `obj.__dict__["field"]`; mapping
`get`/`pop`/`setdefault` keys, membership tests and mapping patterns; and literal
`getattr`/`hasattr`/`setattr`/`delattr` and `attrgetter`/`itemgetter` accesses. Python literal
accesses match the requested field spelling and its snake_case spelling exactly and
case-sensitively: renaming `status` does not match `"Status"`. Subscripts in annotations,
explicitly imported `typing`/`typing_extensions` constructs (including import aliases),
qualified typing constructs, and builtin `list`/`dict`/`tuple`/`type`/`set` generics are not
mapping reads. Their annotation/type strings are preserved; runtime defaults and right-hand
expressions on the same line still receive edits and coverage checks. Python dot edits use
actual attribute-name source spans, including attributes inside f-string expressions; dotted
annotation/type string literals are never rewritten. Within selected scope, COMMENT tokens and
actual class docstrings and docstrings of functions within classes also update contiguous dotted
field names, including conditional methods and nested helpers. These edits
combine with declaration or attribute edits on the same line; a `#` inside a string is not a
comment. Comments outside selected scope retain the existing coverage checks. Module and
free-function docstrings retain the ordinary preserved-string behavior. Other runtime dotted
strings such as `"job.status"` are
preserved with `Rename warning: preserved dotted string at <path>:<line> (<old_name>); review manually`,
including multiline strings and f-string literal text. Prose with a space or newline between
the dot and name does not trigger this warning. A known unresolved static access such as
`attrgetter("job.status")` still refuses in a related file and warns in an unrelated file.
Lines already covered by an access diagnostic do not receive a duplicate preserved-string warning.
Protected type text includes bytes literals and native type-alias/type-parameter annotations
supported by the current Python runtime. A file is related
when the graph plan reaches it or it names the target class, including an import. An uncovered read in
a related file refuses the rename; other matches become named `file:line` warnings for manual
review and do not authorize edits. Python class/function edits stay within the declaration
identified by its name and indexed declaration or first-decorator line, including its decorators
and excluding nested classes. Missing or ambiguous identity refuses; refresh the graph. Only
file/module targets retain whole-file scope; unsupported Python symbol kinds refuse.

In planned Python files, old `self`/`cls` reads in simple unselected classes can become warnings
when they belong to a plain method's own stable receiver. Inheritance, decorated classes or
methods, captured receivers, nested scopes, and receiver reassignment retain conservative
coverage checks. This is a narrow lexical exception, not receiver type inference. Literal keys
and reflection calls do not get that exception. Runtime keys belonging to other mappings and
uncertain argument positions in unpacked calls can still require manual work. Outside explicit
annotation positions, rebinding a recognized type name makes its meaning uncertain; such
subscripts retain conservative checks. Assignment aliases and wildcard typing imports are
not resolved as type constructs.
Multiline, escaped and expression-free f-string literals are checked using Python syntax.
All required or related Python must parse on the current runtime, including file/module targets
and Python files related to a non-Python target. Parse failures, including AST recursion limits,
refuse; other unparseable Python is reported as not scanned.

Comments and line continuations between the dot and name do not hide a read. A refusal exits
nonzero with zero patches and applies nothing. A new output
path is left absent. If the requested output already exists, it and its manifest are replaced
with an error record containing zero patches; `apply` rejects that record, including in dry-run.

The relevance check is conservative and does not establish type identity, follow aliases or
custom wrappers for access functions, or analyze dynamically computed names. The named syntax
forms above are checked; this is not complete Python data-flow analysis. Review warnings before applying:
unlinked matches and undecodable text were not verified. Git's binary classification,
including `.gitattributes`, selects the text to check;
detected unrelated binary assets are excluded. UTF-8 and BOM-marked UTF-16/UTF-32 are checked
when classified as text. Unrelated paths that cannot safely be scanned—including tracked
symlinks, submodules, symlinked directories, missing or sparse-excluded files, index conflicts,
and unreadable or undecodable text—are skipped with named `not scanned` warnings. The rename
source, every planned file, and every proposed edit must remain tracked, regular, contained,
and readable: the same conditions on those paths refuse, as do binary required inputs.
The scan expects a stable checkout; it does not lock files against concurrent edits or
filesystem replacement.

## apply — workflow & patches-file schema

```bash
# 1. Generate patches and save
patch.py --db .wicked/patch-symbols.db add-field SYMBOL --name foo --type String -o "$PATCH_OUT/patches.json"

# 2. Review the patches
cat "$PATCH_OUT/patches.json"

# 3. Load the JSON and check counts. Safety checks run only during apply.
patch.py apply "$PATCH_OUT/patches.json" --dry-run

# 4. Apply for real
patch.py apply "$PATCH_OUT/patches.json"
```

Patches file format:

```json
{
  "change_type": "add_field",
  "target": "User.java::User",
  "files_affected": ["User.java"],
  "patch_count": 1,
  "generated_at": "2024-01-15T10:30:00",
  "patches": [
    {
      "file": "User.java",
      "line_start": 45,
      "line_end": 44,
      "old": "",
      "new": "    private String email;",
      "description": "Add field 'email'"
    }
  ]
}
```

## Language & type reference

### Supported languages

| Extension | Features |
|-----------|----------|
| `.java` | JPA @Column, getters/setters, validation |
| `.py` | SQLAlchemy, Pydantic, dataclass |
| `.ts`, `.js` | TypeORM, interfaces, types |
| `.jsp` | Spring form tags, EL expressions |
| `.sql` | ALTER TABLE (PostgreSQL, Oracle, MySQL, SQL Server) |

### Type mappings

Generic types are automatically mapped per language:

| Generic | Java | Python | TypeScript | SQL |
|---------|------|--------|------------|-----|
| `string` | String | str | string | VARCHAR(255) |
| `integer` | Integer | int | number | INTEGER |
| `boolean` | boolean | bool | boolean | BOOLEAN |
| `date` | LocalDate | date | Date | DATE |
| `datetime` | LocalDateTime | datetime | Date | TIMESTAMP |
| `decimal` | BigDecimal | Decimal | number | DECIMAL(18,2) |

### SQL dialect support

The generator reads dialect metadata first, then checks the SQL, defaulting to PostgreSQL.

```sql
-- PostgreSQL (default)
ALTER TABLE users ADD COLUMN email VARCHAR(255);

-- Oracle
ALTER TABLE users ADD (email VARCHAR2(255));

-- MySQL
ALTER TABLE users ADD COLUMN email VARCHAR(255);

-- SQL Server
ALTER TABLE users ADD email NVARCHAR(255);
```
