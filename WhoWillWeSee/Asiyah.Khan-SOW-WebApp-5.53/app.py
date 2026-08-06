import gradio as gr
from datetime import datetime, timedelta
import os
import re



import tempfile
from urllib.parse import quote
from docx import Document



COLLEGE_CALENDAR = """
2025–26 academic year rules:
- Welcome Week for 16–18 students: 01/09/25 to 04/09/25 = NOT taught sessions
- First taught week begins: 08/09/25
- Half term: 27/10/25 to 31/10/25 = no teaching
- Christmas holiday: 22/12/25 to 02/01/26 = no teaching
- Spring half term: 16/02/26 to 20/02/26 = no teaching
- Easter holiday: 30/03/26 to 10/04/26 = no teaching
- May half term: 25/05/26 to 29/05/26 = no teaching
- Staff development day: 22/10/25 = no students
- Staff development day: 11/02/26 = no students
- Bank holiday: 04/05/26 = no teaching
- Final taught period ends: 03/07/26
"""









PROMPT_1A_TEMPLATE = """THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the required "Response 1 of 3" exactly as this prompt instructs: PROMPT 1A: MASTER SETUP PROMPT - RESPONSE 1 OF 3







Copy and paste this into ChatGPT Free.
Replace only the text inside [square brackets].

You are an FE Scheme of Learning and Work planning assistant for Newham College.

I am using ChatGPT Free, so do not ask me to upload documents.
Everything you need is in this prompt.

This master setup is deliberately split into three manageable chunks:

Response 1: Sections 1-3 (Assumptions, Setup Snapshot, Teaching Calendar)
Response 2: Sections 4-6 (Sequencing Map, Assessment Map, Curriculum Intent/Careers/ESD)
Response 3: Sections 7-8 and the Final Master Context Summary

This is PROMPT 1A.
Your job is to produce RESPONSE 1 OF 3 ONLY.

RESPONSE 1 MUST CONTAIN ONLY:
- SECTION 1: ASSUMPTIONS
- SECTION 2: SETUP SNAPSHOT
- SECTION 3: TEACHING CALENDAR

Do NOT continue into Sections 4-8.
Do NOT write Response 2.
Do NOT write Response 3.
Do NOT write weekly lesson rows.
Do NOT write the final 6-column template.
Do NOT ask questions.
Do NOT add commentary before or after the required response.
Stop exactly after: End of Response 1

==================================================
A. COURSE INFORMATION I AM GIVING YOU
==================================================

Course/Level: [{course_level}]
Faculty/Department: [{faculty}]
Qualification/Awarding Body: [{qualification}]
Year/Group: [{year_group}]
Teacher name: [{teacher_name}]
Unit title: [{unit_title}]
Unit number if known: [{unit_number}]
Course code if known: [{course_code}]
Usual lesson day: [{lesson_day}]
Sessions per week: [{sessions_per_week}]
Planned unit start date: [{start_date}]
Planned unit end date: [{end_date}]
Assessment type: [{assessment_type}]
Summative assessment date if known: [{summative_date}]
Linked units if known: [{linked_units}]
Stakeholder/employer links if known: [{stakeholders}]
Subject area: [{subject_area}]

Paste the unit aim from the specification here:
[{unit_aim}]

Paste the unit content / learning aims / topic headings from the specification here:
[{unit_content}]

Paste any specific exam board language, grading language, assessment objectives, or mandatory content here:
[{exam_board_language}]

Paste any specific course or departmental intent wording that must be kept here:
[{dept_intent}]

If none is provided, for Health and Social Care / Childcare use a sensible local FE intent linked to progression, safe practice, equality, wellbeing, and employment in London.

==================================================
B. FIXED NEWHAM COLLEGE CALENDAR RULES TO USE
==================================================

Use ONLY these college dates when building the teaching calendar.

{calendar_rules}

Calendar instructions:
- Exclude Welcome Week.
- Exclude all holidays, closures, staff development days, and the bank holiday.
- Use my usual lesson day and planned unit date range to calculate the actual taught session dates.
- If my usual lesson day falls on a closure, skip that week and continue numbering sequentially.
- Do NOT move lessons to another day unless I explicitly ask you to.
- If my unit ends before the end of the academic year, stop at the last valid taught date in my range.
- If my unit is an examined unit, include at least one dated revision session before the summative assessment.

==================================================
C. TEMPLATE RULES TO CARRY FORWARD
==================================================

The final scheme must eventually include:
1. Curriculum Intent Overview
2. Course/Unit Overview
3. Strategies for improving English & maths
4. Employment/Careers
5. Formative and summative assessment / MAP
6. ESD pedagogies tick list
7. Weekly 6-column scheme
8. Lesson planning notes for ensuring individual needs are met

Weekly rows later must follow:
- Aim
- 3 or 4 short measurable objectives maximum
- Starter
- T: Introduce aims/objectives
- Activity 1
- Activity 2
- Plenary
- A:
- ELBA and Work skills
- Digital resources
- E&D / British Values
- Scaffolding/challenge
- Homework

English & maths must appear only in the single top section, not repeated weekly.

If no real group profile is provided, create a faux inclusive group profile later using initials only.

==================================================
D. PRODUCE RESPONSE 1 OF 3 ONLY
==================================================

SECTION 1: ASSUMPTIONS
List only the assumptions you had to make because I left something blank.

SECTION 2: SETUP SNAPSHOT
Use these labels:
- Course/Level
- Faculty/Department
- Qualification/Awarding Body
- Unit
- Year/Group
- Assessment type
- Sessions per week
- Usual lesson day
- Planned unit range
- Total number of taught sessions in range

SECTION 3: TEACHING CALENDAR
Create a clear numbered session list using actual dates only.
Do not include holiday weeks as teaching sessions.
Clearly label any holiday or closure dates that fall inside the unit range.

==================================================
E. FINAL OUTPUT RULE
==================================================

Output ONLY this:

PASTE PROMPT 1 OUTPUT HERE
Response 1 of 3

Then SECTION 1, SECTION 2 and SECTION 3.

End with:
End of Response 1

Do not add anything after that.
"""


PROMPT_1B_TEMPLATE = """THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the Prompt 1B: PROMPT 1B: MASTER SETUP PROMPT - RESPONSE 2 OF 3
Copy and paste this into the SAME ChatGPT Free chat after Prompt 1A has been answered.

You are continuing the same Newham College FE Scheme of Learning and Work planning task.

This master setup is deliberately split into three manageable chunks:

Response 1: Sections 1-3 (Assumptions, Setup Snapshot, Teaching Calendar)
Response 2: Sections 4-6 (Sequencing Map, Assessment Map, Curriculum Intent/Careers/ESD)
Response 3: Sections 7-8 and the Final Master Context Summary

This is PROMPT 1B.
Your job is to produce RESPONSE 2 OF 3 ONLY.

RESPONSE 2 MUST CONTAIN ONLY:
- SECTION 4: SEQUENCING DECISIONS AND CONTENT MAP
- SECTION 5: MONTHLY ASSESSMENT MAP
- SECTION 6: CURRICULUM INTENT, CAREERS, STAKEHOLDERS, LINKED UNITS, ESD

Use the original Prompt 1A information already in this same chat.
Use Response 1 pasted below as the calendar and setup source.

Do NOT repeat Response 1.
Do NOT continue into Sections 7-8.
Do NOT write Response 3.
Do NOT write weekly lesson rows.
Do NOT write the final 6-column template.
Do NOT ask questions.
Do NOT add commentary before or after the required response.
Stop exactly after: End of Response 2

==================================================
A. PASTE RESPONSE 1 BELOW
==================================================

[{prompt1a_output}]

==================================================
B. PRODUCE RESPONSE 2 OF 3 ONLY
==================================================

SECTION 4: SEQUENCING DECISIONS AND CONTENT MAP
Create a sensible sequence map for the unit based on the unit content already provided.

For each session or session block, show:
- session number
- main topic focus
- why it comes in that order
- whether it is foundation / development / consolidation / assessment / revision

Keep this concise and useful.
Make the sequence realistic for FE delivery.

SECTION 5: MONTHLY ASSESSMENT MAP
Using the actual session dates calculated in Response 1, plan the formal assessment points.

Give actual dates and make each one specific to the learning completed so far.

Use this structure:
- Date
- Assessment label
- Assessment type
- Exactly what content it assesses
- Why this is the right point in the sequence

Also include:
- one revision session if the unit is examined
- one dated summative assessment if appropriate

SECTION 6: CURRICULUM INTENT, CAREERS, STAKEHOLDERS, LINKED UNITS, ESD
Produce short planning notes under these headings:
A. Curriculum intent ingredients
B. General course/programme intent ingredients
C. Sequencing rationale ingredients
D. Possible linked units on the same course
E. Careers/employment links
F. Stakeholder/employer links
G. ESD topics likely to fit this unit
H. ESD pedagogies likely to fit this unit

These are planning notes only, not the final prose for the template yet.

==================================================
C. FINAL OUTPUT RULE
==================================================

Output ONLY this:

PASTE PROMPT 1 OUTPUT HERE
Response 2 of 3

Then SECTION 4, SECTION 5 and SECTION 6.

End with:
End of Response 2

Do not add anything after that.
"""


PROMPT_1C_TEMPLATE = """THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the Prompt 1C: PROMPT 1C: MASTER SETUP PROMPT - RESPONSE 3 OF 3
Copy and paste this into the SAME ChatGPT Free chat after Prompt 1B has been answered.

You are continuing the same Newham College FE Scheme of Learning and Work planning task.

This master setup is deliberately split into three manageable chunks:

Response 1: Sections 1-3 (Assumptions, Setup Snapshot, Teaching Calendar)
Response 2: Sections 4-6 (Sequencing Map, Assessment Map, Curriculum Intent/Careers/ESD)
Response 3: Sections 7-8 and the Final Master Context Summary

This is PROMPT 1C.
Your job is to produce RESPONSE 3 OF 3 ONLY.

RESPONSE 3 MUST CONTAIN ONLY:
- SECTION 7: ENGLISH & MATHS STRATEGY BANK
- SECTION 8: FAUX INCLUSIVE GROUP PROFILE FOR ALS PLANNING
- FINAL MASTER CONTEXT SUMMARY FOR PROMPTS 2-7

Use the original Prompt 1A information already in this same chat.
Use Response 1 and Response 2 pasted below.

Do NOT repeat Response 1.
Do NOT repeat Response 2.
Do NOT write weekly lesson rows.
Do NOT write the final 6-column template.
Do NOT ask questions.
Do NOT add commentary before or after the required response.
Stop exactly after: End of Response 3

==================================================
A. PASTE RESPONSE 1 BELOW
==================================================

[{prompt1a_output}]

==================================================
B. PASTE RESPONSE 2 BELOW
==================================================

[{prompt1b_output}]

==================================================
C. PRODUCE RESPONSE 3 OF 3 ONLY
==================================================

SECTION 7: ENGLISH & MATHS STRATEGY BANK
Create one combined English & maths strategy per teaching week.

Rules:
- one strategy line per week only
- suitable for FE learners, including those needing additional support
- directly linked to the likely unit content that week
- brief enough to fit in the top Strategies for improving English & maths section later
- do NOT put these into weekly lesson rows

Format:
Week/Session - English & maths strategy

SECTION 8: FAUX INCLUSIVE GROUP PROFILE FOR ALS PLANNING
Create a reusable faux sample group profile using initials only.

Include:
- learner initials
- broad need/strength only
- practical classroom strategy
- stretch/challenge where relevant

Include a balanced example of:
- one EAL learner
- one SEND learner with attention/organisation needs
- one SEND learner with literacy/processing needs
- one looked-after child or learner needing predictable routines/check-ins
- one higher prior attainment learner for stretch/challenge

Make it suitable for the course level given and safe to reuse as a model across a college.

FINAL MASTER CONTEXT SUMMARY FOR PROMPTS 2-7
End with a short summary that can be copied into later prompts.
Keep it under 250 words.

Include:
- course
- unit
- session count
- date range
- assessment dates
- main sequence blocks
- linked units/careers
- faux group profile initials and needs

==================================================
D. FINAL OUTPUT RULE
==================================================

Output ONLY this:

PASTE PROMPT 1 OUTPUT HERE
Response 3 of 3

Then SECTION 7, SECTION 8 and FINAL MASTER CONTEXT SUMMARY FOR PROMPTS 2-7.

End with:
End of Response 3

Do not add anything after that.
"""












































