import argparse
import itertools
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUP = ROOT / "Instacart_Retail_Intelligence.original.pbix"
PAGE = "027a9d07dc1760ce81de"

CARDS = {
    "caa02502d002d008ac1b": ("PRODUCT_ID", "Total Products"),
    "22c58bba86346a06db17": ("DEPARTMENT_NAME", "Total Departments"),
    "05f8b6707508a61be750": ("AISLE_ID", "Total Aisles"),
}
CHART = "71edf74950112be73ab9"
HEADING = "c72ba9ce7f7a44dc98e1"
SLICER = "a0f65d901c774b5b92e3"


def literal(value):
    return {"expr": {"Literal": {"Value": value}}}


def color(value):
    return {"solid": {"color": literal(f"'{value}'")}}


def query(visual):
    return visual["visual"]["query"]


def configure(visual, title, label, position):
    visual["position"] = position
    settings = visual["visual"]
    settings.pop("objects", None)
    settings["visualContainerObjects"] = {
        "title": [{"properties": {
            "show": literal("true"),
            "text": literal(f"'{title}'"),
        }}],
        "background": [{"properties": {
            "show": literal("true"),
            "color": color("#FFFFFF"),
            "transparency": literal("0D"),
        }}],
        "border": [{"properties": {
            "show": literal("true"),
            "color": color("#DCE5EA"),
        }}],
    }

    role = "Data" if "Data" in query(visual)["queryState"] else "Y"
    projection = query(visual)["queryState"][role]["projections"][0]
    aggregation = projection["field"]["Aggregation"]
    # PBIR Function 2 is Count (distinct). Function 5 is CountNonNull.
    assert aggregation["Function"] == 2
    column = aggregation["Expression"]["Column"]
    projection["queryRef"] = f"Count(DIM_PRODUCT.{column['Property']})"
    projection["nativeQueryRef"] = label
    if role == "Y":
        query(visual)["queryState"]["Category"]["projections"][0]["nativeQueryRef"] = "Department"


def placement(x, y, width, height, order):
    return dict(x=x, y=y, width=width, height=height, z=order, tabOrder=order)


def visual_path(name):
    return Path("definition") / "pages" / PAGE / "visuals" / name / "visual.json"


def load_baseline():
    names = [*CARDS, CHART]
    with zipfile.ZipFile(BACKUP) as pbix:
        return {
            visual_path(name): json.loads(pbix.read(f"Report/{visual_path(name).as_posix()}"))
            for name in names
        }


def make_patch(baseline):
    visuals = {}
    for order, (name, (column, title)) in enumerate(CARDS.items()):
        path = visual_path(name)
        original = baseline[path]
        visual = json.loads(json.dumps(original))
        projection = query(visual)["queryState"]["Data"]["projections"][0]
        assert projection["field"]["Aggregation"]["Expression"]["Column"]["Property"] == column
        configure(visual, title, title, placement(48 + order * 616, 152, 592, 152, order + 2))
        visuals[path] = visual
    path = visual_path(CHART)
    visual = json.loads(json.dumps(baseline[path]))
    configure(visual, "Products by Department", "Products", placement(48, 328, 1824, 704, 5))
    visuals[path] = visual
    department = query(visual)["queryState"]["Category"]["projections"][0]
    visuals[visual_path(HEADING)] = {
        "$schema": visual["$schema"],
        "name": HEADING,
        "position": placement(48, 40, 1250, 88, 0),
        "visual": {
            "visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": [
                {"textRuns": [{"value": "Retail Overview", "textStyle": {
                    "fontFamily": "Segoe UI Semibold", "fontSize": "32pt", "color": "#142C45",
                }}]},
            ]}}]},
        },
    }
    visuals[visual_path(SLICER)] = {
        "$schema": visual["$schema"],
        "name": SLICER,
        "position": placement(1456, 40, 416, 88, 1),
        "visual": {
            "visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [department]}}},
            "objects": {
                "data": [{"properties": {"mode": literal("'Dropdown'")}}],
                "header": [{"properties": {
                    "show": literal("true"), "text": literal("'Department'"),
                }}],
            },
        },
    }
    return visuals


def validate(baseline, patch):
    for path, original in baseline.items():
        visual = patch[path]
        assert visual["name"] == path.parent.name == original["name"]
        assert visual["$schema"] == original["$schema"]
        assert visual["visual"]["visualType"] == original["visual"]["visualType"]
        assert visual["filterConfig"] == original["filterConfig"]
        assert query(visual)["sortDefinition"] == query(original)["sortDefinition"]
        for role, state in query(visual)["queryState"].items():
            assert [p["field"] for p in state["projections"]] == [
                p["field"] for p in query(original)["queryState"][role]["projections"]
            ]
    chart_category = query(baseline[visual_path(CHART)])["queryState"]["Category"]["projections"][0]
    slicer = patch[visual_path(SLICER)]
    assert query(slicer)["queryState"]["Values"]["projections"][0]["field"] == chart_category["field"]
    for path, visual in patch.items():
        assert visual["name"] == path.parent.name
        pos = visual["position"]
        assert 0 <= pos["x"] < pos["x"] + pos["width"] <= 1920
        assert 0 <= pos["y"] < pos["y"] + pos["height"] <= 1080
    for left, right in itertools.combinations((v["position"] for v in patch.values()), 2):
        assert (
            left["x"] + left["width"] <= right["x"] or right["x"] + right["width"] <= left["x"]
            or left["y"] + left["height"] <= right["y"] or right["y"] + right["height"] <= left["y"]
        )


def write_visual(path, visual):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(visual, indent=2) + "\n", encoding="utf-8")


def apply(report, baseline, patch):
    props = json.loads((report / "definition.pbir").read_text(encoding="utf-8-sig"))
    model_ref = props["datasetReference"]["byPath"]["path"]
    if not (report / model_ref / "definition.pbism").is_file():
        raise SystemExit("The report must reference the local semantic model created by Desktop.")
    page = report / "definition" / "pages" / PAGE / "page.json"
    page_definition = json.loads(page.read_text(encoding="utf-8-sig"))
    if (page_definition["width"], page_definition["height"]) != (1920, 1080):
        raise SystemExit("The source page must use the original 1920 × 1080 canvas.")
    pending = {}
    for path, visual in patch.items():
        target = report / path
        current = json.loads(target.read_text(encoding="utf-8-sig")) if target.exists() else None
        if current == visual:
            continue
        if current != baseline.get(path):
            raise SystemExit(f"Source visual differs from the original PBIX. Review {report / path}.")
        pending[path] = visual
    for path, visual in pending.items():
        backup = report / path.with_name("visual.json.retail-backup")
        if path in baseline and not backup.exists():
            shutil.copy2(report / path, backup)
        write_visual(report / path, visual)
    print(f"Applied {len(pending)} Retail Overview visual changes.")


def main():
    parser = argparse.ArgumentParser(description="Build or apply the verified Retail Overview PBIR changes.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--export", type=Path, help="Export the visual definitions to a review folder")
    mode.add_argument("--apply", type=Path, help="Apply to the .Report folder of the Desktop PBIP copy")
    args = parser.parse_args()
    baseline = load_baseline()
    patch = make_patch(baseline)
    validate(baseline, patch)
    if args.apply:
        apply(args.apply, baseline, patch)
    else:
        for path, visual in patch.items():
            write_visual(args.export / path, visual)
        print(f"Exported and checked {len(patch)} visual definitions.")


if __name__ == "__main__":
    main()
