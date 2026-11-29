"""Native component probes; findings are separate from infrastructure failures."""
import json
import os
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import requests
from rdflib import URIRef, Literal
from arches.app.utils.date_utils import ExtendedDateFormat
from arches.app.datatypes.datatypes import EDTFDataType, DateDataType
from arches.app.search.components.time_filter import TimeFilter
from arches.app.search.elasticsearch_dsl_builder import Query, Bool

variant = os.environ["VARIANT"]
node = str(uuid.uuid4())
other = str(uuid.uuid4())
group = str(uuid.uuid4())
datatype = EDTFDataType()
report = {}

def log(name, data):
    report[name] = data
    print(name, json.dumps(data, default=str, sort_keys=True), flush=True)

def bounds(value, **config):
    d = ExtendedDateFormat(value, **config)
    return [d.lower, d.upper, d.lower_fuzzy, d.upper_fuzzy]

def document(value, nodeid=node, config=None):
    doc = {"dates": [], "date_ranges": []}
    tile = SimpleNamespace(nodegroup_id=group, data={})
    with patch("arches.app.datatypes.datatypes.models.Node.objects.get", return_value=SimpleNamespace(config=config or {})):
        datatype.append_to_document(doc, value, nodeid, tile)
    return doc, tile.data[nodeid]

def diagnostic(name, fn):
    try:
        log(name, fn())
    except Exception as exc:
        log(name, {"error": type(exc).__name__, "message": str(exc)})

# Parser control: documented nominal day and its one-day fuzzy boundaries.
assert bounds("2004-06-11?") == [20040611, 20040611, 20040610, 20040612]
cases = [
    ("2000-01-31?", 20000201),
    ("2001-01-31?", 20010201),
    ("2000-(01)?-30", 20000229),
    ("2001-01?", 20010228),
    ("2004-06-11?", 20040612),
]
rows = [{"value": value, "expected_upper": expected, "bounds": bounds(value)} for value, expected in cases]
log("AR-02", rows)
assert all(x["bounds"][3] == x["expected_upper"] for x in rows[2:]), "month/control regression"
assert all(x["bounds"][3] == x["expected_upper"] for x in rows[:2]) == (variant in ("AR-02", "combined")), "AR-02 red/green discrepancy"

diagnostic("AR-04", lambda: {
    "default_uncertain": bounds("1984?"),
    "custom_uncertain": bounds("1984?", multiplier_if_uncertain=3),
    "default_both": bounds("1984?~"),
    "custom_both": bounds("1984?~", multiplier_if_both=5),
    "custom_zero": bounds("1984?", multiplier_if_uncertain=0),
})
diagnostic("AR-13", lambda: {v: bounds(v) for v in ["y17101e4p3", "y-17101e4p3", "y-17e7"]})
diagnostic("AR-14", lambda: {v: bounds(v) for v in ["1850", "1850-06", "1850-06-01"]})
def set_dsl():
    q = Bool()
    datatype.append_search_filters({"op": "overlaps", "val": "[1667,1668]"}, SimpleNamespace(pk=node), q, None)
    return q.dsl
diagnostic("AR-17", set_dsl)
def rdf():
    rows = []
    for value in ("1850", "1850-06", "1850-06-01", "2024-01-01 12:30:00+00:00"):
        edge = SimpleNamespace(domainnode=SimpleNamespace(ontologyclass="http://example.org/Class"), ontologyproperty="http://example.org/date")
        result = DateDataType().to_rdf({"range_tile_data": value, "d_uri": URIRef("http://example.org/resource")}, edge)
        literal = next(o for _, _, o in result if isinstance(o, Literal))
        rows.append({"value":value, "datatype":str(literal.datatype), "ill_typed":literal.ill_typed, "lexical":str(literal)})
    return rows
diagnostic("AR-18", rdf)
diagnostic("AR-19", lambda: DateDataType().transform_value_for_tile(None, dateFormat="YYYY-MM-DD"))

# Use an isolated scratch index with the relevant production field types.
# This is actual ES9 search, not a simulated evaluator. Node config only is mocked.
url = "http://localhost:9200"
index = "temporal-research-" + uuid.uuid4().hex
mapping = {"properties": {
    "dates": {"type": "nested", "properties": {
        "date": {"type":"long"}, "nodegroup_id":{"type":"keyword"},
        "nodeid":{"type":"keyword"}, "provisional":{"type":"boolean"}}},
    "date_ranges":{"type":"nested", "properties":{
        "date_range":{"type":"long_range"}, "nodegroup_id":{"type":"keyword"},
        "provisional":{"type":"boolean"}}}
}}
def req(method, path, **kwargs):
    return requests.request(method, url + path, timeout=30, **kwargs)
def put(name, doc):
    return req("PUT", f"/{index}/_doc/{name}?refresh=true", json=doc)
def search(start, end, selected=None):
    query = Query(None)
    temporal = {"fromDate":start, "toDate":end}
    if selected:
        temporal["dateNodeId"] = selected
    TimeFilter().append_dsl({"query": query}, querystring=json.dumps(temporal),
        permitted_nodegroups=[group], include_provisional=False)
    r = req("POST", f"/{index}/_search", json={"query":query.dsl["query"]})
    r.raise_for_status()
    return sorted(x["_id"] for x in r.json()["hits"]["hits"])

r = req("PUT", "/" + index, json={"mappings":mapping})
r.raise_for_status()
try:
    fuzzy, tile = document("2004-06-11?")
    precise, _ = document("2004-06-11", other)
    span, _ = document("1800/1900")
    for name, doc in [("fuzzy",fuzzy),("exact",precise),("span",span)]:
        r = put(name, doc)
        r.raise_for_status()
    hits = search("2004-06-10", "2004-06-10")
    eq = Bool()
    datatype.append_search_filters({"op":"eq","val":"2004-06-11"}, SimpleNamespace(pk=node), eq, None)
    log("AR-01", {"indexed":fuzzy,"tile_index":tile,"fuzzy_overlap_hits":hits,"exact_dsl":eq.dsl})
    assert ("fuzzy" in hits) == (variant in ("AR-01", "combined")), "AR-01 unexpected overlap result"
    assert "exact" not in hits, "exact date must not be widened"
    assert tile["dates"][0]["date"] == 20040611, "nominal equality value must survive"
    assert search("2004-06-11","2004-06-11") == ["exact","fuzzy"], "exact-date control"
    log("AR-12", {"all_nodes":search("1850","1860"),"selected_node":search("1850","1860",node),
                  "different_node":search("1850","1860",other)})
    for i,value in enumerate(["unknown/2006","2004-06-01/unknown","2004-01-01/open"]):
        def unknown():
            doc,_=document(value)
            r=put("interval-"+str(i),doc)
            return {"value":value,"document":doc,"http_status":r.status_code,"result":r.json()}
        diagnostic("AR-16-"+str(i),unknown)
finally:
    req("DELETE", "/" + index)
print("TEMPORAL_REPORT", json.dumps(report, default=str,sort_keys=True), flush=True)