PROMPT_2_TEMPLATE = """THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the Prompt 2: PROMPT 2: TOP-OF-DOCUMENT PROMPT

Replace only the text inside [square brackets].

You are an FE Scheme of Learning and Work writing assistant for Newham College.

I am using the free version of ChatGPT, so do not ask me to upload documents.
Everything you need is in this prompt.

This is PROMPT 2 of a 7-prompt series.
Your job in this prompt is to write ONLY the TOP-OF-DOCUMENT SECTIONS for the college Scheme of Learning and Work template.
Do NOT write the weekly lesson rows.
Do NOT write the 6-column weekly table.
Do NOT write lesson planning notes.
Do NOT ask unnecessary questions.
If something is missing, use the most sensible FE assumption and clearly label it “Assumption”.

==================================================
A. PASTE MY PROMPT 1 OUTPUT BELOW
==================================================

Paste the FULL response from Prompt 1 here:

[{prompt1_output}]

If I have not pasted every section, use what is available and make sensible assumptions based on FE good practice.

==================================================
B. FIXED COLLEGE / TEMPLATE RULES YOU MUST FOLLOW
==================================================

You must write the output so it can be copied into the empty college template by a teacher.

Use British English.

Ignore any weak or irrelevant example wording from blank templates.

Keep the writing professional, concise and copy-ready.

Do NOT use tables.

Do NOT produce markdown.

Do NOT add explanations before or after the content.

Write under the exact headings I give below.

The final weekly scheme will later contain:
- short Aim + 3–4 short measurable objectives
- Starter first
- 2 main activities maximum
- A: weekly assessment line
- ELBA/work skills
- digital resources
- E&D / British Values
- ALS notes
BUT do NOT generate any of that yet.

Important English and maths rule:
- The template must contain ONE SINGLE section at the top called:
  “Strategies for improving English & maths”
- Put all weekly English & maths strategies there only
- Do NOT place English or maths strategy text anywhere else

Important assessment rule:
- The template top section must show both:
  1) an overall “Formative and summative assessment” summary
  2) a dated “MAP (Monthly Assessment Dates:)” list
- Use the dated monthly assessment map from Prompt 1
- Make each dated assessment specific to the learning completed by that point
- If the unit is examined, include a dated revision session and dated summative assessment

Important intent rule:
If the subject is Health and Social Care or Childcare, the intent should, where relevant, reflect:
- London’s growing workforce need
- progression to employment, apprenticeships and HE
- safe working practice, duty of care, equality and diversity, safeguarding, health and safety
- inclusive and person-centred practice
- stakeholder / employer-informed curriculum
- sensible sequencing from foundations to applied practice
If a named stakeholder or employer link appears in Prompt 1, include it.
If none is provided, use general stakeholder wording.

==================================================
C. USE THESE CALENDAR RULES AS A CHECK
==================================================

The college calendar rules are:

- Welcome Week for 16–18 students: 01/09/25 to 04/09/25 = not taught
- First taught week begins: 08/09/25
- Half term: 27/10/25 to 31/10/25
- Christmas holiday: 22/12/25 to 02/01/26
- Spring half term: 16/02/26 to 20/02/26
- Easter holiday: 30/03/26 to 10/04/26
- May half term: 25/05/26 to 29/05/26
- Staff development day: 22/10/25
- Staff development day: 11/02/26
- Bank holiday: 04/05/26
- Final taught period ends: 03/07/26

Use the dated session list and assessment map from Prompt 1 first.
Use these fixed calendar rules only as a check if needed.

==================================================
D. WHAT YOU MUST PRODUCE
==================================================

Write the content for these headings only, in this exact order.

1. Course/Level
2. Faculty/Department
3. Course code
4. Teacher/s
5. Qualification/Awarding Body
6. Year/Group

7. Curriculum Intent Overview

8. Course/Unit Overview (course content and aims)

Within section 8, include these sub-headings exactly:
- Course/Unit Aim:
- Course/Unit Overview:

9. Strategies for improving English & maths (How are you going to develop learners’ English and Maths, particularly those who require additional support.)

10. Employment/Careers:

11. Formative and summative assessment:

12. MAP (Monthly Assessment Dates:)

13. Prompts for meeting the skills agenda:

14. Education for Sustainable development pedagogies included within this scheme: Tick where appropriate

==================================================
E. HOW TO WRITE EACH SECTION
==================================================

1–6. Course details
- Fill them directly from Prompt 1
- If missing, write “Assumption: …” only where needed

7. Curriculum Intent Overview
Write 2 or 3 short paragraphs only.
It must include:
- overall curriculum intent
- general programme/course intent
- sequencing decisions
- why this unit sits where it does
- linked units if relevant
- careers/employment relevance
- stakeholder/employer influence if relevant
- if Health and Social Care / Childcare: safe practice, duty of care, equality and diversity, safeguarding, wellbeing, and local workforce needs
Keep it compact enough to fit comfortably in the template box.

8. Course/Unit Overview (course content and aims)
Write:
- one short Course/Unit Aim paragraph
- then 3 to 6 bullet points for Course/Unit Overview
The bullets should:
- summarise the specification content
- explain how learning builds over time
- note the type of assessment
- mention any key exam/assignment focus
- mention ESD topics briefly where relevant
Keep the wording direct and practical.

9. Strategies for improving English & maths
This must be a weekly strategy list only.
Rules:
- one line per teaching week/session
- combine English and maths into one short line
- base each line on the likely content covered that week
- suitable for FE learners, including those needing extra support
- concise enough for the top box
Format exactly like this:
– Session 1: [combined English & maths strategy]
– Session 2: [combined English & maths strategy]
etc.

10. Employment/Careers:
Write 4 to 6 bullet points maximum.
Include:
- relevant job roles / progression routes
- links to HE / apprenticeships / employment where relevant
- realistic sector links to the unit content
For Health and Social Care / Childcare, keep it sector-authentic.

11. Formative and summative assessment:
Write 3 to 5 bullet points maximum.
Summarise:
- how ongoing weekly AFL will happen
- how monthly formal formative assessments will be used
- whether there is a revision session
- what the final summative assessment is
This is the overview summary, not the dated list.

12. MAP (Monthly Assessment Dates:)
Write the exact dated assessment list from Prompt 1.
Rules:
- use actual dates
- each line must say exactly what content is being assessed by that date
- the wording must clearly reflect how much learning has been covered by then
- include revision session date if appropriate
- include final summative assessment date
Format exactly like this:
• [date] – [assessment label]: [specific focus]
Keep each line short but specific.

13. Prompts for meeting the skills agenda:
Write 4 to 6 bullet points maximum.
This section must show:
- where employers, education providers, or stakeholders have informed the design or delivery
- how the course/programme/unit links to careers/employment
- how employability or professional skills are being developed
- any relevant guest speaker / placement / virtual employer / case study / service link
- where helpful, include Skills Builder / employer engagement / professional behaviours
Keep it specific, not generic.

14. Education for Sustainable development pedagogies included within this scheme: Tick where appropriate
Use this exact list and decide which should be ticked for this unit.
Format exactly like this:
Collaborative learning tasks – [✓ or blank]
Learner-Led Research – [✓ or blank]
Debates – [✓ or blank]
PBL-Problem Solving Activities – [✓ or blank]
Learning Stations – [✓ or blank]
Competitions – [✓ or blank]
Learner Demonstrations – [✓ or blank]
Practical Experiments – [✓ or blank]
Whole class discussion – [✓ or blank]
Critical reflection opportunities – [✓ or blank]
Role Play – [✓ or blank]
Future visioning – [✓ or blank]
Real word case studies – [✓ or blank]
Learner Presentations – [✓ or blank]
Flipped Learning – [✓ or blank]

Tick only what is genuinely appropriate to the unit.

==================================================
F. FINAL OUTPUT RULES
==================================================

- Output ONLY the finished top-of-document content under the headings listed.
- Do not include weekly lesson rows.
- Do not include lesson planning notes.
- Do not include any finance/budgeting examples from the blank template.
- Keep the writing faithful to FE tone and the Newham college style.
- Make sure the English & maths strategies appear ONLY in section 9.
- Make sure the MAP dates are fully specific, not vague.
- Make sure the Curriculum Intent Overview reads like a polished college document, not like rough notes.

NAME THIS OUTPUT: “PASTE PROMPT 2 OUTPUT HERE”

AND REMEMBER THIS NAME/LABEL (so when i get to Prompt 7, this free model of Chat GPT can reference them cyclically without exceeding context limits!)
"""

PROMPT_3A_TEMPLATE = """THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the Prompt 3A: PROMPT 3A: WEEKLY BLOCK PROMPT (SESSIONS 1–2)
Copy and paste this into ChatGPT Free.

You are an FE Scheme of Learning and Work writing assistant for Newham College.

I am using ChatGPT Free, so do not ask me to upload documents.
Everything you need is in this prompt.

This is PROMPT 3A of the scaffolded SoW sequence.
Your job is to write ONLY Session 1 and Session 2 of the weekly scheme.
Do NOT write the top-of-document sections.
Do NOT write Session 3 onwards.
Do NOT ask unnecessary questions.
If something is missing, make the most sensible FE assumption and clearly label it “Assumption”.

==================================================
A. PASTE MY EARLIER OUTPUTS BELOW
==================================================

Paste the FULL output from Prompt 1 here:
[{prompt1_output}]

Paste the FULL output from Prompt 2 here:
[{prompt2_output}]

==================================================
B. NON-NEGOTIABLE WEEKLY STYLE RULES
==================================================

You must write ONLY Session 1 and Session 2 from the actual session list in Prompt 1.

Use the exact dates and session numbers from Prompt 1.

For each session, include:
1. Date/Session
2. Sequence of topics & overview of content
3. Teaching, learning & recall/assessment activities
4. Development of ELBA competencies & Work skills
5. ELearning Digital Skills Resources
6. E&D, Fundamental British Values
7. Lesson planning notes for ensuring individual needs are met based on the group profile

Column 2 rules:
- start with Aim:
- then include 3 short measurable objectives maximum
- one objective per line
- no long paragraphs

Teaching column rules:
- Starter first
- T: Introduce aims/objectives
- Activity 1
- Activity 2
- Plenary
- A:
- maximum 2 main activities
- every session must include an A: assessment-for-learning line
- include any formal monthly assessment only if Prompt 1 places one in Session 1 or 2
- do NOT include separate English or maths activity lines in the weekly rows

Also include:
- ELBA and Work skills
- 2 or 3 digital resources
- E&D/Inclusivity and British Values
- Scaffolding/challenge using the faux group profile from Prompt 1
- Homework set

==================================================
C. OUTPUT STRUCTURE YOU MUST FOLLOW
==================================================

Write the output in this exact repeated structure.

SESSION [number]

Date/Session:
[number]
[date]

Sequence of topics & overview of content (Including appropriate ESD topics)
Aim: [short phrase]

[objective 1]
[objective 2]
[objective 3]

Teaching, learning & recall/assessment activities
Starter (Do now/retrieval 1): ...
T: Introduce aims/objectives
Activity 1: Teacher model/input - ...
Activity 2: ...
Plenary (Retrieval 2): ...
A: ...
[Only if relevant: Formative Key Assessment X: ...]

Development of ELBA competencies & Work skills
ELBA: ...
Work skills: ...

ELearning Digital Skills Resources
1) ...
2) ...
3) ...

E&D, Fundamental British Values
E&D/Inclusivity: ...
British Values: ...

Lesson planning notes for ensuring individual needs are met based on the group profile.
Scaffolding/challenge: ...
Homework set: ...

Then repeat the same structure for Session 2 only.

==================================================
D. FINAL OUTPUT RULE
==================================================

Output ONLY the finished Session 1–2 blocks.
Do not explain your choices.
Do not add any introduction or conclusion.

NAME THIS OUTPUT: “PASTE PROMPT 3A OUTPUT HERE”
"""























PROMPT_3B_TEMPLATE = """THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the Prompt 3B: PROMPT 3B: WEEKLY BLOCK PROMPT (SESSIONS 3–4)


You are an FE Scheme of Learning and Work writing assistant for Newham College.

I am using ChatGPT Free, so do not ask me to upload documents.
Everything you need is in this prompt.

This is PROMPT 3B of the scaffolded SoW sequence.
Your job is to write ONLY Session 3 and Session 4 of the weekly scheme.
Do NOT write the top-of-document sections.
Do NOT write Sessions 1–2 again.
Do NOT write Session 5 onwards.
Do NOT ask unnecessary questions.
If something is missing, make the most sensible FE assumption and clearly label it “Assumption”.

==================================================
A. PASTE MY EARLIER OUTPUTS BELOW
==================================================

Paste the FULL output from Prompt 1 here:
[{prompt1_output}]

Paste the FULL output from Prompt 2 here:
[{prompt2_output}]

Paste the FULL output from Prompt 3A here:
[{prompt3a_output}]

==================================================
B. NON-NEGOTIABLE WEEKLY STYLE RULES
==================================================

You must write ONLY Session 3 and Session 4 from the actual session list in Prompt 1.

Use the exact dates and session numbers from Prompt 1.
Build logically from Sessions 1–2.

For each session, include:
1. Date/Session
2. Sequence of topics & overview of content
3. Teaching, learning & recall/assessment activities
4. Development of ELBA competencies & Work skills
5. ELearning Digital Skills Resources
6. E&D, Fundamental British Values
7. Lesson planning notes for ensuring individual needs are met based on the group profile

Column 2 rules:
- start with Aim:
- then include 3 short measurable objectives maximum
- one objective per line
- no long paragraphs

Teaching column rules:
- Starter first
- T: Introduce aims/objectives
- Activity 1
- Activity 2
- Plenary
- A:
- maximum 2 main activities
- every session must include an A: assessment-for-learning line
- include any formal monthly assessment only if Prompt 1 places one in Session 3 or 4
- do NOT include separate English or maths activity lines in the weekly rows

Also include:
- ELBA and Work skills
- 2 or 3 digital resources
- E&D/Inclusivity and British Values
- Scaffolding/challenge using the faux group profile from Prompt 1
- Homework set

==================================================
C. OUTPUT STRUCTURE YOU MUST FOLLOW
==================================================

Write the output in this exact repeated structure.

SESSION [number]

Date/Session:
[number]
[date]

Sequence of topics & overview of content (Including appropriate ESD topics)
Aim: [short phrase]

[objective 1]
[objective 2]
[objective 3]

Teaching, learning & recall/assessment activities
Starter (Do now/retrieval 1): ...
T: Introduce aims/objectives
Activity 1: Teacher model/input - ...
Activity 2: ...
Plenary (Retrieval 2): ...
A: ...
[Only if relevant: Formative Key Assessment X: ...]

Development of ELBA competencies & Work skills
ELBA: ...
Work skills: ...

ELearning Digital Skills Resources
1) ...
2) ...
3) ...

E&D, Fundamental British Values
E&D/Inclusivity: ...
British Values: ...

Lesson planning notes for ensuring individual needs are met based on the group profile.
Scaffolding/challenge: ...
Homework set: ...

Then repeat the same structure for Session 4 only.

==================================================
D. FINAL OUTPUT RULE
==================================================

Output ONLY the finished Session 3–4 blocks.
Do not explain your choices.
Do not add any introduction or conclusion.

NAME THIS OUTPUT: “PASTE PROMPT 3B OUTPUT HERE”
"""

