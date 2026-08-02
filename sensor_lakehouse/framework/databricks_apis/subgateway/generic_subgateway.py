from typing import Dict


class GenericGateway:
    def __init__(self, gateway, version: str):
        self.gateway = gateway
        self.version = version

    def call(self, path: str, method: str,
             content: Dict[str, str] = None,
             multipart_content=None,
             raw_content: bytes = None):
        return self.gateway.call(path, method=method, version=self.version,
                                  content=content, multipart_content=multipart_content,
                                  raw_content=raw_content)