# Scholera Gradebook — Data Engineering Take-Home

A Python and DuckDB-based gradebook pipeline for CS115 (Fall 2026). The project calculates explainable student grades, identifies data-quality issues, and produces student-facing and professor-facing academic summaries.

**Snapshot:** November 20, 2026, 12:00 UTC  
**Active students processed:** 49  
**Database:** DuckDB  
**Language:** Python

## Project objectives

- Calculate current grades according to the supplied syllabus.
- Preserve traceability from final grades to underlying assessment records.
- Detect data-quality issues that affect grading.
- Explain individual grades in plain language.
- Identify topic-level learning gaps and students who may need support.
- Summarize class performance and section averages.

## Repository structure

```text
.
├── data/
│   ├── gradebook.duckdb
│   ├── *.csv
│   ├── SCHEMA.md
│   └── syllabus.md
├── queries/
│   └── example.sql
├── config.py
├── grade_engine.py
├── data_quality.py
├── deep_quality.py
├── validate_grades.py
├── reconcile_grades.py
├── verify_final_grades.py
├── section_summary.py
├── grades.csv
├── grade_audit.csv
├── section_summary.csv
├── explanations.md
├── student_view.md
├── professor_view.md
├── reply_to_professor.md
└── REPORT.md
```

## Setup

Python 3 is required.

Clone the repository and install dependencies:

```bash
git clone https://github.com/anushka-3306/scholera-data-engineering-takehome.git
cd scholera-data-engineering-takehome

python -m venv .venv
```

Activate the environment:

**Windows Git Bash**
```bash
source .venv/Scripts/activate
```

**macOS / Linux**
```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Run the pipeline

Run the following commands from the repository root.

### 1. Explore and check the data

```bash
python data_quality.py
python deep_quality.py
```

These scripts inspect the source data for structural inconsistencies, missing records, duplicate versions, invalid references, and grading-related anomalies.

### 2. Calculate grades

```bash
python grade_engine.py
```

The grading engine generates:

- `grades.csv` — current grade and category-level results for active students.
- `grade_audit.csv` — assessment-level decisions and traceability.

### 3. Validate the exports

```bash
python validate_grades.py
python reconcile_grades.py
python verify_final_grades.py
```

These checks cover student counts, dropped students, grade ranges, assessment-status reconciliation, and independent numerical verification of category percentages and final grades.

### 4. Generate section summaries

```bash
python section_summary.py
```

This generates `section_summary.csv` with section-level performance summaries.

## Grading methodology

The implementation follows the supplied course syllabus.

- Quiz, assignment, and midterm weights are 30%, 40%, and 30%, respectively.
- Question-based assessments use the latest response version, including applicable regrades.
- Late submissions receive a 10% of possible-points deduction per day, capped at 50%.
- Past-due assessments without submissions receive zero.
- Submitted but incompletely graded assessments are excluded until grading is complete.
- The lowest eligible quiz is dropped when at least two quizzes count.
- Category percentages use earned points divided by possible points.
- Available category weights are normalized when a category has no countable assessments.

The export uses a fixed cutoff of November 20, 2026, at 12:00 UTC. Upcoming assessments are not included in current grades.

Additional assumptions and limitations are documented in `REPORT.md`.

## Deliverables

| File | Purpose |
|---|---|
| `grades.csv` | Current grades for active students |
| `grade_audit.csv` | Assessment-level grading traceability |
| `explanations.md` | Explanations for s1004, s1012, and s1007 |
| `student_view.md` | Student learning and grading summary for s1018 |
| `professor_view.md` | Class-level insights and students needing support |
| `reply_to_professor.md` | Response covering rankings and section averages |
| `REPORT.md` | Data-quality findings, validation, and implementation decisions |

## Validation results

The final verification completed successfully:

- 49 active students independently recalculated.
- 49 exported students compared.
- All overall grades matched.
- All category percentages matched.
- All 441 assessment audit records passed independent status reconciliation.

The numerical verification script reads the source database and existing grade export without modifying either.

## Design principles

- Preserve the original source data.
- Make grading decisions explicit and traceable.
- Distinguish missing submissions from pending grading.
- Avoid treating incomplete work as a zero without syllabus support.
- Document assumptions and limitations rather than silently changing source records.
- Use learning evidence to identify support needs, not just overall grades.

---

**Author:** Anushka Suvarna  
**Project:** Scholera Data Engineering Intern Take-Home