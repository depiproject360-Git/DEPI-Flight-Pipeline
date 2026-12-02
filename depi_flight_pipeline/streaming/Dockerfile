FROM airflow_base

RUN pip install --no-cache-dir kafka-python==2.2.21 && pip check
USER root
RUN mkdir -p /opt/kafka-jars && chown airflow:root /opt/kafka-jars
USER airflow
COPY streaming/download_kafka_jars.py /tmp/download_kafka_jars.py
RUN python /tmp/download_kafka_jars.py
