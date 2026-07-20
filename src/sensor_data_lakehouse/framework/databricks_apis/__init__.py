from cachetools import TTLCache

from sensor_data_lakehouse.framework.databricks_apis import gataway


class DatabricksRESTAPIGateway:

    BASE_URL = "https://{suffix}.cloud.databricks.com/api"

    def __init__(self, api_key, cached=True, cache_ttl_seconds=10):

        self._headers = {'Authorization': 'Bearer %s' % api_key}
        self._workspace_url = self.BASE_URL.format(suffix = "")
        self._cached = cached
        self._cache = TTLCache(maxsize=1024, ttl=cache_ttl_seconds)
        self.file_uploader = gataway.FileUploaderAPIGateway(self, version="2.0")
