-- Creates the account the MediLink application uses on the central database.
--
-- Run this once on the central server as an administrator, then point
-- MYSQL_HOST, MYSQL_PORT, MYSQL_USER and MYSQL_PASSWORD in .env at it.
--
-- Replace '203.0.113.10' with the address the app connects from and replace
-- the password before running. Granting to '%' would expose the account to
-- every host that can reach the server.
--
-- The application only needs to read and write rows. Creating tables is done
-- by python setup_db.py, which has to be run with an account that holds CREATE
-- and ALTER on this schema.

CREATE DATABASE IF NOT EXISTS medilink
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

CREATE USER IF NOT EXISTS 'medilink_app'@'203.0.113.10'
    IDENTIFIED BY 'change-me';

GRANT SELECT, INSERT, UPDATE, DELETE
    ON medilink.*
    TO 'medilink_app'@'203.0.113.10';
