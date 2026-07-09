"""Mind-map assembly (flat nodes → tree/mermaid/markdown) is pure logic."""

from app.generation.mindmap import build_mindmap


def _nodes():
    return [
        {"id": "n1", "parent_id": "", "label": "Fridge Guide"},
        {"id": "n2", "parent_id": "n1", "label": "Ice & Water"},
        {"id": "n3", "parent_id": "n1", "label": "Temperature"},
        {"id": "n2a", "parent_id": "n2", "label": "Prime the filter"},
    ]


def test_tree_structure_from_flat_nodes():
    mm = build_mindmap("Fridge Guide", _nodes())
    tree = mm["tree"]
    assert tree["label"] == "Fridge Guide"
    labels = {c["label"] for c in tree["children"]}
    assert labels == {"Ice & Water", "Temperature"}
    ice = next(c for c in tree["children"] if c["label"] == "Ice & Water")
    assert ice["children"][0]["label"] == "Prime the filter"


def test_mermaid_and_markdown_render():
    mm = build_mindmap("Fridge Guide", _nodes())
    assert mm["mermaid"].startswith("mindmap")
    assert "root((Fridge Guide))" in mm["mermaid"]
    assert mm["markdown"].startswith("# Fridge Guide")
    assert "- Ice & Water" in mm["markdown"]


def test_multiple_roots_wrapped_in_title():
    nodes = [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}]
    tree = build_mindmap("Doc", nodes)["tree"]
    assert tree["label"] == "Doc"
    assert {c["label"] for c in tree["children"]} == {"A", "B"}


def test_cycle_is_broken():
    nodes = [
        {"id": "a", "parent_id": "b", "label": "A"},
        {"id": "b", "parent_id": "a", "label": "B"},
    ]
    # Should not infinite-loop; both become reachable without repetition.
    mm = build_mindmap("Doc", nodes)
    assert mm["title"] == "Doc"


def test_mermaid_labels_sanitised():
    nodes = [{"id": "n1", "label": "Root (v2) [beta]"}]
    mm = build_mindmap("T", nodes)
    assert "(" not in mm["mermaid"].split("root((")[1].split("))")[0]