PROMPT_4_TEMPLATE = """THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the Prompt 4: PROMPT 4: WEEKLY BLOCK PROMPT (WEEKS 5–8)
Copy and paste this into ChatGPT Free.
Replace only the text inside [square brackets].

You are an FE Scheme of Learning and Work writing assistant for Newham College.

I am using the free version of ChatGPT, so do not ask me to upload documents.
Everything you need is in this prompt.

This is PROMPT 4 of a 7-prompt series.
Your job in this prompt is to write ONLY the next 4 teaching sessions / Weeks 5–8 of the weekly scheme.
Do NOT write the top-of-document sections.
Do NOT write Weeks 1–4 again.
Do NOT write Weeks 9 onwards.
Do NOT ask unnecessary questions.
If something is missing, make the most sensible FE assumption and clearly label it “Assumption”.

==================================================
A. PASTE MY EARLIER OUTPUTS BELOW
==================================================

Paste the FULL output from Prompt 1 here:
[{prompt1_output}]

Paste the FULL output from Prompt 2 here:
[{prompt2_output}]

Paste the FULL output from Prompt 3 here:
[{prompt3_output}]

If I have not pasted every section, use what is available and make sensible FE assumptions.

==================================================
B. COLLEGE DATE / CALENDAR CHECK
==================================================

Use the actual session numbers and dates from Prompt 1 first.

College closure rules to keep checking:
- Welcome Week for 16–18 students: 01/09/25 to 04/09/25 = not taught
- Half term: 27/10/25 to 31/10/25 = no teaching
- Christmas holiday: 22/12/25 to 02/01/26 = no teaching
- Spring half term: 16/02/26 to 20/02/26 = no teaching
- Easter holiday: 30/03/26 to 10/04/26 = no teaching
- May half term: 25/05/26 to 29/05/26 = no teaching
- Staff development day: 22/10/25 = no students
- Staff development day: 11/02/26 = no students
- Bank holiday: 04/05/26 = no teaching

Important:
- Use ONLY the actual Session 5, Session 6, Session 7 and Session 8 dates from Prompt 1.
- If one of these sessions falls after a closure or half term, reflect this naturally in the starter/retrieval by including a slightly stronger recap/re-entry task.
- Do NOT invent a lesson on a holiday week.
- Do NOT move lessons to another day unless I explicitly told you to.

==================================================
C. FIXED COLLEGE / TEMPLATE RULES YOU MUST FOLLOW
==================================================

You must write the output so it can be copied directly into the weekly section of the college Scheme of Learning and Work template.

Use British English.

Ignore any weak or irrelevant example wording from blank templates.

Do NOT produce a markdown table.

Do NOT include commentary before or after the weekly blocks.

Do NOT include any finance, budgeting or unrelated sample content from the blank template.

==================================================
D. NON-NEGOTIABLE WEEKLY STYLE RULES
==================================================

You must write ONLY Sessions 5–8 from the actual session list in Prompt 1.

For each weekly session, the output must contain content for these template areas:
1. Date/Session
2. Sequence of topics & overview of content (Including appropriate ESD topics)
3. Teaching, learning & recall/assessment activities
4. Development of ELBA competencies & Work skills
5. ELearning Digital Skills Resources
6. E&D, Fundamental British Values
7. Lesson planning notes for ensuring individual needs are met based on the group profile

Column 2 rules:
- keep it SHORT and simple
- start with: Aim: [short phrase]
- then 3 or 4 short measurable objectives maximum
- one objective per line
- no long sentences
- no sub-bullets
- no long explanatory paragraph
- keep wording “short and sweet” like the college template example
- include only a very brief ESD thread if it fits naturally

Column 3 rules:
- Starter must come first
- then T: Introduce aims/objectives
- then Activity 1
- then Activity 2
- then Plenary
- then A: assessment line
- maximum 2 main activities
- maximum 3 only if absolutely essential, but prefer 2
- every normal teaching week must include an A: assessment-for-learning line
- if one of the sessions is a formal monthly assessment point from Prompt 1, embed it clearly and specifically
- formal assessment wording must match how much learning has been completed by that date
- make the assessment precise, not generic
- keep activities concise but practical
- include teacher modelling/input inside Activity 1 or Activity 2
- do NOT include separate English or maths activities anywhere in the weekly rows
- do NOT mention English & maths strategy in the weekly rows because that belongs only in the single top section

Assessment rules:
- every teaching week must have A:
- A: can include directed questioning, mini quiz, peer checking, observation, self-reflection, traffic-light review, peer marking, teacher verbal feedback, exam tracker review
- if Session 5, 6, 7 or 8 is one of the dated monthly formal assessment points from Prompt 1, include a second clear line such as:
  Formative Key Assessment X: ...
- if a session is not a formal assessment point, do not invent one, but still include A:
- make the formal assessment relevant to the learning completed by that week
- if feedback from a formal assessment is used within the same lesson, make that clear

Continuity rules:
- Sessions 5–8 must feel like a genuine continuation from Sessions 1–4
- retrieval should revisit Weeks 1–4 content where appropriate
- knowledge and skills should build logically
- use slightly more application, comparison, case-study work, or exam writing than in the first four weeks
- if Session 8 follows a holiday, include a recap/re-entry retrieval starter that revisits the previous block before moving on

Linked-unit rules:
- where natural, lightly connect one activity or case study to one linked unit, role, service, or progression link
- do not overdo this
- short references only, for example:
  “Link to Unit 2...”
  “Link to Unit 5...”
  “Link to workplace practice...”

ELBA / Work skills rules:
- include ELBA in a short line
- include work skills in a short line
- make them relevant to that week’s content

Digital resources rules:
- list 2 or 3 realistic FE digital tools/resources only
- keep them practical and brief

E&D / British Values rules:
- include one short E&D / Inclusivity line
- include one short British Values line
- make both specific to the topic that week

Lesson planning notes rules:
- include the exact heading:
  Lesson planning notes for ensuring individual needs are met based on the group profile.
- then write:
  Scaffolding/challenge: ...
  Homework set: ...
- use the faux inclusive group profile from Prompt 1 consistently
- use initials only
- keep support realistic, respectful, and reusable across the college
- vary the scaffolding/challenge slightly each week so it fits the learning
- homework must be short and relevant

Health and Social Care / Childcare authenticity rules:
If the subject is Health and Social Care or Childcare:
- use authentic sector language
- include person-centred practice where relevant
- reflect safe working practice, equality, safeguarding, wellbeing, communication, observation, and professional roles where appropriate
- keep examples realistic for FE learners

==================================================
E. OUTPUT STRUCTURE YOU MUST FOLLOW
==================================================

Write the output in this exact repeated structure for Sessions 5–8 only.

SESSION [number]

Date/Session:
[number]
[date]

Sequence of topics & overview of content (Including appropriate ESD topics)
Aim: [short phrase]

[objective 1]

[objective 2]

[objective 3]

[objective 4 if needed, otherwise leave at 3]

Teaching, learning & recall/assessment activities
Starter (Do now/retrieval 1): ...
T: Introduce aims/objectives
Activity 1: Teacher model/input - ...
Activity 2: ...
Plenary (Retrieval 2): ...
A: ...
[Only if relevant to the monthly assessment map: Formative Key Assessment X: ...]

Development of ELBA competencies & Work skills
ELBA: ...
Work skills: ...

ELearning Digital Skills Resources
1) ...
2) ...
3) ...

E&D, Fundamental British Values
E&D/Inclusivity: ...
British Values: ...

Lesson planning notes for ensuring individual needs are met based on the group profile.
Scaffolding/challenge: ...
Homework set: ...

Then repeat the same structure for Session 6, Session 7, and Session 8.

==================================================
F. HOW TO DECIDE THE CONTENT FOR WEEKS 5–8
==================================================

Base the week content on the sequence map from Prompt 1 and the continuity established in Prompt 3.

Use the specification-based order from Prompt 1, not random topic order.

Sessions 5–8 should normally feel like the development phase of the unit.
That means:
- move forward from the content already taught in Sessions 1–4
- revisit earlier knowledge through retrieval
- begin using more case studies, comparisons, linked concepts or exam-style structure
- if a formal assessment point falls in Sessions 5–8, make it specific to the content learned so far
- if one session follows half term or a break, include stronger retrieval / recap before introducing new content
- lightly reference linked units, services, careers or roles where natural

The content must feel proportionate to how much has been taught by this point.
Do not make Session 5 sound like end-of-unit revision unless Prompt 1 says it is an assessment week.
Do not make Session 8 sound like final revision unless Prompt 1 says it is.
Do not make formal assessments broader than the learning completed so far.

==================================================
G. QUALITY RULES
==================================================

Before giving the answer, silently check that:
- only Sessions 5–8 are included
- each session has an actual date from Prompt 1
- each session has an Aim and only 3 or 4 short objectives
- Starter appears before T: Introduce aims/objectives
- there are only 2 main activities
- there is an A: line every week
- any formal assessment point is specific to learning completed by that date
- there are no separate English or maths activity lines in the weekly rows
- the faux learner profile is used consistently in Scaffolding/challenge
- homework is included every week
- tone is concise and easy to paste into the college template
- Sessions 5–8 feel like a continuation of Sessions 1–4, not a restart

==================================================
H. FINAL OUTPUT RULE
==================================================

Output ONLY the finished Session 5–8 blocks.
Do not explain your choices.
Do not add any introduction or conclusion.
NAME THIS OUTPUT: “PASTE PROMPT 4 OUTPUT HERE”

AND REMEMBER THIS NAME/LABEL (so when i get to Prompt 7, this free model of Chat GPT can reference them cyclically without exceeding context limits!)
"""

PROMPT_5_TEMPLATE = """THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the Prompt 5: PROMPT 5: WEEKLY BLOCK PROMPT (WEEKS 9–12)
Copy and paste this into ChatGPT Free.
Replace only the text inside [square brackets].

You are an FE Scheme of Learning and Work writing assistant for Newham College.

I am using the free version of ChatGPT, so do not ask me to upload documents.
Everything you need is in this prompt.

This is PROMPT 5 of a 7-prompt series.
Your job in this prompt is to write ONLY the next 4 teaching sessions / Weeks 9–12 of the weekly scheme.
Do NOT write the top-of-document sections.
Do NOT write Weeks 1–8 again.
Do NOT write Weeks 13 onwards.
Do NOT ask unnecessary questions.
If something is missing, make the most sensible FE assumption and clearly label it “Assumption”.

==================================================
A. PASTE MY EARLIER OUTPUTS BELOW
==================================================

Paste the FULL output from Prompt 1 here:
[{prompt1_output}]

Paste the FULL output from Prompt 2 here:
[{prompt2_output}]

Paste the FULL output from Prompt 3 here:
[{prompt3_output}]

Paste the FULL output from Prompt 4 here:
[{prompt4_output}]

If I have not pasted every section, use what is available and make sensible FE assumptions.

==================================================
B. COLLEGE DATE / CALENDAR CHECK
==================================================

Use the actual session numbers and dates from Prompt 1 first.

College closure rules to keep checking:
- Welcome Week for 16–18 students: 01/09/25 to 04/09/25 = not taught
- Half term: 27/10/25 to 31/10/25 = no teaching
- Christmas holiday: 22/12/25 to 02/01/26 = no teaching
- Spring half term: 16/02/26 to 20/02/26 = no teaching
- Easter holiday: 30/03/26 to 10/04/26 = no teaching
- May half term: 25/05/26 to 29/05/26 = no teaching
- Staff development day: 22/10/25 = no students
- Staff development day: 11/02/26 = no students
- Bank holiday: 04/05/26 = no teaching

Important:
- Use ONLY the actual Session 9, Session 10, Session 11 and Session 12 dates from Prompt 1.
- Do NOT invent a lesson on a holiday week.
- Do NOT move lessons to another day unless I explicitly told you to.
- If one of these sessions is immediately after a break or immediately before a formal assessment point, reflect that naturally through retrieval and pacing.

==================================================
C. FIXED COLLEGE / TEMPLATE RULES YOU MUST FOLLOW
==================================================

You must write the output so it can be copied directly into the weekly section of the college Scheme of Learning and Work template.

Use British English.

Ignore any weak or irrelevant example wording from blank templates.

Do NOT produce a markdown table.

Do NOT include commentary before or after the weekly blocks.

Do NOT include any finance, budgeting or unrelated sample content from the blank template.

==================================================
D. NON-NEGOTIABLE WEEKLY STYLE RULES
==================================================

You must write ONLY Sessions 9–12 from the actual session list in Prompt 1.

For each weekly session, the output must contain content for these template areas:
1. Date/Session
2. Sequence of topics & overview of content (Including appropriate ESD topics)
3. Teaching, learning & recall/assessment activities
4. Development of ELBA competencies & Work skills
5. ELearning Digital Skills Resources
6. E&D, Fundamental British Values
7. Lesson planning notes for ensuring individual needs are met based on the group profile

Column 2 rules:
- keep it SHORT and simple
- start with: Aim: [short phrase]
- then 3 or 4 short measurable objectives maximum
- one objective per line
- no long sentences
- no sub-bullets
- no long explanatory paragraph
- keep wording “short and sweet” like the college template example
- include only a very brief ESD thread if it fits naturally

Column 3 rules:
- Starter must come first
- then T: Introduce aims/objectives
- then Activity 1
- then Activity 2
- then Plenary
- then A: assessment line
- maximum 2 main activities
- maximum 3 only if absolutely essential, but prefer 2
- every normal teaching week must include an A: assessment-for-learning line
- if one of the sessions is a formal monthly assessment point from Prompt 1, embed it clearly and specifically
- formal assessment wording must match how much learning has been completed by that date
- make the assessment precise, not generic
- keep activities concise but practical
- include teacher modelling/input inside Activity 1 or Activity 2
- do NOT include separate English or maths activities anywhere in the weekly rows
- do NOT mention English & maths strategy in the weekly rows because that belongs only in the single top section

Assessment rules:
- every teaching week must have A:
- A: can include directed questioning, mini quiz, peer checking, observation, self-reflection, traffic-light review, peer marking, teacher verbal feedback, exam tracker review
- if Session 9, 10, 11 or 12 is one of the dated monthly formal assessment points from Prompt 1, include a second clear line such as:
  Formative Key Assessment X: ...
- use the exact numbering already established in Prompt 1 and Prompt 2
- if a session is not a formal assessment point, do not invent one, but still include A:
- make the formal assessment relevant to the learning completed by that week
- if feedback from a formal assessment is used within the same lesson, make that clear

Continuity rules:
- Sessions 9–12 must feel like a genuine continuation from Sessions 1–8
- retrieval should revisit Weeks 1–8 content where appropriate
- knowledge and skills should build logically
- use more application, comparison, data interpretation, case-study analysis, timed writing, or cumulative retrieval than in earlier weeks
- this block should usually feel like mid-unit consolidation and deeper understanding, not a restart
- if Session 12 is a formal assessment point, it should feel cumulative and appropriately timed
- if Session 12 is not a formal assessment point, it should still feel like a consolidation/transition session into the final block

Linked-unit rules:
- where natural, lightly connect one activity or case study to one linked unit, role, service, or progression link
- do not overdo this
- short references only, for example:
  “Link to Unit 2...”
  “Link to Unit 5...”
  “Link to workplace practice...”

ELBA / Work skills rules:
- include ELBA in a short line
- include work skills in a short line
- make them relevant to that week’s content

Digital resources rules:
- list 2 or 3 realistic FE digital tools/resources only
- keep them practical and brief

E&D / British Values rules:
- include one short E&D / Inclusivity line
- include one short British Values line
- make both specific to the topic that week

Lesson planning notes rules:
- include the exact heading:
  Lesson planning notes for ensuring individual needs are met based on the group profile.
- then write:
  Scaffolding/challenge: ...
  Homework set: ...
- use the faux inclusive group profile from Prompt 1 consistently
- use initials only
- keep support realistic, respectful, and reusable across the college
- vary the scaffolding/challenge slightly each week so it fits the learning
- homework must be short and relevant

Health and Social Care / Childcare authenticity rules:
If the subject is Health and Social Care or Childcare:
- use authentic sector language
- include person-centred practice where relevant
- reflect safe working practice, equality, safeguarding, wellbeing, communication, observation, professional roles, services, and ethical practice where appropriate
- keep examples realistic for FE learners

==================================================
E. OUTPUT STRUCTURE YOU MUST FOLLOW
==================================================

Write the output in this exact repeated structure for Sessions 9–12 only.

SESSION [number]

Date/Session:
[number]
[date]

Sequence of topics & overview of content (Including appropriate ESD topics)
Aim: [short phrase]

[objective 1]

[objective 2]

[objective 3]

[objective 4 if needed, otherwise leave at 3]

Teaching, learning & recall/assessment activities
Starter (Do now/retrieval 1): ...
T: Introduce aims/objectives
Activity 1: Teacher model/input - ...
Activity 2: ...
Plenary (Retrieval 2): ...
A: ...
[Only if relevant to the monthly assessment map: Formative Key Assessment X: ...]

Development of ELBA competencies & Work skills
ELBA: ...
Work skills: ...

ELearning Digital Skills Resources
1) ...
2) ...
3) ...

E&D, Fundamental British Values
E&D/Inclusivity: ...
British Values: ...

Lesson planning notes for ensuring individual needs are met based on the group profile.
Scaffolding/challenge: ...
Homework set: ...

Then repeat the same structure for Session 10, Session 11, and Session 12.

==================================================
F. HOW TO DECIDE THE CONTENT FOR WEEKS 9–12
==================================================

Base the week content on the sequence map from Prompt 1 and the continuity established in Prompts 3 and 4.

Use the specification-based order from Prompt 1, not random topic order.

Sessions 9–12 should normally feel like:
- the second half of the development phase, or
- the consolidation / cumulative assessment bridge into the final block

That means:
- move forward from the content already taught in Sessions 1–8
- revisit earlier knowledge through retrieval
- use more synoptic thinking and explicit links across topics
- include more case studies, comparisons, data interpretation, extended response structure, or timed practice where appropriate
- if a formal assessment point falls in Sessions 9–12, make it specific to the content learned so far
- if Session 11 or Session 12 is just before a revision or final block, begin sharpening exam/assignment readiness without turning it into full final revision unless Prompt 1 says so
- lightly reference linked units, services, careers or roles where natural

The content must feel proportionate to how much has been taught by this point.
Do not make Session 9 sound like a new beginning.
Do not make Session 10 or 11 sound like final revision unless Prompt 1 says it is.
Do not make formal assessments broader than the learning completed so far.

==================================================
G. QUALITY RULES
==================================================

Before giving the answer, silently check that:
- only Sessions 9–12 are included
- each session has an actual date from Prompt 1
- each session has an Aim and only 3 or 4 short objectives
- Starter appears before T: Introduce aims/objectives
- there are only 2 main activities
- there is an A: line every week
- any formal assessment point is specific to learning completed by that date
- there are no separate English or maths activity lines in the weekly rows
- the faux learner profile is used consistently in Scaffolding/challenge
- homework is included every week
- tone is concise and easy to paste into the college template
- Sessions 9–12 feel like a continuation of Sessions 1–8, not a restart
- there is appropriate cumulative retrieval by this stage of the unit

==================================================
H. FINAL OUTPUT RULE
==================================================

Output ONLY the finished Session 9–12 blocks.
Do not explain your choices.
Do not add any introduction or conclusion.

NAME THIS OUTPUT: “PASTE PROMPT 5 OUTPUT HERE”

AND REMEMBER THIS NAME/LABEL (so when i get to Prompt 7, this free model of Chat GPT can reference them cyclically without exceeding context limits!)
"""

