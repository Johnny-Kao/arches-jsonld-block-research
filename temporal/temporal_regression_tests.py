import json
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from rdflib import Literal, URIRef, XSD
from lxml import etree

from arches.app.datatypes.datatypes import DateDataType, EDTFDataType
from arches.app.search.components.time_filter import TimeFilter
from arches.app.search.elasticsearch_dsl_builder import Query
from arches.app.utils.date_utils import ExtendedDateFormat


class TemporalRegressionTests(SimpleTestCase):
    def index_edtf(self, value):
        nodeid = str(uuid.uuid4())
        tile = SimpleNamespace(nodegroup_id=uuid.uuid4(), data={})
        document = {"dates": [], "date_ranges": []}
        with patch(
            "arches.app.datatypes.datatypes.models.Node.objects.get",
            return_value=SimpleNamespace(config={}),
        ):
            EDTFDataType().append_to_document(document, value, nodeid, tile)
        return document, tile.data[nodeid]

    def test_ar01_uncertain_day_retains_range(self):
        document, indexed = self.index_edtf("2004-06-11?")
        for item in (document, indexed):
            self.assertEqual(item["dates"][0]["date"], 20040611)
            self.assertEqual(
                item["date_ranges"][0]["date_range"],
                {"gte": 20040610, "lte": 20040612},
            )
        exact, _ = self.index_edtf("2004-06-11")
        self.assertEqual(exact["date_ranges"], [])

    def test_ar02_day_padding_crosses_february(self):
        for value, upper in (
            ("2000-01-31?", 20000201),
            ("2001-01-31?", 20010201),
            ("2000-(01)?-30", 20000229),
        ):
            with self.subTest(value=value):
                self.assertEqual(ExtendedDateFormat(value).upper_fuzzy, upper)

    def test_ar04_configured_uncertainty_multiplier(self):
        date = ExtendedDateFormat("1984?", multiplier_if_uncertain=3)
        self.assertEqual((date.lower_fuzzy, date.upper_fuzzy), (19810101, 19871231))
        default = ExtendedDateFormat("1984?~")
        self.assertEqual(
            (default.lower_fuzzy, default.upper_fuzzy), (19820101, 19861231)
        )

    def test_ar12_selected_node_filters_ranges(self):
        nodeid = str(uuid.uuid4())
        for inverted in (False, True):
            with self.subTest(inverted=inverted):
                query = Query(None)
                TimeFilter().append_dsl(
                    {"query": query},
                    querystring=json.dumps(
                        {
                            "fromDate": "1850",
                            "toDate": "1860",
                            "dateNodeId": nodeid,
                            "inverted": inverted,
                        }
                    ),
                    permitted_nodegroups=[str(uuid.uuid4())],
                    include_provisional=False,
                )
                self.assertIn("date_ranges.nodeid.keyword", json.dumps(query.dsl))

    def test_ar13_negative_exponential_year_precision(self):
        date = ExtendedDateFormat("y-17101e4p3")
        self.assertEqual(date.lower, -1719999989899)
        self.assertEqual(date.upper, -1709999998769)
        self.assertLess(date.lower, date.upper)

    def test_ar16_unknown_endpoint_is_not_numeric(self):
        for value, expected in (
            ("unknown/2006", {"lte": 20061231}),
            ("2004-06-01/unknown", {"gte": 20040601}),
        ):
            with self.subTest(value=value):
                document, indexed = self.index_edtf(value)
                self.assertEqual(indexed["value"], value)
                self.assertEqual(len(document["dates"]), 1)
                self.assertEqual(document["date_ranges"][0]["date_range"], expected)

    def test_ar18_partial_date_rdf_types(self):
        edge = SimpleNamespace(
            domainnode=SimpleNamespace(ontologyclass="http://example.org/Class"),
            ontologyproperty="http://example.org/date",
        )
        for value, expected in (
            ("1850", XSD.gYear),
            ("1850-06", XSD.gYearMonth),
            ("1850-06-01", XSD.date),
        ):
            with self.subTest(value=value):
                graph = DateDataType().to_rdf(
                    {
                        "range_tile_data": value,
                        "d_uri": URIRef("http://example.org/resource"),
                    },
                    edge,
                )
                literal = next(o for _, _, o in graph if isinstance(o, Literal))
                self.assertEqual(literal.datatype, expected)
                self.assertIsNot(literal.ill_typed, True)
                self.assertEqual(str(literal), value)
                kind = str(expected).split("#")[-1]
                schema = etree.XMLSchema(
                    etree.XML(
                        f'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">'
                        f'<xs:element name="value" type="xs:{kind}"/></xs:schema>'
                    )
                )
                element = etree.Element("value")
                element.text = str(literal)
                self.assertTrue(schema.validate(element))

    def test_ar19_empty_date_transform(self):
        datatype = DateDataType()
        for value in (None, ""):
            with self.subTest(value=value):
                self.assertIsNone(
                    datatype.transform_value_for_tile(value, dateFormat="YYYY-MM-DD")
                )
