"""
Builds the RAG knowledge base for the Laukumudrošība chatbot.

Run this locally after editing WEBSITE_CHUNKS, then commit and push the
resulting vector_db.json alongside your other backend files.
"""

from google import genai
import json
import os
from pathlib import Path

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

# Each chunk is self-contained (readable on its own, out of context) and
# covers ONE topic — this keeps retrieval precise. "topic" is just a
# human-readable label for debugging; it isn't embedded or matched on.
WEBSITE_CHUNKS = [
    {
        "topic": "brand",
        "text": (
            "SAMONT SIA operates under the brand name Laukumudrošība "
            "(laukumudrosiba.lv), meaning 'playground safety' in Latvian. "
            "The company provides RPII-certified playground and recreation "
            "area safety inspections across Latvia."
        ),
    },
    {
        "topic": "overview",
        "text": (
            "Laukumudrošība specializes in inspecting playgrounds, sports "
            "fields, and active recreation infrastructure to ensure they "
            "meet safety standards and protect the children and other "
            "visitors who use them."
        ),
    },
    {
        "topic": "service_routine_checks",
        "text": (
            "Routine Checks are regular visual inspections carried out to "
            "detect hazards early — such as damaged equipment, sharp "
            "edges, or wear — before they become a real risk to children."
        ),
    },
    {
        "topic": "service_operational_checks",
        "text": (
            "Operational Checks are in-depth assessments of playground "
            "equipment condition and safety compliance, going beyond a "
            "visual check to evaluate functional and structural safety."
        ),
    },
    {
        "topic": "service_annual_main_inspection",
        "text": (
            "Annual Main Field Inspections are Laukumudrošība's most "
            "comprehensive inspection type, covering overall safety "
            "level, risk assessment, equipment and surface condition, "
            "wear, damage, and long-term structural issues."
        ),
    },
    {
        "topic": "service_crpc_registration",
        "text": (
            "Laukumudrošība handles Field Registration in the CRPC "
            "public playground registry database, registering "
            "playgrounds and sports fields on behalf of clients."
        ),
    },
    {
        "topic": "service_consultations",
        "text": (
            "Laukumudrošība offers expert consultations covering "
            "playground safety, compliance with safety standards, and "
            "long-term maintenance planning advice."
        ),
    },
    {
        "topic": "rpii_explained",
        "text": (
            "RPII stands for the Register of Play Inspectors "
            "International, an internationally recognised certification "
            "for playground safety inspectors. RPII-certified inspectors "
            "follow one consistent professional standard worldwide."
        ),
    },
    {
        "topic": "standards_en1176_en1177",
        "text": (
            "Inspections carried out by Laukumudrošība follow the EN 1176 "
            "and EN 1177 European safety standards, which govern "
            "playground equipment design, installation, and "
            "impact-absorbing surfacing."
        ),
    },
    {
        "topic": "why_rpii_matters",
        "text": (
            "RPII certification matters because it guarantees inspectors "
            "follow one internationally recognised, consistent "
            "professional standard rather than an informal process — "
            "giving clients confidence that inspections meet a "
            "recognised benchmark."
        ),
    },
    {
        "topic": "clients_segments",
        "text": (
            "Laukumudrošība works with a wide range of clients across "
            "Latvia, including municipalities and local governments, "
            "preschools and schools, property managers and developers, "
            "shopping centres, hotels, campsites and guesthouses, sports "
            "and recreation complexes, and private companies and "
            "organisations."
        ),
    },
    {
        "topic": "testimonial_janis_kass",
        "text": (
            "Jānis Kašs, Head of the Playground and Recreation Area "
            "Maintenance Department in Ropaži municipality, has worked "
            "with Laukumudrošība inspectors for several years on "
            "playground and recreation area inspections. He describes "
            "communication as easy and fast, with all questions resolved "
            "promptly, and praises the specialists as competent, "
            "knowledgeable, and always offering well-thought-out "
            "solutions — calling it a successful long-term partnership."
        ),
    },
    {
        "topic": "testimonial_e_zagars",
        "text": (
            "E. Žagars, a territory maintenance coordinator, has "
            "described Laukumudrošība's RPII inspectors as experienced, "
            "skilled, and reliable partners, noting that work was "
            "carried out in accordance with client requirements and "
            "regulatory acts, with good work organisation."
        ),
    },
    {
        "topic": "coverage",
        "text": (
            "Laukumudrošība provides inspection services across Latvia, "
            "including work carried out in Ropaži municipality among "
            "other regions."
        ),
    },
    {
        "topic": "contact",
        "text": (
            "To request a playground inspection or safety consultation, "
            "visitors can use the contact page on the Laukumudrošība "
            "website. The team can be reached by email and phone during "
            "business hours."
        ),
    },
]


def main() -> None:
    texts = [chunk["text"] for chunk in WEBSITE_CHUNKS]

    print(f"Generating embeddings for {len(texts)} chunks...")
    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=texts,
    )

    if len(result.embeddings) != len(texts):
        raise RuntimeError(
            f"Expected {len(texts)} embeddings, got {len(result.embeddings)}."
        )

    database = []
    for chunk, embedding in zip(WEBSITE_CHUNKS, result.embeddings):
        database.append(
            {
                "topic": chunk["topic"],
                "text": chunk["text"],
                "vector": embedding.values,
            }
        )
        print(f"  ✓ {chunk['topic']}")

    output_path = Path(__file__).with_name("vector_db.json")
    output_path.write_text(json.dumps(database, indent=2), encoding="utf-8")

    print(f"\nIngestion complete. {len(database)} chunks saved to {output_path}")


if __name__ == "__main__":
    main()