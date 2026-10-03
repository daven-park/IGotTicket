output "cloud_sql_instance" { value = google_sql_database_instance.postgres.name }
output "cloud_sql_private_ip" { value = google_sql_database_instance.postgres.private_ip_address }
output "redis_host" { value = google_redis_instance.redis.host }
output "redis_port" { value = google_redis_instance.redis.port }
