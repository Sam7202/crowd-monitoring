#!/bin/sh
# PostgreSQL 第一次啟動時執行一次:建帳號、建 schema、設權限。
#
# 只在 pg-data volume 是空的時候執行。改了這個檔案要生效:
#   docker compose down -v && docker compose up -d   (會清掉 DB 和 Kafka 的資料)
#
# 權限設計(docs/BC決議草案.md 第 4 項):
#   b_writer  B 的寫入程式用;擁有 analytics,表、View、索引都由 B 自己建
#   c_app     C 的風險引擎、API 用;擁有 platform;對 analytics 只能讀 B 開放的 View
#   兩個帳號都不能碰對方的 schema,也不能在 public 建東西。
set -eu

# 密碼從環境變數傳進 psql 變數(:'b_pw'),由 psql 負責加引號,不直接拼進 SQL 字串。
psql -v ON_ERROR_STOP=1 \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v db="$POSTGRES_DB" \
     -v b_pw="$B_WRITER_PASSWORD" \
     -v c_pw="$C_APP_PASSWORD" <<'SQL'

-- 所有時間存 UTC,只有畫面顯示才轉台北時間(決議第 6 項)
ALTER DATABASE :"db" SET timezone TO 'UTC';

-- PostgreSQL 預設任何帳號都能連進 DB、在 public schema 建東西;先全部收回,再只給需要的人
REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;

CREATE ROLE b_writer LOGIN PASSWORD :'b_pw';
CREATE ROLE c_app    LOGIN PASSWORD :'c_pw';
GRANT CONNECT ON DATABASE :"db" TO b_writer, c_app;

CREATE SCHEMA analytics AUTHORIZATION b_writer;
CREATE SCHEMA platform  AUTHORIZATION c_app;

-- c_app 只拿到「進得去 analytics」的權限,看不到任何表。
-- 每個 View 由 B 建好後自己開放,例如:
--   GRANT SELECT ON analytics.v_crowd_history, analytics.v_predictions TO c_app;
-- View 會用擁有者(b_writer)的權限去讀底下的表,所以 c_app 不需要表的權限。
GRANT USAGE ON SCHEMA analytics TO c_app;

-- 連進來時預設在自己的 schema,建表不用每次寫 schema 名稱
ALTER ROLE b_writer SET search_path TO analytics;
ALTER ROLE c_app    SET search_path TO platform;
SQL

echo "帳號與 schema 建立完成:b_writer → analytics,c_app → platform"
