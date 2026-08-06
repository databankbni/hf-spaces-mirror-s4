---
title: Disease Graph Loader
emoji: 🧬
sdk: gradio
sdk_version: 5.31.0
app_file: app.py
pinned: false
---

# Disease-Symptom-Treatment Graph Loader

Loads the `QuyenAnhDE/Diseases_Symptoms` dataset from Hugging Face into a
Neo4j AuraDB instance, building:

- `(Disease)-[:HAS_SYMPTOM]->(Symptom)`
- `(Disease)-[:TREATED_WITH]->(Treatment)`

## Setup

1. Create a free Neo4j AuraDB instance at https://console.neo4j.io
   Save the generated URI, username, and password (shown only once).

2. In this Space's Settings -> Repository secrets, add:
   - `NEO4J_URI` (e.g. `neo4j+s://xxxx.databases.neo4j.io`)
   - `NEO4J_USER` (usually `neo4j`)
   - `NEO4J_PASSWORD`
   - `GROQ_API_KEY` (free at https://console.groq.com/keys)

3. Click "Load into Neo4j" in the app. This clears the target database
   first, then loads all diseases/symptoms/treatments.

4. Explore the graph in the AuraDB Query tab or Neo4j Browser, e.g.:

   ```cypher
   MATCH (d:Disease)-[:HAS_SYMPTOM]->(s:Symptom) RETURN d, s LIMIT 50
   ```

   ```cypher
   MATCH (d:Disease {name: "Diabetes"})-[:TREATED_WITH]->(t:Treatment)
   RETURN d, t
   ```