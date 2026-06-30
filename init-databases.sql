-- Create the two databases for the library management system.
-- PostgreSQL's docker entrypoint runs scripts in /docker-entrypoint-initdb.d/
-- after creating the default database defined by POSTGRES_DB (or POSTGRES_USER).

CREATE DATABASE book_db;
CREATE DATABASE borrow_db;

-- Grant full privileges to the library user on both databases
GRANT ALL PRIVILEGES ON DATABASE book_db TO libraryuser;
GRANT ALL PRIVILEGES ON DATABASE borrow_db TO libraryuser;
