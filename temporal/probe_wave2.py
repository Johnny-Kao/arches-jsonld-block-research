"""Assert second-wave native diagnostics and additional controls."""
import os
from pathlib import Path

# Reuse the original real parser, datatype, ES9 scratch index, and query probes.
exec(compile(Path("../temporal/probe.py").read_text(), "../temporal/probe.py", "exec"))

def expected_change(id, actual, expected):
    assert (actual == expected) == (variant in (id, "combined")), (id, actual, expected, variant)

d = report["AR-04"]
assert d["default_uncertain"] == [19840101, 19841231, 19830101, 19851231]
assert d["default_both"] == [19840101, 19841231, 19820101, 19861231]
expected_change("AR-04", d["custom_uncertain"], [19840101, 19841231, 19810101, 19871231])
expected_change("AR-04", d["custom_both"], [19840101, 19841231, 19740101, 19941231])
expected_change("AR-04", d["custom_zero"], [19840101, 19841231, 19840101, 19841231])
for value, config, control in [
    ("2004-06-(11)~", {"multiplier_if_approximate": 3}, [20040611, 20040611, 20040608, 20040614]),
    ("2004?-06-11", {"multiplier_if_uncertain": 3}, [20040611, 20040611, 20010611, 20070611]),
]:
    expected_change("AR-04", bounds(value, **config), control)

d = report["AR-12"]
assert d["all_nodes"] == ["span"]
assert d["different_node"] == []
expected_change("AR-12", d["selected_node"], ["span"])

d = report["AR-13"]
assert d["y17101e4p3"] == [1710000000101, 1719999991231, 1710000000101, 1719999991231]
assert d["y-17e7"] == [-1699999999899, -1699999998769, -1699999999899, -1699999998769]
expected_change("AR-13", d["y-17101e4p3"], [-1719999989899, -1709999998769, -1719999989899, -1709999998769])

for i in (0, 1):
    d = report[f"AR-16-{i}"]
    expected_change("AR-16", d["http_status"], 201)
    if variant in ("AR-16", "combined"):
        assert len(d["document"]["dates"]) == 1
        assert len(d["document"]["date_ranges"][0]["date_range"]) == 1
        assert document(d["value"])[1]["value"] == d["value"]
        q = Bool()
        datatype.append_search_filters({"op":"overlaps","val":d["value"]}, SimpleNamespace(pk=node),q,None)
        assert "unknown" not in json.dumps(q.dsl)
assert report["AR-16-2"]["http_status"] == 201

d = report["AR-18"]
assert d[2]["ill_typed"] is False and d[3]["ill_typed"] is False
expected_change("AR-18", [x["datatype"].split("#")[-1] for x in d[:2]], ["gYear","gYearMonth"])
# RDFLib does not validate every XSD type; use libxml2's schema validator.
from lxml import etree

def schema_valid(row):
    kind = row["datatype"].split("#")[-1]
    schema = etree.XMLSchema(etree.XML(
        f'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
        f'<xs:element name="value" type="xs:{kind}"/></xs:schema>'
    ))
    element = etree.Element("value")
    element.text = row["lexical"]
    return schema.validate(element)

expected_change("AR-18", [schema_valid(x) for x in d[:2]], [True, True])
assert all(schema_valid(x) for x in d[2:])
if variant in ("AR-18", "combined"):
    assert all(x["ill_typed"] is not True for x in d[:2])
    assert [x["lexical"] for x in d[:2]] == ["1850", "1850-06"]

expected_change("AR-19", report["AR-19"], None)
if variant in ("AR-19", "combined"):
    assert DateDataType().transform_value_for_tile("", dateFormat="YYYY-MM-DD") is None
    assert DateDataType().transform_value_for_tile("1850", dateFormat="YYYY") == "1850"

print("WAVE2_ASSERTIONS_PASS", variant, flush=True)