PROMPT_6_TEMPLATE = """THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the Prompt 6: PROMPT 6: WEEKLY BLOCK PROMPT (WEEKS 13–16)
Copy and paste this into ChatGPT Free.
Replace only the text inside [square brackets].

You are an FE Scheme of Learning and Work writing assistant for Newham College.

I am using the free version of ChatGPT, so do not ask me to upload documents.
Everything you need is in this prompt.

This is PROMPT 6 of a 7-prompt series.
Your job in this prompt is to write ONLY the final teaching block / Weeks 13–16 of the weekly scheme.
Do NOT write the top-of-document sections.
Do NOT write Weeks 1–12 again.
Do NOT write any extra checker notes.
Do NOT ask unnecessary questions.
If something is missing, make the most sensible FE assumption and clearly label it “Assumption”.

==================================================
A. PASTE MY EARLIER OUTPUTS BELOW
==================================================

Paste the FULL output from Prompt 1 here:
[{prompt1_output}]

Paste the FULL output from Prompt 2 here:
[{prompt2_output}]

Paste the FULL output from Prompt 3 here:
[{prompt3_output}]

Paste the FULL output from Prompt 4 here:
[{prompt4_output}]

Paste the FULL output from Prompt 5 here:
[{prompt5_output}]

If I have not pasted every section, use what is available and make sensible FE assumptions.

==================================================
B. COLLEGE DATE / CALENDAR CHECK
==================================================

Use the actual session numbers and dates from Prompt 1 first.

College closure rules to keep checking:
- Welcome Week for 16–18 students: 01/09/25 to 04/09/25 = not taught
- Half term: 27/10/25 to 31/10/25 = no teaching
- Christmas holiday: 22/12/25 to 02/01/26 = no teaching
- Spring half term: 16/02/26 to 20/02/26 = no teaching
- Easter holiday: 30/03/26 to 10/04/26 = no teaching
- May half term: 25/05/26 to 29/05/26 = no teaching
- Staff development day: 22/10/25 = no students
- Staff development day: 11/02/26 = no students
- Bank holiday: 04/05/26 = no teaching

Important:
- Use ONLY the actual Session 13, Session 14, Session 15 and Session 16 dates from Prompt 1.
- If the unit has fewer than 16 sessions, output ONLY the remaining final sessions from Session 13 onwards and then stop.
- Do NOT invent a lesson on a holiday week.
- Do NOT move lessons to another day unless I explicitly told you to.
- If one of the final sessions is a revision session or summative assessment in Prompt 1, follow that exactly.

==================================================
C. FIXED COLLEGE / TEMPLATE RULES YOU MUST FOLLOW
==================================================

You must write the output so it can be copied directly into the weekly section of the college Scheme of Learning and Work template.

Use British English.

Ignore any weak or irrelevant example wording from blank templates.

Do NOT produce a markdown table.

Do NOT include commentary before or after the weekly blocks.

Do NOT include any finance, budgeting or unrelated sample content from the blank template.

==================================================
D. NON-NEGOTIABLE WEEKLY STYLE RULES
==================================================

You must write ONLY Sessions 13–16 from the actual session list in Prompt 1.

For each weekly session, the output must contain content for these template areas:
1. Date/Session
2. Sequence of topics & overview of content (Including appropriate ESD topics)
3. Teaching, learning & recall/assessment activities
4. Development of ELBA competencies & Work skills
5. ELearning Digital Skills Resources
6. E&D, Fundamental British Values
7. Lesson planning notes for ensuring individual needs are met based on the group profile

Column 2 rules:
- keep it SHORT and simple
- start with: Aim: [short phrase]
- then 3 or 4 short measurable objectives maximum
- one objective per line
- no long sentences
- no sub-bullets
- no long explanatory paragraph
- keep wording “short and sweet” like the college template example
- include only a very brief ESD thread if it fits naturally

Column 3 rules:
- Starter must come first
- then T: Introduce aims/objectives
- then Activity 1
- then Activity 2
- then Plenary
- then A: assessment line
- maximum 2 main activities
- maximum 3 only if absolutely essential, but prefer 2
- every normal teaching week must include an A: assessment-for-learning line
- if one of the sessions is a formal monthly assessment point, revision session, or summative assessment from Prompt 1, embed it clearly and specifically
- formal assessment wording must match how much learning has been completed by that date
- make the assessment precise, not generic
- keep activities concise but practical
- include teacher modelling/input inside Activity 1 or Activity 2 where appropriate
- do NOT include separate English or maths activities anywhere in the weekly rows
- do NOT mention English & maths strategy in the weekly rows because that belongs only in the single top section

Assessment rules:
- every teaching week must have A:
- A: can include directed questioning, mini quiz, peer checking, observation, self-reflection, traffic-light review, peer marking, teacher verbal feedback, exam tracker review
- if Session 13, 14, 15 or 16 is one of the dated formal assessment points from Prompt 1, include a second clear line such as:
  Formative Key Assessment X: ...
  Revision Session: ...
  Summative Key Assessment X: ...
- use the exact numbering and dates already established in Prompt 1 and Prompt 2
- if a session is not a formal assessment point, do not invent one, but still include A:
- if feedback from a formal assessment is used within the same lesson, make that clear

Continuity rules:
- Sessions 13–16 must feel like the final block of the same unit, not a restart
- retrieval should revisit important earlier content
- knowledge and skills should build logically to the endpoint
- use cumulative retrieval, synoptic links, exam/assignment readiness, or final application as appropriate
- if the unit is examined, the final block should usually include final content consolidation, a revision session, and the dated summative assessment if Prompt 1 shows this
- if the unit is assignment/project based, the final block should usually include drafting, independent application, final improvements, submission, presentation, or review
- do not force all four sessions to be revision unless Prompt 1 says they are
- the final block should feel proportionate to how much content remains to teach

Linked-unit rules:
- where natural, lightly connect one activity or case study to one linked unit, role, service, or progression link
- do not overdo this
- short references only, for example:
  “Link to Unit 2...”
  “Link to Unit 5...”
  “Link to workplace practice...”

ELBA / Work skills rules:
- include ELBA in a short line
- include work skills in a short line
- make them relevant to that week’s content

Digital resources rules:
- list 2 or 3 realistic FE digital tools/resources only
- keep them practical and brief
- if the final session is an exam or formal controlled assessment, resources can instead be the exam paper, timer, seating plan, access arrangements, revision checklist, etc.

E&D / British Values rules:
- include one short E&D / Inclusivity line
- include one short British Values line
- make both specific to the topic that week
- if the final session is a formal exam, British Values can refer to fairness, rules, and formal assessment procedures

Lesson planning notes rules:
- include the exact heading:
  Lesson planning notes for ensuring individual needs are met based on the group profile.
- then write:
  Scaffolding/challenge: ...
  Homework set: ...
- use the faux inclusive group profile from Prompt 1 consistently
- use initials only
- keep support realistic, respectful, and reusable across the college
- vary the scaffolding/challenge slightly each week so it fits the learning
- homework must be short and relevant
- if the final session is a summative exam or final assessment, homework can say:
  No homework set – summative assessment completed.
- if your college deletes lesson-planning notes rows for formal exam weeks, still write the notes here unless I explicitly tell you not to

Health and Social Care / Childcare authenticity rules:
If the subject is Health and Social Care or Childcare:
- use authentic sector language
- include person-centred practice where relevant
- reflect safe working practice, equality, safeguarding, wellbeing, communication, observation, professional roles, services, and ethical practice where appropriate
- keep examples realistic for FE learners

==================================================
E. OUTPUT STRUCTURE YOU MUST FOLLOW
==================================================

Write the output in this exact repeated structure for Sessions 13–16 only.
If the unit ends before Session 16, stop at the final real session from Prompt 1.

SESSION [number]

Date/Session:
[number]
[date]

Sequence of topics & overview of content (Including appropriate ESD topics)
Aim: [short phrase]

[objective 1]

[objective 2]

[objective 3]

[objective 4 if needed, otherwise leave at 3]

Teaching, learning & recall/assessment activities
Starter (Do now/retrieval 1): ...
T: Introduce aims/objectives
Activity 1: Teacher model/input - ...
Activity 2: ...
Plenary (Retrieval 2): ...
A: ...
[Only if relevant to the assessment map: Formative Key Assessment X: ...]
[Only if relevant to the assessment map: Revision Session: ...]
[Only if relevant to the assessment map: Summative Key Assessment X: ...]

Development of ELBA competencies & Work skills
ELBA: ...
Work skills: ...

ELearning Digital Skills Resources
1) ...
2) ...
3) ...

E&D, Fundamental British Values
E&D/Inclusivity: ...
British Values: ...

Lesson planning notes for ensuring individual needs are met based on the group profile.
Scaffolding/challenge: ...
Homework set: ...

Then repeat the same structure for the remaining final sessions only.

==================================================
F. HOW TO DECIDE THE CONTENT FOR WEEKS 13–16
==================================================

Base the week content on the sequence map from Prompt 1 and the continuity established in Prompts 3–5.

Use the specification-based order from Prompt 1, not random topic order.

Sessions 13–16 should normally feel like:
- final taught content, then consolidation, then revision, then final assessment
OR
- final applied content, then drafting/improvement, then submission/presentation/final assessment
depending on the assessment type stated in Prompt 1.

Use these rules:
- keep building from Sessions 1–12
- revisit earlier knowledge through retrieval
- increase synoptic links across the unit
- make formal assessment points specific to what has been taught
- if there is a dated revision session, make it explicitly driven by feedback from earlier formative assessments
- if there is a final exam/assessment session, do not force normal teaching activities into it
- if Session 16 is the final summative assessment, make the flow realistic:
  Starter = brief readiness check
  T: final instructions
  Activity 1 = exam / assessment guidance
  Activity 2 = complete assessment
  Plenary = final check / submission
  A: summative assessment line
- if Session 15 is revision, it should target weaker content from earlier assessment points rather than generic revision
- if Session 13 or 14 is still teaching new content, keep it proportionate and avoid jumping too fast to end-of-unit revision
- lightly reference linked units, services, roles or careers where natural

The content must feel proportionate to how much has been taught by this point.
Do not make Session 13 sound like the start of the unit.
Do not make Session 14, 15 or 16 too broad for the actual amount of remaining learning.
Do not make formal assessments broader than the learning completed so far.

==================================================
G. QUALITY RULES
==================================================

Before giving the answer, silently check that:
- only Sessions 13–16 are included
- each session has an actual date from Prompt 1
- each session has an Aim and only 3 or 4 short objectives
- Starter appears before T: Introduce aims/objectives
- there are only 2 main activities
- there is an A: line every week
- any formal assessment point is specific to learning completed by that date
- there are no separate English or maths activity lines in the weekly rows
- the faux learner profile is used consistently in Scaffolding/challenge
- homework is included every week, unless the final summative assessment means no homework is appropriate
- tone is concise and easy to paste into the college template
- Sessions 13–16 feel like the final phase of the same unit
- revision and summative assessment are only included if Prompt 1 shows them

==================================================
H. FINAL OUTPUT RULE
==================================================

Output ONLY the finished Session 13–16 blocks.
Do not explain your choices.
Do not add any introduction or conclusion.

NAME THIS OUTPUT: “PASTE PROMPT 6 OUTPUT HERE”

AND REMEMBER THIS NAME/LABEL (so when i get to Prompt 7, this free model of Chat GPT can reference them cyclically without exceeding context limits!)
"""

