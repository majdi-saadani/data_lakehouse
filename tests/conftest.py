"""Test setup shared by every test.

pyspark 4.1.0 cannot be imported on Windows: pyspark.accumulators subclasses socketserver.UnixStreamServer,
which only exists on Unix. Tests only build Spark types (no JVM, no accumulator server), so on Windows the
missing class is aliased before pyspark is imported. Databricks (Linux) is not concerned.
"""

import socketserver
import sys

if sys.platform == "win32" and not hasattr(socketserver, "UnixStreamServer"):
    socketserver.UnixStreamServer = socketserver.TCPServer
