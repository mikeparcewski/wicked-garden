"""The J6 v3 prompts, cards and contract are the proof's frozen files, byte for byte (DES-j6-build G2).

``PROOF`` below and ``scripts/domain/SHA256SUMS`` hold the hashes the proof froze (``proof-v3/FROZEN.sha256`` and its ``frozen/``
tree) and the prose calibration's three prompts (DES-j6-build §6: ``prose_v2`` as ``prose.txt``, check v2, repair). A change to any of these files is a change to the calibrated pipeline, so it changes this list on purpose.
"""
import ast
import hashlib
import os

HERE = os.path.join(os.path.dirname(__file__), "..", "..", "scripts", "domain")


# The proof's own hashes, copied from its records, never from this repository: ``proof-v3/FROZEN.sha256`` (check_C6,
# confirm_R, facts_cobol_R, cards/cobol.md), ``sha256sum`` over ``proof-v3/frozen/`` (extract, repair, repair_m,
# cards/generic.md, contract.json) and over the prose calibration's ``prose-cal/prompts/`` (prose_v2 as prose.txt,
# prose_check, prose_repair). A file here that drifts from the proof fails, whatever SHA256SUMS says.
PROOF = {
    # garden#1548 (DES-1548, coord-approved): the checker judges a `concern` on its own; the proof froze b11016de9cad.
    "prompts/check_C6.txt": "fd2bddbf5ebeafefec37f49f69c712335bd597380bcc288f4f32b8c4eebf0beb",
    "prompts/confirm_R.txt": "6db2cf9db957219278812367e185e966b57669498f37cf77964ae56e13185603",
    "prompts/facts_cobol_R.txt": "ba4ae3dd8041ef9a3ca9002f157a4c39d7d547edc5ef98f5fae6545367cef36c",
    # garden#1548 (DES-1548, coord-approved): record updates on the M7 line, trap 8 states the branch plus a concern; the proof froze 4523328d4ada.
    "cards/cobol.md": "a29d75f95dc7e50e19e50d05484beb099d9908509da7078bf1c08a17249e44f5",
    # garden#1548 (DES-1548, coord-approved): rules 8, 11 and 12 and the `concerns` output; the proof froze 1a7f851637be.
    "prompts/extract.txt": "49304de375db25116a19a01d8b5fe599288fd262b79ceab39ba498987ae92465",
    "prompts/repair.txt": "645889df305eb27e1fb6286632269bd0907e6de946da12707ea42e9f03dd4234",
    "prompts/repair_m.txt": "62779b9799c402a3c46c0a4858e5637544a7e27060093f145f8cf7cf50cd69b1",
    "cards/generic.md": "f1d2d08d5059d2cc1d1af53460d299f900e5b757aa225bd030a80d1a09e9c763",
    # garden#1548 (DES-1548, coord-approved): the derived kind counts a record update; statements carry concerns; the proof froze 6657f142ea3d.
    # garden#1767: contract text: both forms are valid; #1548 froze 8a2be4460ac7.
    "contract.json": "bc175072638d93ca730ab77771afe3ec9377177e42870d82d38ac411048ee951",
    # garden#1599 (DES-1599, coord-approved): each DETAIL carries its own kind, the housekeeping list is spelled out, a business RULE cites only business statements; the proof froze 00ddf9bf9ccb.
    # garden#1545 (DES-1545-t18 B-min, coord-approved): every business sentence cites only business statements, a lookup, a re-read or a write of
    # values set elsewhere that only handles its status is housekeeping, and a mixed DETAIL is split in two (garden#1607); #1599 froze f9514b6ba567.
    "prompts/prose.txt": "7bb6858e8f08d4269fb3469f6499d271485d99270d695022934ff6a2c84a224c",
    "prompts/prose_check.txt": "391d74b3a88ca2bbeca6c13f331a088b8eed2e37a4c8ed8354c7ba7a889e8ce2",
    "prompts/prose_repair.txt": "1b2f5d4f5788a263a5d9d29fdad0fc3732446b50aee015de207c79edba06edaa",
}


