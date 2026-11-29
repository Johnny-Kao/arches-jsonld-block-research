"""Second-wave isolated candidates; retain first-wave fixes unchanged."""
import runpy
import sys
from pathlib import Path

variant = sys.argv[1]
if variant in ("baseline", "AR-01", "AR-02", "AR-15"):
    runpy.run_path(str(Path(__file__).with_name("apply_candidate.py")))
    sys.exit(0)

date_utils = Path("arches/app/utils/date_utils.py")
datatypes = Path("arches/app/datatypes/datatypes.py")
time_filter = Path("arches/app/search/components/time_filter.py")
rdf_reader = Path("arches/app/utils/data_management/resources/formats/rdffile.py")

def replace(path, old, new):
    source = path.read_text()
    assert source.count(old) == 1, (path, old)
    path.write_text(source.replace(old, new, 1))

if variant == "AR-04":
    # Preserve library default factors, including combined uncertainty (2).
    import re
    source = date_utils.read_text()
    source, count = re.subn(r"(object\.(?:\w+_ua|ua))\._get_multiplier\(\)", r"self.get_multiplier(\1)", source)
    assert count == 10, count
    date_utils.write_text(source)
    replace(date_utils, "    def get_fuzzy_padding(self, object):", """    def get_multiplier(self, ua):
        # Node configuration scales the existing EDTF multiplier.
        if ua.is_uncertain and ua.is_approximate:
            scale = self.multiplier_if_both
        elif ua.is_uncertain:
            scale = self.multiplier_if_uncertain
        else:
            scale = self.multiplier_if_approximate
        return scale * ua._get_multiplier()

    def get_fuzzy_padding(self, object):""")
elif variant == "AR-12":
    # Existing dynamic string mapping has a keyword subfield; do not change mappings.
    source = time_filter.read_text()
    start = source.index("                if date_nodeid:\n")
    end = source.index("                temporal_query.should(Nested(path=\"dates\", query=date_query))", start)
    block = source[start:end]
    assert "                else:\n" in block
    first, second = block.split("                else:\n", 1)
    second = "\n".join(line[4:] if line.startswith("    ") else line for line in second.split("\n"))
    anchor = "                temporal_query.should(\n"
    assert anchor in second
    second = second.replace(anchor, """                if date_nodeid:
                    date_ranges_query.filter(
                        Term(field="date_ranges.nodeid.keyword", term=date_nodeid)
                    )
"""+anchor, 1)
    source = source[:start] + first + second + source[end:]
    start = source.index("                if date_nodeid:\n", source.index("            else:\n                date_query = Bool()"))
    end = source.index("                temporal_query.should(Nested(path=\"dates\", query=date_query))", start)
    block = source[start:end]
    first, second = block.split("                else:\n", 1)
    second = "\n".join(line[4:] if line.startswith("    ") else line for line in second.split("\n"))
    assert anchor in second
    second = second.replace(anchor, """                if date_nodeid:
                    date_ranges_query.filter(
                        Term(field="date_ranges.nodeid.keyword", term=date_nodeid)
                    )
"""+anchor, 1)
    time_filter.write_text(source[:start] + first + second + source[end:])
elif variant == "AR-13":
    replace(date_utils, """            num_length = len(str(object._precise_year()))
            sig_digits = str(object._precise_year())[0 : int(object.precision)]
            padding = num_length - int(object.precision)
            dr.lower = dr.lower_fuzzy = self.to_sortable_date(
                year=(sig_digits + ("0" * padding))
            )
            dr.upper = dr.upper_fuzzy = self.to_sortable_date(
                year=(sig_digits + ("9" * padding)), month=12, day=31
            )""", """            year = object._precise_year()
            digits = str(abs(year))
            precision = int(object.precision)
            padding = max(len(digits) - precision, 0)
            sig_digits = digits[:precision]
            lower = int(sig_digits + ("0" * padding))
            upper = int(sig_digits + ("9" * padding))
            if year < 0:
                lower, upper = -upper, -lower
            dr.lower = dr.lower_fuzzy = self.to_sortable_date(year=lower)
            dr.upper = dr.upper_fuzzy = self.to_sortable_date(
                year=upper, month=12, day=31
            )""")
elif variant == "AR-16":
    # Preserve original lexical EDTF and parser's unknown sentinel; omit it only
    # from numeric index/query fields. Known endpoint still participates in search.
    source = datatypes.read_text()
    start = source.index("class EDTFDataType")
    end = source.index("\nclass ", start+1)
    body = source[start:end]
    body = body.replace("if edtf.lower is not None:", "if edtf.lower not in (None, \"unknown\"):", 1)
    body = body.replace("if edtf.lower_fuzzy is not None:", "if edtf.lower_fuzzy not in (None, \"unknown\"):", 1)
    body = body.replace("if edtf.upper_fuzzy is not None:", "if edtf.upper_fuzzy not in (None, \"unknown\"):", 1)
    old = '''                document["date_ranges"].append(
                    {
                        "date_range": dr,
                        "nodegroup_id": nodegroup_id,
                        "nodeid": nodeid,
                        "provisional": provisional,
                    }
                )'''
    assert body.count(old) == 1
    body = body.replace(old, "                if dr:\n" + "\n".join("    "+line for line in old.splitlines()), 1)
    body = body.replace('operators = {"gte": edtf.lower, "lte": edtf.upper}', '''operators = {
                        "gte": None if edtf.lower == "unknown" else edtf.lower,
                        "lte": None if edtf.upper == "unknown" else edtf.upper,
                    }''',1)
    datatypes.write_text(source[:start]+body+source[end:])
elif variant == "AR-18":
    replace(datatypes, """                if valid and valid_date_format == "%Y-%m-%d":
                    literal_datatype = XSD.date""", """                if valid:
                    literal_datatype = {
                        "%Y": XSD.gYear,
                        "%Y-%m": XSD.gYearMonth,
                        "%Y-%m-%d": XSD.date,
                    }.get(valid_date_format, XSD.dateTime)""")
    replace(rdf_reader, 'clss == "http://www.w3.org/2001/XMLSchema#dateTime"', '''clss in (
                        "http://www.w3.org/2001/XMLSchema#dateTime",
                        "http://www.w3.org/2001/XMLSchema#date",
                        "http://www.w3.org/2001/XMLSchema#gYear",
                        "http://www.w3.org/2001/XMLSchema#gYearMonth",
                    )''')
elif variant == "AR-19":
    replace(datatypes, '''        value = None if value == "" else value
        if value is not None:
            if isinstance(value, list):''', '''        value = None if value == "" else value
        if value is None:
            return None
        if value is not None:
            if isinstance(value, list):''')
else:
    raise ValueError(variant)
