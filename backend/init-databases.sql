-- Initialize databases for the Library Management System.
-- This script runs once during the first Postgres container startup.

CREATE DATABASE book_db OWNER libraryuser;
CREATE DATABASE borrow_db OWNER libraryuser;
