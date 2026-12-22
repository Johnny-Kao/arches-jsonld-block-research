"""AR-12 native resource-ingest and selected-date search regression."""
import json
import uuid

from django.http import HttpRequest
from tests.search.search_tests import SearchTests as ExistingSearchTests
from arches.app.models.resource import Resource
from arches.app.models.tile import Tile
from arches.app.views.search import search_results


class SelectedDateIntervalTests(ExistingSearchTests):
    def test_selected_edtf_interval_search(self):
        user = self.test_users["admin"]
        edtf_node = "b74e29fe-c8c4-11ed-aab4-0242ac130009"
        date_node = "aa5a71de-c8c0-11ed-a172-0242ac130009"

        def add_resource(node_id, value):
            resource = Resource(graph_id=self.allDataTypeGraphId)
            resource.graph.is_active = True
            resource.graph.save()
            resource.save(user=user, transaction_id=uuid.uuid4())
            Tile(
                resourceinstance_id=resource.pk,
                nodegroup_id=node_id,
                data={node_id: value},
            ).save()
            return str(resource.pk)

        span = add_resource(edtf_node, "1800/1900")
        exact = add_resource(edtf_node, "1855-01-01")
        unrelated = add_resource(date_node, "1855-01-01")
        add_resource(edtf_node, "1700/1750")
        self.sync_es()

        def hits(selected):
            request = HttpRequest()
            request.method = "GET"
            request.user = user
            request.GET["paging-filter"] = "1"
            request.GET["time-filter"] = json.dumps(
                {
                    "fromDate": "1850",
                    "toDate": "1860",
                    "dateNodeId": selected,
                    "inverted": False,
                }
            )
            response = search_results(request=request)
            self.assertEqual(response.status_code, 200)
            result = json.loads(response.content)
            return {
                item["_source"]["resourceinstanceid"]
                for item in result["results"]["hits"]["hits"]
            }

        # Both the all-date search and an ordinary date selection must still work.
        self.assertEqual(hits(""), {span, exact, unrelated})
        self.assertEqual(hits(date_node), {unrelated})
        # The selected EDTF field must include overlapping intervals as well as points.
        self.assertEqual(
            hits(edtf_node),
            {span, exact},
            "AR12_SELECTED_INTERVAL_MISSING",
        )
