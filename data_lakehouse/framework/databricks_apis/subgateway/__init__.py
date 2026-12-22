"""One sub-gateway per API family, exposed as an attribute of DatabricksRESTAPIGateway."""

from data_lakehouse.framework.databricks_apis.subgateway.secrets_api_gateway import SecretsAPIGateway
from data_lakehouse.framework.databricks_apis.subgateway.volume_management_api_gateway import VolumeManagementAPIGateway

__all__ = ["SecretsAPIGateway", "VolumeManagementAPIGateway"]
