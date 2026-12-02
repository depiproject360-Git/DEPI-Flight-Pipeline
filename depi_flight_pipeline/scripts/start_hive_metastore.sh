#!/usr/bin/env bash
set -euo pipefail
export HIVE_CONF_DIR=/opt/hive/conf
for config in /hive_custom_conf/*.xml; do
  ln -sfn "$config" "$HIVE_CONF_DIR/$(basename "$config")"
done
ln -sfn /opt/hadoop/etc/hadoop/core-site.xml "$HIVE_CONF_DIR/core-site.xml"
export HADOOP_CONF_DIR="$HIVE_CONF_DIR"
if ! /opt/hive/bin/schematool -dbType derby -info; then
  /opt/hive/bin/schematool -dbType derby -initSchema
fi
exec /opt/hive/bin/hive --skiphadoopversion --skiphbasecp --service metastore
