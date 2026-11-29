"""Apply exactly one candidate to disposable upstream checkout; fail on source drift."""
import sys
from pathlib import Path

variant = sys.argv[1]

def replace(path, old, new):
    p = Path(path)
    src = p.read_text()
    if src.count(old) != 1:
        raise RuntimeError(f"Expected unique source anchor in {path}")
    p.write_text(src.replace(old, new, 1))

if variant == "AR-01":
    replace(
        "arches/app/datatypes/datatypes.py",
        '            else:\n                dr = {}\n                if edtf.lower_fuzzy is not None:',
        '''            if edtf.lower == edtf.upper:
                if edtf.lower is not None and (
                    edtf.lower_fuzzy != edtf.lower or edtf.upper_fuzzy != edtf.upper
                ):
                    dr = {}
                    if edtf.lower_fuzzy is not None:
                        dr["gte"] = edtf.lower_fuzzy
                    if edtf.upper_fuzzy is not None:
                        dr["lte"] = edtf.upper_fuzzy
                    document["date_ranges"].append(
                        {
                            "date_range": dr,
                            "nodegroup_id": nodegroup_id,
                            "nodeid": nodeid,
                            "provisional": provisional,
                        }
                    )
            else:
                dr = {}
                if edtf.lower_fuzzy is not None:''',
    )
elif variant == "AR-02":
    replace(
        "arches/app/utils/date_utils.py",
        '''            elif (
                date.day is not None and int(date.day) >= 29 and upper_fuzzy.month == 2
            ):
                day = self.calculate_upper_day(fuzzy_year, upper_fuzzy.month)
''',
        "",
    )
elif variant == "AR-15":
    replace(
        "arches/extensions/vue_components/src/arches_vue_components/widgets/DatePickerWidget/components/DatePickerWidgetEditor.vue",
        "    return new Date(year, month, day);",
        """    const localDate = new Date(0);
    localDate.setFullYear(year, month, day);
    localDate.setHours(0, 0, 0, 0);
    return localDate;""",
    )
elif variant != "baseline":
    raise ValueError(variant)
