# CS115 Gradebook Analysis – Technical Report

**Prepared by:** Anushka Suvarna  
**Course:** CS115 – Fall 2026  
**Grade export cutoff:** November 20, 2026, 12:00 UTC

## 1. Overview

This project implements a reproducible gradebook pipeline using Python and DuckDB. It processes student enrollment, assessment, submission, question-response, and regrading data to produce current grades and evidence-based student and instructor reports.

The pipeline follows the supplied syllabus rules and preserves assessment-level traceability through an audit export.

**Primary outputs:**
- `grades.csv` – current grades for active students.
- `grade_audit.csv` – assessment-level scores, status, penalties, dropped quizzes, and source record IDs.
- `explanations.md` – detailed grade explanations for three selected students.
- `student_view.md` – individual progress report for student s1018.
- `professor_view.md` – class-level performance and intervention report.
- `reply_to_professor.md` – ranked student summary and section averages.

## 2. Data Quality Findings and Treatment

Initial and deeper validation identified the following conditions:

| Finding | Observed Records | Treatment |
|---|---:|---|
| Multiple response versions for regraded questions | 6 student-question pairs | Select latest graded response; do not double-count |
| Ungraded midterm responses | 5 | Exclude the entire affected midterm |
| Ungraded Assignment 3 submissions | 7 | Exclude the assignment, not zero |
| Past-due assessment non-submissions | 9 student-assessment cases | Assign zero according to syllabus |
| Dropped enrollments | 3 students | Exclude from grade export |
| Active test/sandbox accounts | 2 | Retain in raw grade export; flag for confirmation |

The six multiple-response cases correspond to recorded regrades. The latest response version was selected using grading timestamp and deterministic tie-breakers. Historical old-score differences were treated as part of the regrading history rather than automatically classified as additional defects.

Two active records, `s9001` (Test Student) and `s9002` (Sandbox TA), appear to be test or sandbox accounts. They were retained because the source enrollment data marks them active and the syllabus does not define an exclusion rule. They are flagged for instructor confirmation and excluded only from the provisional merit ranking. This reporting decision does not alter the official grade export.

## 3. Grading Methodology

The grade engine applies the syllabus rules in order:

1. For quizzes and the midterm, sum the latest question-level scores.
2. Apply a late penalty of 10% of the assessment's possible points per late day, capped at 50%. Any part of a day counts as a full day.
3. Assign zero to past-due assessments with no submission.
4. Exclude submitted but incompletely graded assessments rather than treating them as zero.
5. Drop the lowest eligible quiz by percentage when at least two quizzes are eligible, including past-due non-submissions recorded as zero.
6. Calculate category percentages using total earned points divided by total possible points.
7. Calculate the weighted current grade using quiz (30%), assignment (40%), and midterm (30%) weights. If a category has no countable assessment, normalize the remaining category weights.

All timestamps are interpreted as UTC. Upcoming assessments after the export cutoff are excluded.

The implementation floors an adjusted assessment score at zero to avoid negative earned points. This is a protective implementation assumption where the syllabus does not explicitly specify a negative-score outcome.

## 4. Validation Results

The generated grade export was checked against active enrollment records and grade constraints.

| Validation | Result |
|---|---|
| Active CS115 students | 49 |
| Exported student grades | 49 |
| Unique exported student IDs | 49 |
| Dropped students excluded | Pass |
| Grade range between 0 and 100 | Pass |
| Assessment audit rows | 441 |
| Upcoming assessments excluded | 2 |
| Independent assessment-status reconciliation | 441/441 matched |
| Assessment-status mismatches | 0 |

The 441 assessment audit records reconcile as follows:

| Audit Status | Records |
|---|---:|
| Counted | 420 |
| Excluded – incomplete | 5 |
| Excluded – ungraded | 7 |
| Zero – no submission | 9 |
| **Total** | **441** |

An independent SQL-based reconciliation was performed against the raw database. All 441 source assessment records matched their corresponding audit records, with zero assessment-status mismatches. The export also contained 49 unique student IDs, and all grades were within the 0–100 range.

This reconciliation validates assessment status and export coverage; it does not independently recompute every weighted final grade.

The audit row count is consistent with 49 active students and nine assessments due by the cutoff.

## 5. Analytical Findings

### Class performance

The weakest class-wide topics were:

- Recursion: 61.86%.
- Trees: 69.35%.

Big-O had the highest observed topic performance at 83.67%.

### Section averages

| Section | Students | Average Grade |
|---|---:|---:|
| A | 25 | 76.81% |
| B | 21 | 77.06% |
| C | 3 | 76.49% |

Section C has a small sample and should be interpreted cautiously. Section averages include all active enrollment records, including the two flagged test/sandbox accounts.

### Grading backlog

Seven Assignment 3 submissions and five midterm Question 9 responses remain ungraded. These should be resolved before treating current grades as final.

## 6. Limitations and Follow-up

- Current grades are a snapshot, not final course grades.
- Test/sandbox enrollment status requires instructor confirmation.
- Topic-level percentages are learning indicators based on available graded responses; they do not modify official grades.
- Topic support flags use a screening threshold of at least three graded questions and performance of 40% or below. They should guide instructor review rather than be treated as definitive judgments.
- A partial assessment response with missing question rows would require a policy decision on whether missing answers should count as zero. No such partial-response case was identified in the validation output.
- The score floor at zero is an implementation assumption and should be confirmed if the course has a different policy.
- Independent reconciliation checked assessment statuses and export coverage, not every weighted numerical grade.

## 7. Conclusion

The pipeline produces 49 current grade records and 441 assessment-level audit records, with validation checks passing for enrollment coverage, uniqueness, grade bounds, dropped-student exclusion, and independent assessment-status reconciliation.

It also distinguishes missing submissions from submitted but ungraded work, handles regrades without double-counting, and provides traceable explanations for individual grades.

The highest-priority follow-up is to complete pending grading, review the flagged test/sandbox accounts, and provide additional support in recursion and trees.