"""Compose independent candidates; share the EDTF index code between AR-01/16."""
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
for variant in ("AR-02", "AR-04", "AR-12", "AR-13", "AR-15", "AR-16", "AR-18", "AR-19"):
    subprocess.run([sys.executable, str(root / "apply_wave2.py"), variant], check=True)

path = Path("arches/app/datatypes/datatypes.py")
source = path.read_text()
start = source.index("        def add_date_to_doc(document, edtf):", source.index("class EDTFDataType"))
end = source.index("        # update the indexed tile value", start)
source = source[:start] + '''        def add_date_to_doc(document, edtf):
            metadata = {
                "nodegroup_id": nodegroup_id,
                "nodeid": nodeid,
                "provisional": provisional,
            }
            exact = edtf.lower == edtf.upper
            if exact and edtf.lower not in (None, "unknown"):
                document["dates"].append({"date": edtf.lower, **metadata})

            if not exact or (
                edtf.lower_fuzzy != edtf.lower or edtf.upper_fuzzy != edtf.upper
            ):
                dr = {}
                for operator, bound in (
                    ("gte", edtf.lower_fuzzy),
                    ("lte", edtf.upper_fuzzy),
                ):
                    if bound not in (None, "unknown"):
                        dr[operator] = bound
                        if not exact:
                            document["dates"].append({"date": bound, **metadata})
                if dr:
                    document["date_ranges"].append({"date_range": dr, **metadata})

''' + source[end:]
path.write_text(source)