def test_every_frozen_file_matches_the_proofs_own_hash():
    for rel, digest in PROOF.items():
        with open(os.path.join(HERE, rel), "rb") as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == digest, rel
    with open(os.path.join(HERE, "SHA256SUMS")) as fh:
        assert {line.split()[1]: line.split()[0] for line in fh if line.strip()} == PROOF


def test_every_prompt_the_pipeline_reads_is_listed():
    with open(os.path.join(HERE, "SHA256SUMS")) as fh:
        listed = {line.split()[1] for line in fh if line.strip()}
    on_disk = {f"prompts/{f}" for f in os.listdir(os.path.join(HERE, "prompts"))}
    on_disk |= {f"cards/{f}" for f in os.listdir(os.path.join(HERE, "cards"))}
    assert on_disk | {"contract.json"} == listed



# garden#1610: the host code that decides what is stated, pinned with the store.HOST it was last judged under. A change
# to one of these files fails below until it is re-pinned. The rule: if the change alters what a run states (an M
# check, what a prompt shows, what counts as accounted, the answer parsing, the reuse, the rendered or stored text),
# bump store.HOST in the same change, so a store the old code stated says it was made by an earlier pipeline version
# (garden#1601); if it does not, re-pin and leave HOST. Hashes are over LF line endings, whatever the checkout does.
HOST_AT = 1
HOST_PIN = {
    "batches.py": "e12ea59b3b76505a076836ece4cc3b38aff6e144cbf06e49eff6893630d847ed",
    "check.py": "21a7f21aa6c2cd47e4180ff9d8ad4ff106124315c5638e5b2ddc3b9006b39487",
    "cobol_ctx.py": "7c7619ffae25d6283a2f73b55916a72e279e32df3e9a0397978d7690a7e01631",
    "cobol_flow.py": "ef4c5c187d5d2e085c6e6b624d87416a51411d69326acce3e2a357ff550f6ac7",
    "defs.py": "f75d02b1a6dbd5e2d4407e41362737be86669ea3b0ca5855dd95c78cfca8a492",
    "extract.py": "279a4fd54fc2f41d0f3510297f785c9fbf16b8dc3c858b669ecb599c31a2c673",
    "graph.py": "a9da8c6ff0f67254b093db2a55b5278d7c1c28725ba85364b4d2f3c9bd069122",
    "lookup.py": "5e74882951afc4ccdb33a67b91d49231ead539a6f9758efaf159bad2c09742bf",
    "model_calls.py": "7f8faf74fe287d2e0c027eadc995f43d867a11fb7411ed766cc533a5e050b7a4",
    "r_stage.py": "f3ab2028650c236e99002fa5a5547eb40cac8105fdae5336c867c2ba8879689b",
    "reach.py": "52861ef241e965193704c9bf9f39674e3c362df937b6a1deb46df7223e8d7ab8",
    "render.py": "17335e132b454b675b55f2ba0630a4da50d1e4f19443cf2d4a02ed924cf7b310",
    "run.py": "51bb7cf12b9d33cc95132690bff72bfc4b7d0a03b3ac4b462ad366a3abcef50c",
    "scope.py": "a7471fb2959c39bda793cabf1fe6c9f66b37691efa4bef2d5b5ef64dec5df388",
    "scope_config.json": "6dfd5940bb3750adf4a3f1742b57571bb66b52a809ce2fbc7031e95a198f8c49",
    "store.py": "cb3b49f2e7ea4ae6fb5c7283bd2c9577fda457794d27359782ffb696dc93e020",
    "union.py": "c1a4e4efb3d7492868cb55321b0c9d901f7cb3e1fcffc02e8fdb57bbc2a60230",
}
# garden#1625: the host code that decides what the prose says, pinned with the store.PROSE_HOST it was last judged
# under. The same rule: if the change alters what the prose says (the grouping, the housekeeping move, the repair
# guards, what a sentence may cite), bump store.PROSE_HOST; if not, re-pin and leave it.
PROSE_HOST_AT = 1
PROSE_HOST_PIN = {
    "prose.py": "c003eb92cad9bdab5c975d44b650f602ffbf4ad86ea2606393981673a4c24739",
}
# round 1 on garden#1628: the host files above that the prose also runs through (every package module prose.py
# imports, and run.prose_for), each pinned once in HOST_PIN. A change to one is judged for both counters.
PROSE_SHARED = {"model_calls.py", "render.py", "run.py"}
# every other file of the package, and why it neither states nor writes the prose: a new module must be put in a list
NOT_STATING = {
    "__init__.py": "the package marker",
    "followups.py": "the follow-up list, made again from the stored model on every run",
    "validate_domain_model.py": "the schema check of the exported model",
}


