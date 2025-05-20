-- 1. Create the 'ai' schema if it doesn't exist
CREATE SCHEMA IF NOT EXISTS ai;

-- 2. Create the sequence for the 'id' column
CREATE SEQUENCE IF NOT EXISTS ai.references_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

-- 3. Create the 'references' table with created_at and updated_at columns
CREATE TABLE IF NOT EXISTS ai.references (
    id integer NOT NULL DEFAULT nextval('ai.references_id_seq'::regclass),
    title character varying NOT NULL,
    authors character varying,
    year integer,
    citation character varying,
    url character varying,
    status character varying,
    verified boolean,
    downloaded boolean,
    indexed boolean,
    created_at timestamp without time zone DEFAULT now(),
    updated_at timestamp without time zone DEFAULT now(),
    PRIMARY KEY (id),
    UNIQUE (title, authors, year, citation, url)
);

-- 4. Create the trigger function to update 'updated_at' on row updates
CREATE OR REPLACE FUNCTION ai.update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 5. Create the trigger to invoke the function before any UPDATE operation
DROP TRIGGER IF EXISTS set_updated_at ON ai.references;

CREATE TRIGGER set_updated_at
BEFORE UPDATE ON ai.references
FOR EACH ROW
EXECUTE FUNCTION ai.update_updated_at_column();

-- 6. (Optional) Grant permissions to a specific role
-- Replace 'your_role' with the actual role name
GRANT SELECT, INSERT, UPDATE, DELETE ON ai.references TO your_role;