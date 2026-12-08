#!/usr/bin/env bash
set -euo pipefail

# Empty, synthetic test volumes only. psql quoting keeps runtime values out of SQL syntax.
psql --set ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<'SQL'
\getenv core_password CORE_DB_PASSWORD
\getenv catalog_password CATALOG_DB_PASSWORD
\getenv game_password GAME_DB_PASSWORD
CREATE ROLE core_writer LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'core_password';
CREATE ROLE catalog_writer LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'catalog_password';
CREATE ROLE game_writer LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'game_password';
CREATE DATABASE ticketing OWNER core_writer;
CREATE DATABASE external_concert_catalog OWNER catalog_writer;
CREATE DATABASE practice OWNER game_writer;
REVOKE ALL ON DATABASE ticketing, external_concert_catalog, practice, postgres FROM PUBLIC;
GRANT CONNECT ON DATABASE ticketing TO core_writer;
GRANT CONNECT ON DATABASE external_concert_catalog TO catalog_writer;
GRANT CONNECT ON DATABASE practice TO game_writer;
SQL