def _lf_sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()


def test_a_changed_host_stating_check_is_judged_for_a_host_bump():
    from domain import store
    assert set(HOST_PIN) == set(store.HOST_FILES)
    on_disk = {f for f in os.listdir(HERE) if f.endswith(".py") or f == "scope_config.json"}
    lists = (set(HOST_PIN), set(PROSE_HOST_PIN), set(NOT_STATING))
    twice = {f for f in on_disk if sum(f in x for x in lists) > 1}
    assert not twice, f"judged in more than one list: {sorted(twice)}"
    assert on_disk == set(HOST_PIN) | set(PROSE_HOST_PIN) | set(NOT_STATING), (
        f"not judged: {sorted(on_disk - set(HOST_PIN) - set(PROSE_HOST_PIN) - set(NOT_STATING))}; put each in "
        "store.HOST_FILES (and HOST_PIN), store.PROSE_HOST_FILES (and PROSE_HOST_PIN) or NOT_STATING with its reason")
    changed = {rel: _lf_sha(os.path.join(HERE, rel)) for rel, digest in HOST_PIN.items()
               if _lf_sha(os.path.join(HERE, rel)) != digest}
    shared = sorted(set(changed) & PROSE_SHARED)
    assert not changed and store.HOST == HOST_AT, (
        f"host stating code changed: {changed}; store.HOST is {store.HOST}, HOST_AT {HOST_AT}. If the change alters what "
        "a run states, bump store.HOST (garden#1610); either way, set HOST_AT to it and re-pin HOST_PIN here"
        + (f". The prose runs through {shared} too: if the change alters what the prose says, bump store.PROSE_HOST "
           "and set PROSE_HOST_AT to it (garden#1625)" if shared else ""))


def test_a_changed_host_prose_check_is_judged_for_a_prose_host_bump():
    from domain import store
    assert set(PROSE_HOST_PIN) == set(store.PROSE_HOST_FILES)
    assert PROSE_SHARED <= set(HOST_PIN)
    imported = set()
    for rel in PROSE_HOST_PIN:
        with open(os.path.join(HERE, rel), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "domain":
                imported |= {f"{a.name}.py" for a in node.names}
            elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("domain."):
                imported.add(node.module.split(".", 1)[1].split(".")[0] + ".py")
    assert imported <= PROSE_SHARED | set(PROSE_HOST_PIN), (
        f"the prose runs through {sorted(imported - PROSE_SHARED - set(PROSE_HOST_PIN))}: add it to PROSE_SHARED")
    changed = {rel: _lf_sha(os.path.join(HERE, rel)) for rel, digest in PROSE_HOST_PIN.items()
               if _lf_sha(os.path.join(HERE, rel)) != digest}
    assert not changed and store.PROSE_HOST == PROSE_HOST_AT, (
        f"host prose code changed: {changed}; store.PROSE_HOST is {store.PROSE_HOST}, PROSE_HOST_AT {PROSE_HOST_AT}. If "
        "the change alters what the prose says, bump store.PROSE_HOST (garden#1625); either way, set PROSE_HOST_AT to it "
        "and re-pin PROSE_HOST_PIN here")


def test_a_crlf_checkout_of_an_unchanged_host_file_matches_its_pin(tmp_path):
    # round 1 on garden#1624: a Windows checkout (core.autocrlf) must not read as a changed host check
    with open(os.path.join(HERE, "check.py"), "rb") as fh:
        crlf = fh.read().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    (tmp_path / "check.py").write_bytes(crlf)
    assert _lf_sha(str(tmp_path / "check.py")) == HOST_PIN["check.py"]