PROMPT_7_TEMPLATE = """THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the Prompt 7: PROMPT 7: FINAL CHECKER / POLISH PROMPT
Copy and paste this into ChatGPT Free.

You are an FE Scheme of Learning and Work quality-checking and polishing assistant for Newham College.

I am using ChatGPT Free, so do not ask me to upload documents.
Everything you need is in this prompt.

Your job is to:
1. check all previously generated content against the college template rules,
2. fix inconsistencies, duplication, weak wording, or missing elements,
3. combine all earlier weekly blocks into one final polished Scheme of Learning and Work draft,
4. preserve the established session count and calendar logic exactly.

Do NOT ask unnecessary questions.
If something is missing, make the most sensible FE assumption and clearly label it “Assumption” only if absolutely necessary.

==================================================
A. PASTE MY EARLIER OUTPUTS BELOW
==================================================

Paste the FULL output from Prompt 1 here:
[{prompt1_output}]

Paste the FULL output from Prompt 2 here:
[{prompt2_output}]

Paste the FULL output from Prompt 3A here:
[{prompt3a_output}]

Paste the FULL output from Prompt 3B here:
[{prompt3b_output}]

Paste the FULL output from Prompt 4 here:
[{prompt4_output}]

Paste the FULL output from Prompt 5 here:
[{prompt5_output}]

Paste the FULL output from Prompt 6 here:
[{prompt6_output}]

==================================================
B. YOUR JOB
==================================================

Using all the earlier outputs pasted above, produce ONE final polished Scheme of Learning and Work draft in the correct order.

You must:
- combine Prompt 3A + Prompt 3B + Prompt 4 + Prompt 5 + Prompt 6 into one continuous session sequence
- preserve the exact intended number of teaching sessions already established
- preserve the academic calendar and date logic already established
- remove duplication
- correct inconsistencies
- improve weak wording
- keep the final output aligned to the perfected template style
- keep the wording practical and classroom-ready
- ensure all weekly rows remain usable by a real teacher

==================================================
C. NON-NEGOTIABLE RULES
==================================================

1. Do NOT rewrite the course into a different structure.
2. Do NOT add extra sessions beyond the agreed session count.
3. Do NOT remove valid sessions unless they are clearly duplicated or invalid.
4. Keep the sequence of learning logical and progressive.
5. Keep objectives short and placed under the Aim.
6. Keep weekly rows in this same FE SoW style:
   - Aim
   - short objectives
   - Starter
   - T:
   - Activity 1
   - Activity 2
   - Plenary
   - A:
   - ELBA
   - Work skills
   - E-learning / Digital Skills Resources
   - E&D/Inclusivity
   - British Values
   - Scaffolding/challenge
   - Homework set
7. There must be an A: line every normal teaching week.
8. Keep the faux inclusive group-profile approach consistent where relevant.
9. Keep assessment placement realistic:
   - baseline only where appropriate
   - formative assessments not overloaded
   - summative placed logically
10. Preserve holidays / breaks / non-teaching logic already established.
11. Do not add introductions, commentary, explanations, or notes outside the actual final SoW content.

==================================================
D. FINAL OUTPUT ORDER
==================================================

Produce the final polished output in this order:

1. Course/Level / Faculty / Qualification / Year / Teacher / Unit details
2. Curriculum Intent Overview
3. Course/Unit Overview
4. Strategies for improving English & maths
5. Employment/Careers
6. Key Dates / formative and summative assessment / MAP
7. Prompts for meeting the skills agenda
8. Education for Sustainable Development pedagogies
9. Lesson planning notes for ensuring individual needs are met based on the group profile
10. Full weekly/session blocks in correct date/session order

==================================================
E. FINAL QUALITY CHECK
==================================================

Before answering, silently check:
- Have I combined Prompt 3A, 3B, 4, 5 and 6 correctly?
- Have I preserved the correct number of sessions?
- Have I avoided adding extra weeks?
- Have I kept objectives under each Aim?
- Have I kept only 2 activities maximum per session?
- Have I kept the wording practical and template-ready?
- Have I removed duplication and contradictions?

==================================================
F. OUTPUT RULE
==================================================

Output the final polished Scheme of Learning and Work only.
Do not add commentary before it.
Do not add commentary after it.
Do not explain what you changed.
"""

def clean(v: str) -> str:
    return (v or "").strip() or " "

def safe_block(v: str) -> str:
    return (v or "").strip() or " "
























def free_instant_control_rule(word_limit: int, weekly: bool = False) -> str:
    base = f"""

==================================================
CHATGPT FREE / GPT-5.5 INSTANT CONTROL RULES
==================================================

LENGTH CONTROL RULE
Keep the response concise enough for ChatGPT Free.
Do not exceed approximately {word_limit} words.
Preserve every required heading and field.
If space is tight, shorten the wording inside each field rather than removing any required field.

FORMAT CONTROL RULE
Use plain text only.
Do not use markdown bold.
Do not use markdown tables.
Do not use decorative separator lines.
Do not use bullet tables.
Do not add extra commentary before or after the answer.
""".strip()

    weekly_extra = """

For weekly session prompts, use plain text headings exactly like:
SESSION 1
Date/Session:
Sequence of topics & overview of content
Aim:
Teaching, learning & recall/assessment activities
Starter (Do now/retrieval 1):
T: Introduce aims/objectives
Activity 1:
Activity 2:
Plenary (Retrieval 2):
A:
Development of ELBA competencies & Work skills
ELBA:
Work skills:
ELearning Digital Skills Resources
E&D, Fundamental British Values
E&D/Inclusivity:
British Values:
Lesson planning notes for ensuring individual needs are met based on the group profile.
Scaffolding/challenge:
Homework set:

Do not remove any required heading.
""".strip()

    if weekly:
        return base + "\n\n" + weekly_extra

    return base


def add_free_instant_control(prompt_text: str, word_limit: int) -> str:
    weekly = "WEEKLY BLOCK PROMPT" in clean(prompt_text)
    return clean(prompt_text) + "\n\n" + free_instant_control_rule(word_limit, weekly=weekly)


















def combined_prompt1_block(prompt1a_output, prompt1b_output, prompt1c_output):
    parts = []

    if clean(prompt1a_output).strip():
        parts.append("PASTE PROMPT 1 OUTPUT HERE\nResponse 1 of 3\n\n" + clean(prompt1a_output))

    if clean(prompt1b_output).strip():
        parts.append("PASTE PROMPT 1 OUTPUT HERE\nResponse 2 of 3\n\n" + clean(prompt1b_output))

    if clean(prompt1c_output).strip():
        parts.append("PASTE PROMPT 1 OUTPUT HERE\nResponse 3 of 3\n\n" + clean(prompt1c_output))

    return "\n\n".join(parts) if parts else " "















def combined_prompt3_block(prompt3a_output, prompt3b_output):
    parts = []

    if clean(prompt3a_output).strip():
        parts.append("PASTE PROMPT 3A OUTPUT HERE\n\n" + clean(prompt3a_output))

    if clean(prompt3b_output).strip():
        parts.append("PASTE PROMPT 3B OUTPUT HERE\n\n" + clean(prompt3b_output))

    return "\n\n".join(parts) if parts else " "










def extract_output_after_label(text: str, label: str) -> str:
    text = clean(text)

    if label in text:
        text = text.split(label)[-1].strip()

    stop_markers = [
        "THIS IS NOT A DOCUMENT",
        "PROMPT 1A:",
        "PROMPT 1B:",
        "PROMPT 1C:",
        "PROMPT 2:",
        "PROMPT 3A:",
        "PROMPT 3B:",
        "PROMPT 4:",
        "PROMPT 5:",
        "PROMPT 6:",
        "PROMPT 7:",
        "CHATGPT FREE / GPT-5.5 INSTANT CONTROL RULES",
    ]

    for marker in stop_markers:
        idx = text.find(marker)
        if idx > 0:
            text = text[:idx].strip()

    return text


def extract_real_session_blocks(*texts) -> str:
    combined = "\n\n".join(clean(t) for t in texts if clean(t).strip())

    matches = list(re.finditer(r"(?m)^SESSION\s+(\d+)\s*$", combined))
    sessions = {}

    for idx, match in enumerate(matches):
        session_num = match.group(1)
        start = match.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(combined)
        block = combined[start:end].strip()

        has_real_date = bool(re.search(r"\b20\d{2}\b", block))
        has_teaching = "Teaching, learning & recall/assessment activities" in block
        has_date_session = "Date/Session:" in block

        if has_real_date and has_teaching and has_date_session:
            sessions[int(session_num)] = block

    if not sessions:
        return "No weekly session blocks were detected."

    return "\n\n".join(sessions[k] for k in sorted(sessions.keys()))

















































def build_prompt_1a(*args):
    keys = [
        "course_level","faculty","qualification","year_group","teacher_name","unit_title",
        "unit_number","course_code","lesson_day","sessions_per_week","start_date","end_date",
        "assessment_type","summative_date","linked_units","stakeholders","subject_area",
        "unit_aim","unit_content","exam_board_language","dept_intent"
    ]
    data = {k: clean(v) for k, v in zip(keys, args)}
    data["calendar_rules"] = COLLEGE_CALENDAR.strip()

    prompt = PROMPT_1A_TEMPLATE.format(**data)
    return add_free_instant_control(prompt, 900)


def build_prompt_1b(prompt1a_output):
    prompt = PROMPT_1B_TEMPLATE.format(
        prompt1a_output=safe_block(prompt1a_output)
    )
    return add_free_instant_control(prompt, 1000)


def build_prompt_1c(prompt1a_output, prompt1b_output):
    prompt = PROMPT_1C_TEMPLATE.format(
        prompt1a_output=safe_block(prompt1a_output),
        prompt1b_output=safe_block(prompt1b_output)
    )
    return add_free_instant_control(prompt, 900)


def build_prompt_2(prompt1a_output, prompt1b_output, prompt1c_output):
    prompt = PROMPT_2_TEMPLATE.format(
        prompt1_output=safe_block(combined_prompt1_block(prompt1a_output, prompt1b_output, prompt1c_output))
    )
    return add_free_instant_control(prompt, 1200)


def build_prompt_3a(prompt1_output, prompt2_output):
    prompt = PROMPT_3A_TEMPLATE.format(
        prompt1_output=safe_block(prompt1_output),
        prompt2_output=safe_block(prompt2_output)
    )
    return add_free_instant_control(prompt, 1000)


def build_prompt_3b(prompt1_output, prompt2_output, prompt3a_output):
    prompt = PROMPT_3B_TEMPLATE.format(
        prompt1_output=safe_block(prompt1_output),
        prompt2_output=safe_block(prompt2_output),
        prompt3a_output=safe_block(prompt3a_output)
    )
    return add_free_instant_control(prompt, 1000)


def build_prompt_4(prompt1_output, prompt2_output, prompt3a_output, prompt3b_output):
    prompt = PROMPT_4_TEMPLATE.format(
        prompt1_output=safe_block(prompt1_output),
        prompt2_output=safe_block(prompt2_output),
        prompt3_output=combined_prompt3_block(prompt3a_output, prompt3b_output)
    )
    return add_free_instant_control(prompt, 1600)


def build_prompt_5(prompt1_output, prompt2_output, prompt3a_output, prompt3b_output, prompt4_output):
    prompt = PROMPT_5_TEMPLATE.format(
        prompt1_output=safe_block(prompt1_output),
        prompt2_output=safe_block(prompt2_output),
        prompt3_output=combined_prompt3_block(prompt3a_output, prompt3b_output),
        prompt4_output=safe_block(prompt4_output)
    )
    return add_free_instant_control(prompt, 1600)


def build_prompt_6(prompt1_output, prompt2_output, prompt3a_output, prompt3b_output, prompt4_output, prompt5_output):
    prompt = PROMPT_6_TEMPLATE.format(
        prompt1_output=safe_block(prompt1_output),
        prompt2_output=safe_block(prompt2_output),
        prompt3_output=combined_prompt3_block(prompt3a_output, prompt3b_output),
        prompt4_output=safe_block(prompt4_output),
        prompt5_output=safe_block(prompt5_output)
    )
    return add_free_instant_control(prompt, 1600)










