-- base to connect to alchemy

CREATE DATABASE IF NOT EXISTS UniversityDB;

CREATE USER 'university_user'@'localhost'
IDENTIFIED BY 'UniMind2026';

GRANT ALL PRIVILEGES ON UniversityDB.*
TO 'university_user'@'localhost';


-- verify the created tables that were written in python
USE UniversityDB;
SHOW TABLES;