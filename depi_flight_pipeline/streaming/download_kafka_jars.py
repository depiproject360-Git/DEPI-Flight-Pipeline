"""Install pinned connector jars using Spark SQL Kafka 3.5.1's Maven POM.

Compression and logging libraries are already supplied by PySpark.
"""
import hashlib
from pathlib import Path
import time
from urllib.request import urlopen

ARTIFACTS = [
    ("org.apache.spark", "spark-sql-kafka-0-10_2.12", "3.5.1"),
    ("org.apache.spark", "spark-token-provider-kafka-0-10_2.12", "3.5.1"),
    ("org.apache.kafka", "kafka-clients", "3.4.1"),
    ("org.apache.commons", "commons-pool2", "2.11.1"),
    ("com.google.code.findbugs", "jsr305", "3.0.0"),
]


def fetch(url):
    for attempt in range(3):
        try:
            with urlopen(url, timeout=60) as response:
                return response.read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2)


def main():
    output = Path("/opt/kafka-jars")
    for group, artifact, version in ARTIFACTS:
        name = f"{artifact}-{version}.jar"
        url = f"https://repo.maven.apache.org/maven2/{group.replace('.', '/')}/{artifact}/{version}/{name}"
        content = fetch(url)
        expected = fetch(url + ".sha1").decode().split()[0]
        if hashlib.sha1(content).hexdigest() != expected:
            raise ValueError(f"Repository checksum mismatch for {name}")
        (output / name).write_bytes(content)
        print(f"Installed connector dependency {name}", flush=True)


if __name__ == "__main__":
    main()