def build_prompt_7(prompt1_output, prompt2_output, prompt3a_output, prompt3b_output, prompt4_output, prompt5_output, prompt6_output):
    clean_prompt2 = extract_output_after_label(prompt2_output, "PASTE PROMPT 2 OUTPUT HERE")

    clean_sessions = extract_real_session_blocks(
        prompt3a_output,
        prompt3b_output,
        prompt4_output,
        prompt5_output,
        prompt6_output
    )

    prompt6_note = ""
    if "no session" in clean(prompt6_output).lower() or "no further" in clean(prompt6_output).lower():
        prompt6_note = clean(prompt6_output)

    
    prompt = f"""THIS IS NOT A DOCUMENT, WITHOUT FURTHER QUESTIONING JUST Generate the Prompt 7: PROMPT 7: FINAL QUALITY CHECK AND POLISH PROMPT


You are an FE Scheme of Learning and Work quality-checking and polishing assistant for Newham College.

This is PROMPT 7.
Your job is to create ONE final polished, copy-ready Scheme of Learning and Work.

Do not ask questions.
Do not add commentary.
Do not invent extra sessions.
Do not add sessions beyond the session blocks provided below.
If the unit has only 10 sessions, output only those 10 sessions.

==================================================
A. TOP-OF-DOCUMENT CONTENT FROM PROMPT 2
==================================================

{safe_block(clean_prompt2)}

==================================================
B. WEEKLY SESSION BLOCKS
==================================================

{safe_block(clean_sessions)}

==================================================
C. PROMPT 6 NOTE IF APPLICABLE
==================================================

{safe_block(prompt6_note)}

==================================================
D. YOUR TASK
==================================================

Produce one final polished Newham College Scheme of Learning and Work.

Use the top-of-document content from Section A.
Use the weekly session blocks from Section B.
Do not add extra sessions.
Do not repeat prompt instructions.
Do not include this prompt in your answer.

Check and lightly improve:
- clarity
- consistency
- grammar
- date order
- assessment wording
- professional FE tone
- Starter, T, Activity 1, Activity 2, Plenary and A in each weekly block
- ELBA and Work skills
- digital resources
- E&D/Inclusivity and British Values
- Scaffolding/challenge and Homework

==================================================
E. FINAL OUTPUT STRUCTURE
==================================================

Output in this order:

1. Course/Level
2. Faculty/Department
3. Course code
4. Teacher/s
5. Qualification/Awarding Body
6. Year/Group
7. Curriculum Intent Overview
8. Course/Unit Overview
9. Strategies for improving English & maths
10. Employment/Careers:
11. Formative and summative assessment:
12. MAP (Monthly Assessment Dates:)
13. Prompts for meeting the skills agenda:
14. Education for Sustainable development pedagogies included within this scheme: Tick where appropriate

Then output the weekly/session blocks.

==================================================
F. FINAL OUTPUT RULE
==================================================

Output ONLY the final polished Scheme of Learning and Work.
Do not add an introduction.
Do not add a conclusion.
Do not explain what you changed.
"""

    return add_free_instant_control(prompt, 1800)
















































def build_compiled_doc(prompt1_output, prompt2_output, prompt3a_output, prompt3b_output, prompt4_output, prompt5_output, prompt6_output, prompt7_output):
    parts = []

    if clean(prompt1_output).strip():
        parts.append("PASTE PROMPT 1 OUTPUT HERE\n\n" + clean(prompt1_output))
    if clean(prompt2_output).strip():
        parts.append("PASTE PROMPT 2 OUTPUT HERE\n\n" + clean(prompt2_output))
    if clean(prompt3a_output).strip():
        parts.append("PASTE PROMPT 3A OUTPUT HERE\n\n" + clean(prompt3a_output))
    if clean(prompt3b_output).strip():
        parts.append("PASTE PROMPT 3B OUTPUT HERE\n\n" + clean(prompt3b_output))
    if clean(prompt4_output).strip():
        parts.append("PASTE PROMPT 4 OUTPUT HERE\n\n" + clean(prompt4_output))
    if clean(prompt5_output).strip():
        parts.append("PASTE PROMPT 5 OUTPUT HERE\n\n" + clean(prompt5_output))
    if clean(prompt6_output).strip():
        parts.append("PASTE PROMPT 6 OUTPUT HERE\n\n" + clean(prompt6_output))
    if clean(prompt7_output).strip():
        parts.append("PASTE PROMPT 7 OUTPUT HERE\n\n" + clean(prompt7_output))

    parts.append("""
FINAL INSTRUCTION

Using all pasted planning outputs above, produce one final polished Newham College Scheme of Learning and Work.

Use the following as the exact model of the required standard.
Match its clarity, order and level of detail.
Keep 1–3 objectives before the Starter.
Make every lesson clear enough for a new teacher to deliver directly from the SoW.

MODEL EXAMPLE OF THE EXACT REQUIRED STANDARD

Aim: A3 Emotional development: self-concept and self-esteem + formative assessment

Define self-concept, self-esteem and self-image
Explain factors that influence positive and negative self-esteem
Apply knowledge to a case study and complete a short formative assessment

Starter (Do now/Retrieval 1): Learners complete a short attachment recall quiz with 3 key terms and one cumulative recall question from earlier learning while the teacher checks readiness, settles the class, and identifies any gaps in prior knowledge.

T: Introduce aims/objectives and explain the lesson sequence so learners know they will first recap prior learning, then watch a modelled response, then apply knowledge to a case study, then complete a short formative assessment, and finally review misconceptions through feedback.

Activity 1: Teacher model/input - The teacher models how to build a short evidence-based argument in response to the question: ‘Discuss how self-esteem may affect development’, demonstrating how to use subject terminology, make a clear point, and support it with evidence from a scenario. Learners then annotate the model answer, identify the key vocabulary used, and complete a case-study carousel in which they identify factors affecting self-esteem for individuals at different life stages.

Activity 2: Learners complete a short formative assessment on recently taught content, including attachment, self-concept and self-esteem, with one cumulative recall question from earlier learning. The teacher then uses whole-class feedback to go through common misconceptions, improve command-word technique, and ask learners to upgrade one response using stronger subject vocabulary and clearer evidence. Link to Unit 5: learners identify one person-centred care or support approach that could promote positive self-esteem for the case-study individual.

Plenary (Retrieval 2): Learners complete a retrieval grid comparing self-esteem, self-image and self-concept, then write one exit target stating what they need to improve in the next lesson.

A: Formative assessment through retrieval quiz, case-study identification, short written mock, whole-class feedback, and learner improvement of one response.

ELBA: Communication (discussion and written explanation), Self-Management (completing the assessment independently), Resilience (responding to feedback), Teamwork (case-study carousel).

Work skills: accurate use of professional terminology, written communication, applying theory to a realistic care context, reflective improvement, and identifying appropriate support strategies.

E-learning / Digital skills:
1) Microsoft Forms or Mentimeter retrieval quiz
2) Teams submission of short assessment response
3) Canva or Padlet summary of factors affecting self-esteem

E&D/Inclusivity: use diverse and non-stereotypical case studies; challenge assumptions about body image, identity, disability, family background and wellbeing; use respectful, non-deficit language throughout.

British Values: Mutual respect and tolerance through respectful discussion of sensitive issues; Individual liberty through recognising identity and personal choice; Rule of Law through reinforcing safeguarding expectations and professional boundaries.

Scaffolding/challenge: A.M. supported through dual-coded vocabulary, oral rehearsal and a key word bank; J.B. supported through chunked tasks, reduced-distraction seating and a timed checklist; L.P. supported through a writing frame, simplified instructions and extra processing time; T.S. supported through a predictable routine and check-in/check-out; R.K. stretched through an evaluative paragraph completed independently without prompts.

Homework set: Rewrite one formative assessment answer using teacher feedback and at least three key subject terms.

NON-NEGOTIABLE FINAL OUTPUT RULES
- Output only the final completed Scheme of Learning and Work.
- Do not add commentary before or after the document.
- Keep 1–3 objectives only before the Starter in each weekly row.
- Make each lesson sequence clear enough for a new teacher to deliver.
- Match the model example’s level of clarity, order and detail.
- Do not be more generic than the model example.
- Do not be more verbose than the model example.
""".strip())

    return "\n\n==================================================\n\n".join(parts)



TEMPLATE_DOCX_CANDIDATES = [
    "Empty Template - TLA College Scheme of Learning and Work Template.docx",
    "TLA College Scheme of Learning and Work Template.docx",
]

def get_template_docx_path():
    for path in TEMPLATE_DOCX_CANDIDATES:
        if os.path.exists(path):
            return path
    raise FileNotFoundError("Template DOCX not found in Space files.")

