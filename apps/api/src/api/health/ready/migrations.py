from db import schema_at_head

# Not ready when the schema is behind the migration set: in production the API never migrates on
# its own (see api.lifespan.startup.migrations), so a stale schema must shed traffic with a 503.
check = schema_at_head
