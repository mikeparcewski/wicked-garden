# Garden data contracts

Choose the check that matches the file. The script output checker scans every JSON file
in this directory, including formats whose readers live elsewhere.

## Files you create

| Contract | When to use it | How to check it |
|---|---|---|
| [Pack manifest](wicked-pack.schema.json) | `wicked-pack.json` with `spec: 1` for skills, or `spec: 2` for extensions including editors. | Run `wicked-garden pack check <directory>` against the directory containing the manifest. The [pack checker](../scripts/pack/check.py) also inspects entries and files. |
| [Build guide](build-guide.v1.json) | A repository’s `.wicked/build-guide.json` with `version: 1`. | See [the guide checker](../scripts/build_guide/check.py) and [its tests](../tests/build_guide/test_build_guide_check.py). |
| [Campaign plan](campaign-recon.schema.json) | A campaign inventory and ordered checks. Versions 1 and 2 are supported. Version 2 adds isolation information and changes handling of desktop steps. | Compare a plan with [the example validations](../tests/qe/test_campaign_recon_schema.py). This checks the plan’s structure. Run its scenarios separately. |

## Script output

[assert_contracts.json](assert_contracts.json), [health_probe.json](health_probe.json) and
[plugin_status.json](plugin_status.json) describe JSON responses from scripts. From the source root,
try the [contract checker](../scripts/platform/observability/assert_contracts.py).

```sh
python3 scripts/platform/observability/assert_contracts.py --health-check
```

This prints a sample record. To discover and invoke matching scripts, replace `--health-check`
with `--json`. The checker attempts to persist each result. Inspect each `result` and
`violations` entry. JSON mode returns after printing the report, including when some checks
failed. In text mode a nonpassing row gives exit 1.

The checker looks for a Python script with the same filename stem. This version has no matching
`plugin_status.py`. It can also report `malformed` and a missing script for the standalone
formats above. That finding concerns the lookup. Use the relevant reader to assess your data.