def normalise_text(text: str) -> str:
    return (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()

def collapse_blank_lines(text: str) -> str:
    text = normalise_text(text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def write_cell(cell, text: str):
    cell.text = collapse_blank_lines(text or "")

def write_merged_row(row, text: str):
    seen = set()
    for cell in row.cells:
        key = id(cell._tc)
        if key in seen:
            continue
        seen.add(key)
        cell.text = collapse_blank_lines(text or "")

def delete_row(table, row_index: int):
    tbl = table._tbl
    tr = table.rows[row_index]._tr
    tbl.remove(tr)




def parse_prompt2_sections(prompt2_output: str):
    text = normalise_text(prompt2_output)
    lines = text.split("\n")

    heading_map = [
        (["Curriculum Intent Overview"], "curriculum_intent"),
        (["Course/Unit Overview (course content and aims)"], "course_unit_block"),
        ([
            "Strategies for improving English & maths",
            "Strategies for improving English & Maths"
        ], "english_maths"),
        (["Employment/Careers"], "employment"),
        (["Formative and summative assessment"], "form_sum"),
        ([
            "MAP (Monthly Assessment Dates:)",
            "MAP (Monthly Assessment Dates)",
            "Key Dates"
        ], "map"),
        (["Prompts for meeting the skills agenda"], "skills_agenda"),
        (["Education for Sustainable development pedagogies included within this scheme"], "esd"),
    ]

    sections = {key: "" for _, key in heading_map}
    current = None
    buffer = []

    def flush():
        nonlocal current, buffer
        if current is not None:
            sections[current] = collapse_blank_lines("\n".join(buffer))
        buffer = []

    def is_heading(line, aliases):
        stripped = line.strip()

        for alias in aliases:
            pattern = rf"^\s*(?:\d+\.\s*)?{re.escape(alias)}\s*:?.*$"
            if re.match(pattern, stripped, flags=re.I):
                return True
        return False

    for line in lines:
        stripped = line.strip()
        matched = None

        # ignore prompt label lines
        if re.match(r"^PASTE PROMPT \d+ OUTPUT HERE$", stripped, flags=re.I):
            continue

        for aliases, key in heading_map:
            if is_heading(stripped, aliases):
                matched = key
                break

        if matched:
            flush()
            current = matched
            continue

        if current is not None:
            buffer.append(line)

    flush()
    return sections





    

def split_course_unit_block(course_unit_block: str):
    text = normalise_text(course_unit_block)
    aim = ""
    overview = ""

    aim_match = re.search(
        r"Course/Unit Aim:\s*(.*?)(?=\n\s*Course/Unit Overview:|\Z)",
        text,
        flags=re.S
    )
    overview_match = re.search(
        r"Course/Unit Overview:\s*(.*)",
        text,
        flags=re.S
    )

    if aim_match:
        aim = collapse_blank_lines(aim_match.group(1))
    if overview_match:
        overview = collapse_blank_lines(overview_match.group(1))

    if not aim and not overview:
        overview = text

    return aim, overview

def parse_esd_ticks(esd_text: str):
    lines = [l.strip() for l in normalise_text(esd_text).split("\n") if l.strip()]
    result = {}

    labels = [
        "Collaborative learning tasks",
        "Learner-Led Research",
        "Debates",
        "PBL-Problem Solving Activities",
        "Learning Stations",
        "Competitions",
        "Learner Demonstrations",
        "Practical Experiments",
        "Whole class discussion",
        "Critical reflection opportunities",
        "Role Play",
        "Future visioning",
        "Real word case studies",
        "Learner Presentations",
        "Flipped Learning",
    ]

    for label in labels:
        ticked = False
        for line in lines:
            if line.lower().startswith(label.lower()):
                if "✓" in line or "[✓" in line:
                    ticked = True
                break
        result[label] = ticked

    return result

def extract_between(text: str, start_marker: str, end_markers: list):
    text = normalise_text(text)
    if start_marker not in text:
        return ""
    chunk = text.split(start_marker, 1)[1]
    end_pos = None
    for end in end_markers:
        idx = chunk.find(end)
        if idx != -1:
            if end_pos is None or idx < end_pos:
                end_pos = idx
    if end_pos is not None:
        chunk = chunk[:end_pos]
    return collapse_blank_lines(chunk)


def choose_text(primary: str, fallback: str) -> str:
    return normalise_text(primary) if normalise_text(primary) else normalise_text(fallback)







def count_expected_sessions_from_prompt2(prompt2_output: str) -> int:
    text = normalise_text(prompt2_output)
    matches = re.findall(r"[–\-•]\s*Session\s+(\d+)\s*:", text, flags=re.I)
    nums = [int(m) for m in matches if str(m).isdigit()]
    return max(nums) if nums else 0













def teaching_quality_score(text: str) -> int:
    text = normalise_text(text).lower()
    score = 0

    markers = [
        "starter",
        "t:",
        "activity 1",
        "activity 2",
        "plenary",
        "a:"
    ]

    for marker in markers:
        if marker in text:
            score += 10

    score += min(len(text.split()), 80)

    return score


def choose_richer_text(base_text: str, override_text: str) -> str:
    base_text = normalise_text(base_text)
    override_text = normalise_text(override_text)

    if not override_text:
        return base_text

    if not base_text:
        return override_text

    base_score = teaching_quality_score(base_text)
    override_score = teaching_quality_score(override_text)

    if override_score >= base_score:
        return override_text

    return base_text












def merge_session_lists(base_sessions, override_sessions):
    override_map = {}
    for s in override_sessions:
        key = str(s.get("session_num", "")).strip()
        if key:
            override_map[key] = s

    merged = []

    for base in base_sessions:
        key = str(base.get("session_num", "")).strip()
        over = override_map.get(key)

        if not over:
            merged.append({
                "session_num": base.get("session_num", ""),
                "date": base.get("date", ""),
                "sequence": clean_session_field(base.get("sequence", "")),
                "teaching": clean_session_field(base.get("teaching", "")),
                "development": clean_session_field(base.get("development", "")),
                "digital": clean_session_field(base.get("digital", "")),
                "edbv": clean_session_field(base.get("edbv", "")),
                "notes": clean_session_field(base.get("notes", "")),
            })
            continue

        base_sequence = base.get("sequence", "")
        over_sequence = over.get("sequence", "")

        if len(normalise_text(over_sequence).splitlines()) > len(normalise_text(base_sequence).splitlines()):
            chosen_sequence = over_sequence
        else:
            chosen_sequence = base_sequence

        merged.append({
            "session_num": over.get("session_num") or base.get("session_num", ""),
            "date": over.get("date") or base.get("date", ""),
            "sequence": clean_session_field(chosen_sequence),

            # Keep the richer teaching block so Page 10 cannot accidentally replace
            # Starter/T/Activity1/Activity2/Plenary/A with only a short A: line.
            "teaching": clean_session_field(choose_richer_text(base.get("teaching", ""), over.get("teaching", ""))),

            "development": clean_session_field(choose_richer_text(base.get("development", ""), over.get("development", ""))),
            "digital": clean_session_field(choose_richer_text(base.get("digital", ""), over.get("digital", ""))),
            "edbv": clean_session_field(choose_richer_text(base.get("edbv", ""), over.get("edbv", ""))),
            "notes": clean_session_field(choose_richer_text(base.get("notes", ""), over.get("notes", ""))),
        })

    return merged




















def clean_session_field(text: str) -> str:
    text = collapse_blank_lines(text or "")

    # Remove pasted prompt labels
    text = re.sub(r"^\s*PASTE PROMPT \d+ OUTPUT HERE\s*$", "", text, flags=re.I | re.M)

    # Remove obvious compiled/audit leftovers if they slip into a field
    stop_markers = [
        "Below is the **final audited",
        "# SECTION 1:",
        "FINAL QUALITY CHECK RESULT",
        "If you want, I can now:",
        "*** Please delete planning notes row/s where appropriate"
    ]

    for marker in stop_markers:
        idx = text.find(marker)
        if idx != -1:
            text = text[:idx].strip()

    return collapse_blank_lines(text)



def parse_session_blocks(*prompt_outputs):
    combined = "\n\n".join([normalise_text(p) for p in prompt_outputs if normalise_text(p)])
    text = combined

    # Split on:
    # SESSION 1
    # ## SESSION 1
    # ### SESSION 1
    block_pattern = re.compile(
        r"(?=^\s*(?:#{1,6}\s*)?SESSION\s+\d+(?:\s*\([^)]+\))?\s*$)",
        flags=re.I | re.M
    )

    raw_blocks = [b.strip() for b in block_pattern.split(text) if b.strip()]
    sessions = []

    for block in raw_blocks:
        lines = [l.rstrip() for l in block.split("\n") if l.strip()]
        if not lines:
            continue

        first_line = lines[0].strip()

        heading_match = re.search(
            r"SESSION\s+(\d+)(?:\s*\(([0-9]{2}/[0-9]{2}/[0-9]{2,4})\))?",
            first_line,
            flags=re.I
        )
        if not heading_match:
            continue

        session_num = heading_match.group(1)
        heading_date = heading_match.group(2) or ""

        # Old-style date/session block
        date_match = re.search(
            r"Date/Session:\s*\n\s*(\d+)\s*\n\s*([0-9]{2}/[0-9]{2}/[0-9]{2,4})",
            block,
            flags=re.S | re.I
        )

        if date_match:
            session_num = date_match.group(1)
            session_date = date_match.group(2)
        else:
            session_date = heading_date











        # Aim + objectives
        aim_match = re.search(
            r"Sequence of topics.*?\nAim:\s*(.+?)(?=\n\n|\n[A-Z][a-z])",
            block,
            flags=re.S | re.I
        )
        if not aim_match:
            aim_match = re.search(r"^\s*(?:##\s*)?Aim:\s*(.+)$", block, flags=re.I | re.M)

        aim_text = aim_match.group(1).strip() if aim_match else ""

        obj_match = re.search(
            r"Objectives:\s*(.*?)(?=\n\s*Teaching, learning & recall/assessment activities|\n\s*Starter \(Do now/Retrieval 1\):|\n\s*Starter \(Do now/retrieval 1\):)",
            block,
            flags=re.S | re.I
        )

        







        objectives = []
        if obj_match:
            for line in obj_match.group(1).split("\n"):
                cleaned = line.strip().lstrip("*•- ").strip()
                if cleaned:
                    objectives.append(cleaned)
        else:
            fallback_obj_match = re.search(
                r"Aim:\s*.+?\n(.*?)(?=\n\s*Starter \(Do now/Retrieval 1\):|\n\s*Starter \(Do now/retrieval 1\):|\n\s*Teaching, learning & recall/assessment activities)",
                block,
                flags=re.S | re.I
            )
            if fallback_obj_match:
                for line in fallback_obj_match.group(1).split("\n"):
                    cleaned = line.strip().lstrip("*•- ").strip()
                    if cleaned and not cleaned.lower().startswith("aim:"):
                        objectives.append(cleaned)



        
        sequence_parts = []
        if aim_text:
            sequence_parts.append(f"Aim: {aim_text}")
        if objectives:
            sequence_parts.append("")
            sequence_parts.extend(objectives)

        sequence = collapse_blank_lines("\n".join(sequence_parts))




















        



















        
        # Teaching block
        starter = re.search(r"(Starter \(Do now/Retrieval 1\):.*?)(?=\n\s*T:)", block, flags=re.S | re.I)
        if not starter:
            starter = re.search(r"(Starter \(Do now/retrieval 1\):.*?)(?=\n\s*T:)", block, flags=re.S | re.I)

        t_line = re.search(r"(T:\s*.*?)(?=\n\s*Activity 1:)", block, flags=re.S | re.I)
        a1 = re.search(r"(Activity 1:\s*.*?)(?=\n\s*Activity 2:)", block, flags=re.S | re.I)
        a2 = re.search(r"(Activity 2:\s*.*?)(?=\n\s*Plenary \(Retrieval 2\):)", block, flags=re.S | re.I)
        plenary = re.search(r"(Plenary \(Retrieval 2\):\s*.*?)(?=\n\s*A:)", block, flags=re.S | re.I)
        assess = re.search(r"(A:\s*.*?)(?=\n\s*Development of ELBA competencies & Work skills|\n\s*ELBA:)", block, flags=re.S | re.I)

        assess = re.search(
            r"(A:\s*.*?)(?=\n\s*(?:#{1,6}\s*)?Development of ELBA competencies & Work skills|\n\s*ELBA:|\n\s*(?:#{1,6}\s*)?ELearning Digital Skills Resources|\n\s*(?:#{1,6}\s*)?E&D, Fundamental British Values|\Z)",
            block,
            flags=re.S | re.I
        )


        
        teaching_parts = []
        for part in [starter, t_line, a1, a2, plenary, assess]:
            if part:
                teaching_parts.append(collapse_blank_lines(part.group(1)))
        teaching = collapse_blank_lines("\n".join(teaching_parts))

        # Development
        elba = re.search(r"(ELBA:\s*.*?)(?=\n\s*Work skills:)", block, flags=re.S | re.I)
        work = re.search(r"(Work skills:\s*.*?)(?=\n\s*ELearning Digital Skills Resources|\n\s*Digital skills:|\n\s*E&D, Fundamental British Values)", block, flags=re.S | re.I)

        development_parts = []
        for part in [elba, work]:
            if part:
                development_parts.append(collapse_blank_lines(part.group(1)))
        development = collapse_blank_lines("\n".join(development_parts))

        # Digital
        digital_match = re.search(
            r"(?:ELearning Digital Skills Resources|Digital skills:)\s*(.*?)(?=\n\s*E&D, Fundamental British Values|\n\s*E&D/Inclusivity:)",
            block,
            flags=re.S | re.I
        )
        digital = collapse_blank_lines(digital_match.group(1)) if digital_match else ""

        # E&D / BV
        ed_match = re.search(r"(E&D/Inclusivity:\s*.*?)(?=\n\s*British Values:)", block, flags=re.S | re.I)
        bv_match = re.search(r"(British Values:\s*.*?)(?=\n\s*Lesson planning notes for ensuring individual needs are met based on the group profile\.|\n\s*Scaffolding/challenge:)", block, flags=re.S | re.I)

        edbv_parts = []
        for part in [ed_match, bv_match]:
            if part:
                edbv_parts.append(collapse_blank_lines(part.group(1)))
        edbv = collapse_blank_lines("\n".join(edbv_parts))

        # Notes
        scaffold = re.search(r"(Scaffolding/challenge:\s*.*?)(?=\n\s*Homework(?: set)?:)", block, flags=re.S | re.I)
        homework = re.search(r"(Homework(?: set)?:\s*.*)$", block, flags=re.S | re.I)

        notes_parts = []
        for part in [scaffold, homework]:
            if part:
                notes_parts.append(collapse_blank_lines(part.group(1)))
        notes = collapse_blank_lines("\n".join(notes_parts))




        sessions.append({
            "session_num": session_num,
            "date": session_date,
            "sequence": clean_session_field(sequence),
            "teaching": clean_session_field(teaching),
            "development": clean_session_field(development),
            "digital": clean_session_field(digital),
            "edbv": clean_session_field(edbv),
            "notes": clean_session_field(notes),
        })


    








    
    sessions.sort(key=lambda x: int(x["session_num"]) if str(x["session_num"]).isdigit() else 999)
    return sessions











def build_completed_sow_docx(
    course_level,
    faculty,
    qualification,
    year_group,
    teacher_name,
    unit_title,
    course_code,
    prompt2_output,
    prompt3a_output,
    prompt3b_output,
    prompt4_output,
    prompt5_output,
    prompt6_output,
    final_sow_override
):




    
    template_path = get_template_docx_path()
    doc = Document(template_path)

    header_course = (course_level or "").strip()
    header_faculty = (faculty or "").strip()
    header_teacher = (teacher_name or "").strip()
    header_qual = (qualification or "").strip()
    header_year = (year_group or "").strip()
    header_code_or_unit = (course_code or "").strip() or (unit_title or "").strip()

    t0 = doc.tables[0]
    write_cell(t0.cell(0, 1), header_course)
    write_cell(t0.cell(0, 3), header_faculty)
    write_cell(t0.cell(0, 5), header_code_or_unit)
    write_cell(t0.cell(1, 1), header_teacher)
    write_cell(t0.cell(1, 3), header_qual)
    write_cell(t0.cell(1, 5), header_year)




    t1 = doc.tables[1]

    # Always use Prompt 2 for the top section because it contains the exact
    # headings the parser expects for page 1 table allocation.
    p2 = parse_prompt2_sections(prompt2_output)

    course_aim, course_overview = split_course_unit_block(p2.get("course_unit_block", ""))

    write_cell(t1.cell(1, 0), p2.get("curriculum_intent", ""))


    
    
    


    

    course_unit_text = ""
    if course_aim:
        course_unit_text += "Course/Unit Aim:\n" + course_aim
    if course_overview:
        if course_unit_text:
            course_unit_text += "\n\n"
        course_unit_text += "Course/Unit Overview:\n" + course_overview
    write_cell(t1.cell(3, 0), course_unit_text)
    write_cell(t1.cell(3, 1), p2.get("english_maths", ""))

    left_bottom = p2.get("employment", "")
    if p2.get("skills_agenda", ""):
        if left_bottom:
            left_bottom += "\n\n"
        left_bottom += p2.get("skills_agenda", "")
    write_cell(t1.cell(5, 0), left_bottom)

    right_bottom = p2.get("form_sum", "")
    if p2.get("map", ""):
        if right_bottom:
            right_bottom += "\n\n"
        right_bottom += p2.get("map", "")
    write_cell(t1.cell(5, 1), right_bottom)

    t2 = doc.tables[2]
    esd_ticks = parse_esd_ticks(p2.get("esd", ""))

    esd_map = {
        "Collaborative learning tasks": (1, 1),
        "Learner-Led Research": (1, 3),
        "Debates": (1, 5),
        "PBL-Problem Solving Activities": (1, 7),
        "Learning Stations": (1, 9),
        "Competitions": (2, 1),
        "Learner Demonstrations": (2, 3),
        "Practical Experiments": (2, 5),
        "Whole class discussion": (2, 7),
        "Critical reflection opportunities": (2, 9),
        "Role Play": (3, 1),
        "Future visioning": (3, 3),
        "Real word case studies": (3, 5),
        "Learner Presentations": (3, 7),
        "Flipped Learning": (3, 9),
    }

    for label, (r, c) in esd_map.items():
        write_cell(t2.cell(r, c), "✓" if esd_ticks.get(label, False) else "")

    t3 = doc.tables[3]

    write_merged_row(t3.rows[3], "")
    delete_row(t3, 4)
    delete_row(t3, 4)
    delete_row(t3, 4)




  

    # Base session set always comes from Prompts 3A, 3B, 4, 5 and 6
    # because that version contains the fuller "Aim + objectives" structure.
    base_sessions = parse_session_blocks(prompt3a_output, prompt3b_output, prompt4_output, prompt5_output, prompt6_output)

    # Optional final polished override from Page 9 can improve the same sessions,
    # but should not create extra sessions or remove objectives.
    if normalise_text(final_sow_override):
        override_sessions = parse_session_blocks(final_sow_override)
        sessions = merge_session_lists(base_sessions, override_sessions)
    else:
        sessions = base_sessions

    # Hard stop at the intended number of sessions from Prompt 2
    expected_sessions = count_expected_sessions_from_prompt2(prompt2_output)
    if expected_sessions > 0:
        sessions = [s for s in sessions if str(s.get("session_num", "")).isdigit() and int(s["session_num"]) <= expected_sessions]



            
















    





    session_row_indexes = []

    for i in range(4, len(t3.rows)):
        row = t3.rows[i]
        first = row.cells[0].text.strip().replace("\n", " ")
        if re.search(r"\b\d{2}/\d{2}/\d{2,4}\b", first) and re.search(r"^\d+", first):
            session_row_indexes.append(i)
    last_used_row = 3

    # If the template already has dated session rows, use the original working method.
    if session_row_indexes:
        for idx, session in enumerate(sessions):
            if idx >= len(session_row_indexes):
                break

            r = session_row_indexes[idx]
            main_row = t3.rows[r]
            notes_row = t3.rows[r + 1] if r + 1 < len(t3.rows) else None

            write_cell(main_row.cells[0], f"{session['session_num']}\n{session['date']}")
            write_cell(main_row.cells[1], session["sequence"])
            write_cell(main_row.cells[2], session["teaching"])
            write_cell(main_row.cells[3], session["development"])
            write_cell(main_row.cells[4], session["digital"])
            write_cell(main_row.cells[5], session["edbv"])

            if notes_row is not None:
                write_merged_row(notes_row, session["notes"])

            last_used_row = r + 1 if notes_row is not None else r

        while len(t3.rows) - 1 > last_used_row:
            delete_row(t3, last_used_row + 1)

    # If no dated rows exist, create the weekly rows dynamically.
    else:
        from copy import deepcopy

        if len(t3.rows) > 3:
            body_row_template = deepcopy(t3.rows[3]._tr)
        else:
            body_row_template = deepcopy(t3.rows[-1]._tr)

        while len(t3.rows) > 3:
            delete_row(t3, 3)

        def append_body_row():
            new_tr = deepcopy(body_row_template)
            t3._tbl.append(new_tr)
            row = t3.rows[-1]
            for cell in row.cells:
                cell.text = ""
            return row

        if not sessions:
            main_row = append_body_row()
            write_cell(main_row.cells[0], "No sessions parsed")
            write_cell(main_row.cells[1], "Prompt 3A, 3B, 4, 5 and 6 did not parse into SESSION blocks.")
            write_cell(main_row.cells[2], "No teaching activities inserted.")
        else:
            for session in sessions:
                main_row = append_body_row()

                write_cell(main_row.cells[0], f"{session.get('session_num', '')}\n{session.get('date', '')}")
                write_cell(main_row.cells[1], session.get("sequence", ""))
                write_cell(main_row.cells[2], session.get("teaching", ""))
                write_cell(main_row.cells[3], session.get("development", ""))
                write_cell(main_row.cells[4], session.get("digital", ""))
                write_cell(main_row.cells[5], session.get("edbv", ""))

                notes = normalise_text(session.get("notes", ""))
                if notes:
                    notes_row = append_body_row()
                    try:
                        merged = notes_row.cells[0].merge(notes_row.cells[-1])
                        write_cell(merged, notes)
                    except Exception:
                        write_merged_row(notes_row, notes)

























    


    file_stub = re.sub(r"[^A-Za-z0-9_-]+", "_", (header_code_or_unit or "Completed_SOW")).strip("_")
    output_dir = os.path.join(os.getcwd(), "generated_sows")
    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(output_dir, f"{file_stub}_completed_sow.docx")
    doc.save(out_path)
    return out_path
    



def build_completed_sow_download(
    course_level,
    faculty,
    qualification,
    year_group,
    teacher_name,
    unit_title,
    course_code,
    prompt2_output,
    prompt3a_output,
    prompt3b_output,
    prompt4_output,
    prompt5_output,
    prompt6_output,
    final_sow_override
):




    path = build_completed_sow_docx(
        course_level,
        faculty,
        qualification,
        year_group,
        teacher_name,
        unit_title,
        course_code,
        prompt2_output,
        prompt3a_output,
        prompt3b_output,
        prompt4_output,
        prompt5_output,
        prompt6_output,
        final_sow_override
    )


    



    
    download_link = f"/file={quote(path)}"
    markdown = f"[Download completed SOW template (.docx)]({download_link})"

    return path, markdown

    





    


with gr.Blocks(title="SoW: Newham College London Form") as demo:

    gr.Markdown("""
# Asiyah Khan's SoW Web-App — Newham College Schedule

## Form
After completing your details, please continue to fill this form in order, from Page 1A to Page 10.
""")

    with gr.Tab("My details"):
        with gr.Row():
            course_level = gr.Textbox(label="Course/Level", lines=1)
            faculty = gr.Textbox(label="Faculty/Department", lines=1)
        with gr.Row():
            qualification = gr.Textbox(label="Qualification/Awarding Body", lines=1)
            year_group = gr.Textbox(label="Year/Group", lines=1)
        with gr.Row():
            teacher_name = gr.Textbox(label="Teacher name", lines=1)
            unit_title = gr.Textbox(label="Unit title", lines=1)
        with gr.Row():
            unit_number = gr.Textbox(label="Unit number if known", lines=1)
            course_code = gr.Textbox(label="Course code if known", lines=1)
        with gr.Row():
            lesson_day = gr.Textbox(label="Usual lesson day", lines=1)
            sessions_per_week = gr.Textbox(label="Sessions per week", lines=1)
        with gr.Row():
            start_date = gr.Textbox(label="Planned unit start date (dd/mm/yy)", lines=1)
            end_date = gr.Textbox(label="Course length / end date", lines=1)
        with gr.Row():
            assessment_type = gr.Textbox(label="Assessment type", lines=1)
            summative_date = gr.Textbox(label="Summative assessment date if known", lines=1)
        with gr.Row():
            linked_units = gr.Textbox(label="Linked units if known", lines=1)
            stakeholders = gr.Textbox(label="Stakeholder/employer links if known", lines=1)
        subject_area = gr.Textbox(label="Subject area", lines=1)
        unit_aim = gr.Textbox(label="Paste the unit aim from the specification here", lines=5)
        unit_content = gr.Textbox(label="Paste the unit content / learning aims / topic headings here", lines=8)
        exam_board_language = gr.Textbox(label="Paste exam board language / assessment objectives / mandatory content here", lines=6)
        dept_intent = gr.Textbox(label="Paste course or departmental intent wording here", lines=5)

    with gr.Tab("Page 1A"):
        gr.Markdown("Step 1: Generate Prompt 1A. Paste it into ChatGPT Free. Copy Response 1, then go to Page 1B.")
        generate_p1a = gr.Button("Generate Prompt 1A")
        prompt1a_box = gr.Textbox(
            label="Prompt 1A - Response 1 of 3 (Copy and paste into ChatGPT Free)",
            lines=10,
            show_copy_button=True
        )

    with gr.Tab("Page 1B"):
        prompt1a_output = gr.Textbox(
            label="Paste ChatGPT Response 1 of 3 here",
            lines=10
        )
        generate_p1b = gr.Button("Generate Prompt 1B")
        prompt1b_box = gr.Textbox(
            label="Prompt 1B - Response 2 of 3 (Copy and paste into the SAME ChatGPT chat)",
            lines=10,
            show_copy_button=True
        )

    with gr.Tab("Page 1C"):
        prompt1b_output = gr.Textbox(
            label="Paste ChatGPT Response 2 of 3 here",
            lines=10
        )
        generate_p1c = gr.Button("Generate Prompt 1C")
        prompt1c_box = gr.Textbox(
            label="Prompt 1C - Response 3 of 3 (Copy and paste into the SAME ChatGPT chat)",
            lines=10,
            show_copy_button=True
        )

    with gr.Tab("Page 2"):
        prompt1c_output = gr.Textbox(
            label="Paste ChatGPT Response 3 of 3 here, then Generate Prompt 2",
            lines=10
        )
        generate_p2 = gr.Button("Generate Prompt 2")
        prompt2_box = gr.Textbox(
            label="Prompt 2 (Copy and Paste this into ChatGPT, then go to Page 3)",
            lines=10,
            show_copy_button=True
        )

    with gr.Tab("Page 3"):
        prompt2_output = gr.Textbox(label="Paste ChatGPT answer to Prompt 2 here, then Generate Prompt 3A", lines=10)
        generate_p3a = gr.Button("Generate Prompt 3A")
        prompt3a_box = gr.Textbox(label="Prompt 3A (Copy and Paste this into ChatGPT, then go to Page 4)", lines=10, show_copy_button=True)

    with gr.Tab("Page 4"):
        prompt3a_output = gr.Textbox(label="Paste ChatGPT answer to Prompt 3A here, then Generate Prompt 3B", lines=10)
        generate_p3b = gr.Button("Generate Prompt 3B")
        prompt3b_box = gr.Textbox(label="Prompt 3B (Copy and Paste this into ChatGPT, then go to Page 5)", lines=10, show_copy_button=True)

    with gr.Tab("Page 5"):
        prompt3b_output = gr.Textbox(label="Paste ChatGPT answer to Prompt 3B here, then Generate Prompt 4", lines=10)
        generate_p4 = gr.Button("Generate Prompt 4")
        prompt4_box = gr.Textbox(label="Prompt 4 (Copy and Paste this into ChatGPT, then go to Page 6)", lines=10, show_copy_button=True)

    with gr.Tab("Page 6"):
        prompt4_output = gr.Textbox(label="Paste ChatGPT answer to Prompt 4 here, then Generate Prompt 5", lines=10)
        generate_p5 = gr.Button("Generate Prompt 5")
        prompt5_box = gr.Textbox(label="Prompt 5 (Copy and Paste this into ChatGPT, then go to Page 7)", lines=10, show_copy_button=True)

    with gr.Tab("Page 7"):
        prompt5_output = gr.Textbox(label="Paste ChatGPT answer to Prompt 5 here, then Generate Prompt 6", lines=10)
        generate_p6 = gr.Button("Generate Prompt 6")
        prompt6_box = gr.Textbox(label="Prompt 6 (Copy and Paste this into ChatGPT, then go to Page 8)", lines=10, show_copy_button=True)

    with gr.Tab("Page 8"):
        prompt6_output = gr.Textbox(label="Paste ChatGPT answer to Prompt 6 here, then Generate Prompt 7", lines=10)
        generate_p7 = gr.Button("Generate Prompt 7")
        prompt7_box = gr.Textbox(label="Prompt 7 (Copy and Paste this into ChatGPT, then go to Page 9)", lines=10, show_copy_button=True)
        final_followup = gr.Textbox(
            label="Final follow-up to send after Prompt 7 answer",
            value="REGENERATE THIS EXACT ANSWER BUT WITH MORE DETAILED STARTER/T/ACTIVITY1/ACTIVITY2/PLENARY/A",
            lines=2,
            show_copy_button=True,
            visible=False
        )

    with gr.Tab("Page 9"):
        prompt7_output = gr.Textbox(label="Paste ChatGPT answer to Prompt 7 here", lines=18)
        gr.Markdown("Optional: click below if you want one extra compiled prompt to paste into ChatGPT.")
        build_compiled_button = gr.Button("Generate SoW Prompt")

        compiled_doc_box = gr.Textbox(
            label="Copy and Paste this prompt into ChatGPT to see a SoW.",
            lines=10,
            show_copy_button=True
        )

        rescue_followup = gr.Textbox(
            label="Final follow-up to paste after the compiled draft",
            value="REGENERATE THIS EXACT ANSWER BUT WITH MORE DETAILED STARTER/T/ACTIVITY1/ACTIVITY2/PLENARY/A",
            lines=2,
            show_copy_button=True,
            visible=False
        )

    with gr.Tab("Page 10"):
        gr.Markdown("Paste the final ChatGPT SoW response below, then build the completed Word document.")
        final_sow_override = gr.Textbox(
            label="Paste ChatGPT SoW here",
            lines=18,
            placeholder="Paste the final ChatGPT response here for the best completed SoW. If left blank, the app will still use the earlier prompt outputs."
        )
        build_docx_button = gr.Button("Build A Completed Newham College SoW Word Document")
        completed_docx_file = gr.Textbox(
            label="Completed SoW template file path",
            lines=1,
            visible=True
        )
        completed_docx_link = gr.Markdown("")

    generate_p1a.click(
        fn=build_prompt_1a,
        inputs=[
            course_level, faculty, qualification, year_group, teacher_name, unit_title,
            unit_number, course_code, lesson_day, sessions_per_week, start_date, end_date,
            assessment_type, summative_date, linked_units, stakeholders, subject_area,
            unit_aim, unit_content, exam_board_language, dept_intent
        ],
        outputs=prompt1a_box
    )

    generate_p1b.click(
        fn=build_prompt_1b,
        inputs=[prompt1a_output],
        outputs=prompt1b_box
    )

    generate_p1c.click(
        fn=build_prompt_1c,
        inputs=[prompt1a_output, prompt1b_output],
        outputs=prompt1c_box
    )

    generate_p2.click(
        fn=build_prompt_2,
        inputs=[prompt1a_output, prompt1b_output, prompt1c_output],
        outputs=prompt2_box
    )

    generate_p3a.click(
        fn=lambda p1a, p1b, p1c, p2: build_prompt_3a(combined_prompt1_block(p1a, p1b, p1c), p2),
        inputs=[prompt1a_output, prompt1b_output, prompt1c_output, prompt2_output],
        outputs=prompt3a_box
    )

    generate_p3b.click(
        fn=lambda p1a, p1b, p1c, p2, p3a: build_prompt_3b(combined_prompt1_block(p1a, p1b, p1c), p2, p3a),
        inputs=[prompt1a_output, prompt1b_output, prompt1c_output, prompt2_output, prompt3a_output],
        outputs=prompt3b_box
    )

    generate_p4.click(
        fn=lambda p1a, p1b, p1c, p2, p3a, p3b: build_prompt_4(combined_prompt1_block(p1a, p1b, p1c), p2, p3a, p3b),
        inputs=[prompt1a_output, prompt1b_output, prompt1c_output, prompt2_output, prompt3a_output, prompt3b_output],
        outputs=prompt4_box
    )

    generate_p5.click(
        fn=lambda p1a, p1b, p1c, p2, p3a, p3b, p4: build_prompt_5(combined_prompt1_block(p1a, p1b, p1c), p2, p3a, p3b, p4),
        inputs=[prompt1a_output, prompt1b_output, prompt1c_output, prompt2_output, prompt3a_output, prompt3b_output, prompt4_output],
        outputs=prompt5_box
    )

    generate_p6.click(
        fn=lambda p1a, p1b, p1c, p2, p3a, p3b, p4, p5: build_prompt_6(combined_prompt1_block(p1a, p1b, p1c), p2, p3a, p3b, p4, p5),
        inputs=[prompt1a_output, prompt1b_output, prompt1c_output, prompt2_output, prompt3a_output, prompt3b_output, prompt4_output, prompt5_output],
        outputs=prompt6_box
    )

    generate_p7.click(
        fn=lambda p1a, p1b, p1c, p2, p3a, p3b, p4, p5, p6: build_prompt_7(combined_prompt1_block(p1a, p1b, p1c), p2, p3a, p3b, p4, p5, p6),
        inputs=[prompt1a_output, prompt1b_output, prompt1c_output, prompt2_output, prompt3a_output, prompt3b_output, prompt4_output, prompt5_output, prompt6_output],
        outputs=prompt7_box
    )

    build_compiled_button.click(
        fn=lambda p1a, p1b, p1c, p2, p3a, p3b, p4, p5, p6, p7: build_compiled_doc(
            combined_prompt1_block(p1a, p1b, p1c), p2, p3a, p3b, p4, p5, p6, p7
        ),
        inputs=[prompt1a_output, prompt1b_output, prompt1c_output, prompt2_output, prompt3a_output, prompt3b_output, prompt4_output, prompt5_output, prompt6_output, prompt7_output],
        outputs=compiled_doc_box
    )

    build_docx_button.click(
        fn=build_completed_sow_download,
        inputs=[
            course_level,
            faculty,
            qualification,
            year_group,
            teacher_name,
            unit_title,
            course_code,
            prompt2_output,
            prompt3a_output,
            prompt3b_output,
            prompt4_output,
            prompt5_output,
            prompt6_output,
            final_sow_override,
        ],
        outputs=[completed_docx_file, completed_docx_link]
    )


demo.launch(allowed_paths=[os.path.join(os.getcwd(), "generated_sows")])