CREATE DATABASE IF NOT EXISTS foodiehome_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'foodiehome'@'127.0.0.1' IDENTIFIED BY '123456789';
GRANT ALL PRIVILEGES ON foodiehome_db.* TO 'foodiehome'@'127.0.0.1';
GRANT ALL PRIVILEGES ON test_foodiehome_db.* TO 'foodiehome'@'127.0.0.1';
