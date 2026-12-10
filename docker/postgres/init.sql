-- One PostgreSQL (with pgvector) for nightskill, Langfuse and Hatchet.
CREATE ROLE nightskill LOGIN PASSWORD 'nightskill';
CREATE DATABASE nightskill OWNER nightskill;
CREATE ROLE langfuse LOGIN PASSWORD 'langfuse';
CREATE DATABASE langfuse OWNER langfuse;
CREATE ROLE hatchet LOGIN PASSWORD 'hatchet';
CREATE DATABASE hatchet OWNER hatchet;
\c nightskill
CREATE EXTENSION IF NOT EXISTS vector;
