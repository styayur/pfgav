"""Index record-level provenance; never copy the original photos or notice text."""
import json
from license_scan import git


def records(name, root, sha):
    if name == "Entomarium":
        data = git(root, "show", sha + ":data/derived/media.jsonl")
        for line in data.splitlines():
            row = json.loads(line)
            license_info = row["license"]
            url = row.get("source_page_url")
            credit = row.get("attribution", {}).get("credit_text")
            eligible = (url and license_info.get("redistributable") is True
                        and license_info.get("code") in {"cc0", "cc-by"}
                        and (not license_info.get("attribution_required") or credit))
            yield dict(id=row["media_id"], source=url, terms=license_info.get("url"),
                       attributionPresent=bool(credit), disposition="VERIFY_SOURCE" if eligible else "HOLD")
    elif name == "OPin":
        data = json.loads(git(root, "show", sha + ":docs/data/opportunities.json"))
        for row in data["items"]:
            yield dict(id=row["id"], source=row["source"]["canonical_url"],
                       evidenceFields=len(row["verification"]["field_evidence"]),
                       terms="NOASSERTION", disposition="LINK_ONLY_PENDING_RIGHTS")
    else:
        raise ValueError("unsupported record schema")
