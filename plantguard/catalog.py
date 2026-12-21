import json

def load_catalog(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    seen = set()
    for item in data:
        if item["id"] in seen:
            raise ValueError("Duplicate category ID")
        seen.add(item["id"])
    if len(data) != 38 or len({i["plant"] for i in data}) != 14:
        raise ValueError("Expected 38 categories and 14 plant types")
    return data
