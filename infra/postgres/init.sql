-- Runs once, when the database volume is first created.
-- Enables pgvector so embeddings live next to student records.
CREATE EXTENSION IF NOT EXISTS vector;
