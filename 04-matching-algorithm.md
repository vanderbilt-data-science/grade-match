# Grader Assignment System - Matching Algorithm Specification

## Overview

The matching algorithm assigns **new applicants** to grading positions based on:
1. **Student preferences** (ranked course choices 1-5)
2. **Faculty rankings** (1=Best, 2=Acceptable, 3=Not suitable)
3. **Student qualifications** (grades, GPA)
4. **Constraints** (do_not_hire flags, position limits)

### Returning graders are NOT matched here

Per Sep 5 + Oct 6 working sessions, **returning graders are handled in a separate pre-process via REDCap** before this matcher runs. Returning graders who sign up to return reduce the open-slot pool for their courses; the matcher then operates on the remaining slots. There is **no "previous grader" tiebreaker** in this algorithm — the prior implementation's +100 bonus has been removed because previous-grader status no longer reaches this code path.

### Proposing side: faculty-proposing (faculty-optimal)

Sep 5 pt 2: "faculty usually gets priority." We use **faculty-proposing Gale-Shapley**, which produces a faculty-optimal stable matching. Courses propose to students in rank order; students hold their best offer so far.

## Algorithm: Modified Gale-Shapley (Stable Matching)

### Why Stable Matching?
- Ensures no student-course pair would prefer each other over their current assignments
- Produces fair, justifiable assignments
- Handles conflicting preferences systematically

### Algorithm Steps

```python
def run_stable_matching(semester: str) -> MatchingResults:
    """
    Faculty-proposing Gale-Shapley (faculty-optimal) for grader assignment.

    Properties:
    - COURSES propose to students in faculty-rank order (rank 1 first, then rank 2;
      rank-3 students are excluded upstream by apply_constraints).
    - Each student HOLDS the single best offer received so far (by the student's own
      preference order) and rejects all others.
    - Many-to-one: each course may hold up to its OPEN-SLOT capacity =
      target_hiring_number - (returning graders already placed via the REDCap
      pre-process). Returning graders are NOT in faculty_preferences.
    - Iterates until every course has filled its open slots or exhausted its ranked,
      qualified applicants. Produces the faculty-optimal stable matching.
    """

    # Step 1: Build preference lists
    #   student_preferences: student -> [course, ...]  (student's own ranked choices)
    #   faculty_preferences: course  -> [student, ...] (faculty rank order + tiebreaker)
    student_preferences = build_student_preference_lists(semester)
    faculty_preferences = build_faculty_preference_lists(semester)

    # Step 2: Apply hard constraints (do_not_hire, rank-3, missing grade, capacity 0)
    apply_constraints(student_preferences, faculty_preferences)

    # Step 3: Effective open-slot capacity AFTER the REDCap returning-grader pre-process.
    # CRITICAL: subtract returning graders already placed, or the matcher over-fills.
    open_slots = {
        course: max(
            0,
            get_target_hiring_number(course) - returning_grader_count(semester, course),
        )
        for course in faculty_preferences
    }

    # Step 4: Faculty-proposing deferred acceptance
    student_held = {}                                       # student -> course held
    course_holds = {c: [] for c in faculty_preferences}    # course  -> [students held]
    next_candidate = {c: 0 for c in faculty_preferences}   # index into faculty_preferences[c]

    # A course is "active" while it has an open slot AND ranked candidates left to ask.
    active = [c for c in faculty_preferences if open_slots[c] > 0 and faculty_preferences[c]]

    while active:
        course = active[0]

        # Done proposing: open slots filled, or candidate list exhausted.
        if (len(course_holds[course]) >= open_slots[course]
                or next_candidate[course] >= len(faculty_preferences[course])):
            active.pop(0)
            continue

        # Propose to the next-most-preferred student not yet proposed to.
        student = faculty_preferences[course][next_candidate[course]]
        next_candidate[course] += 1

        # Student ignores a course not on their own qualified preference list.
        if course not in student_preferences.get(student, []):
            continue

        current = student_held.get(student)
        if current is None:
            # Student is free -> tentatively accept.
            student_held[student] = course
            course_holds[course].append(student)
        elif student_prefers(student, course, current, student_preferences):
            # Student prefers this course -> switch, freeing a slot in the old course.
            course_holds[current].remove(student)
            if (open_slots[current] > 0
                    and next_candidate[current] < len(faculty_preferences[current])
                    and current not in active):
                active.append(current)        # old course can resume proposing
            student_held[student] = course
            course_holds[course].append(student)
        # else: student keeps their current course and rejects this offer; the course
        # stays active and will propose to its next candidate on the next iteration.

    student_matches = dict(student_held)        # student -> course

    # Step 5: Verify stability and compute metrics
    is_stable = verify_stability(student_matches, student_preferences, faculty_preferences)

    return MatchingResults(
        assignments=student_matches,
        is_stable=is_stable,
        metrics=calculate_metrics(student_matches, student_preferences, faculty_preferences)
    )


def student_prefers(
    student: str, course_a: str, course_b: str, student_prefs: Dict[str, List[str]]
) -> bool:
    """True if the student ranks course_a above course_b in their own preference list."""
    prefs = student_prefs.get(student, [])
    if course_a not in prefs:
        return False
    if course_b not in prefs:
        return True
    return prefs.index(course_a) < prefs.index(course_b)


def returning_grader_count(semester: str, course: str) -> int:
    """
    Number of returning graders already placed for this course via the REDCap
    pre-process (see 05-excel-specification.md). These graders are NOT in the
    matcher's candidate pool; they only reduce the course's open-slot capacity.
    """
    ...
```

## Preference List Construction

### Student Preferences

Students rank courses 1-5 in their application. Build preference list:

```python
def build_student_preference_lists(semester: str) -> Dict[str, List[str]]:
    """
    Convert student applications to preference lists.
    
    Returns:
        {
            "smithj1": ["2212", "3250", "3251"],
            "doej2": ["3250", "2212", "3891"],
            ...
        }
    """
    prefs = {}
    applications = get_applications(semester)
    
    for app in applications:
        choices = [
            app.first_course_choice,
            app.second_course_choice,
            app.third_course_choice,
            app.fourth_course_choice,
            app.fifth_course_choice,
        ]
        # Filter out None values and courses student doesn't qualify for
        valid_choices = [
            c for c in choices 
            if c is not None and is_qualified(app.vunetid, c)
        ]
        prefs[app.vunetid] = valid_choices
    
    return prefs
```

### Faculty Preferences

Faculty rank students 1-3. Build ranked preference list per course:

```python
def build_faculty_preference_lists(semester: str) -> Dict[str, List[str]]:
    """
    Convert faculty rankings to preference lists, with tiebreaking.
    
    Ranking priority:
    1. Faculty rank (1 > 2 > 3)
    2. Course grade (A+ > A > A- > B+ > ...)
    3. Overall GPA (higher > lower)
    4. Student preference (1 > 2 > 3 > 4 > 5)

    Note: "Previous grader" is NOT a tiebreaker here. Returning graders are
    placed via REDCap before this code runs.
    
    Returns:
        {
            "2212": ["smithj1", "doej2", "brownk3", ...],
            "3250": ["doej2", "smithj1", "wilsonl4", ...],
            ...
        }
    """
    prefs = {}
    
    for course in get_all_courses(semester):
        rankings = get_faculty_rankings(semester, course)
        
        # Group by faculty rank
        rank_1 = []  # Best
        rank_2 = []  # Acceptable
        rank_3 = []  # Not suitable
        
        for ranking in rankings:
            student = ranking.vunetid
            
            # Calculate tiebreaker score
            score = calculate_ranking_score(student, course, semester)
            
            if ranking.faculty_rank == 1:
                rank_1.append((student, score))
            elif ranking.faculty_rank == 2:
                rank_2.append((student, score))
            else:  # rank == 3
                rank_3.append((student, score))
        
        # Sort each group by tiebreaker score
        rank_1.sort(key=lambda x: x[1], reverse=True)
        rank_2.sort(key=lambda x: x[1], reverse=True)
        rank_3.sort(key=lambda x: x[1], reverse=True)
        
        # Combine: rank 1 students, then rank 2, then rank 3
        prefs[course] = (
            [s for s, _ in rank_1] + 
            [s for s, _ in rank_2] + 
            [s for s, _ in rank_3]
        )
    
    return prefs


def calculate_ranking_score(vunetid: str, course: str, semester: str) -> float:
    """
    Calculate tiebreaker score for ranking students.
    Higher score = better candidate.
    """
    score = 0.0

    # NOTE: No previous-grader bonus. Returning graders are placed via REDCap
    # before this matcher runs, so they don't appear in this code path.

    # Course grade: A+=95, A=90, A-=87, B+=85, B=80, etc.
    grade = get_course_grade(vunetid, course)
    if grade:
        score += grade_to_numeric(grade)
    
    # Overall GPA: 0-4 scale (multiply by 10)
    gpa = get_overall_gpa(vunetid)
    if gpa:
        score += gpa * 10
    
    # Student preference: 1st choice=5pts, 2nd=4pts, 3rd=3pts, 4th=2pts, 5th=1pt
    pref = get_student_preference(vunetid, course, semester)
    if pref:
        score += (6 - pref)
    
    return score
```

## Constraints

### Hard Constraints (Must be satisfied)

```python
def apply_constraints(
    student_prefs: Dict[str, List[str]], 
    faculty_prefs: Dict[str, List[str]]
):
    """Apply hard constraints that cannot be violated."""
    
    # 1. Do Not Hire flag
    for student, courses in list(student_prefs.items()):
        if has_do_not_hire_flag(student):
            del student_prefs[student]
            # Remove from all faculty preference lists
            for course_list in faculty_prefs.values():
                if student in course_list:
                    course_list.remove(student)
    
    # 2. Faculty rank 3 (Not suitable)
    for course, students in faculty_prefs.items():
        rankings = get_faculty_rankings_for_course(course)
        rank_3_students = [r.vunetid for r in rankings if r.faculty_rank == 3]
        
        # Remove rank 3 students from this course's faculty preferences
        faculty_prefs[course] = [
            s for s in students if s not in rank_3_students
        ]
        
        # Remove this course from rank 3 students' preferences
        for student in rank_3_students:
            if student in student_prefs and course in student_prefs[student]:
                student_prefs[student].remove(course)
    
    # 3. Insufficient qualifications (no grade in course)
    for student, courses in student_prefs.items():
        for course in courses[:]:  # Iterate over copy
            if not has_taken_course(student, course):
                # Student hasn't taken this course
                courses.remove(course)
                if student in faculty_prefs.get(course, []):
                    faculty_prefs[course].remove(student)
    
    # 4. Course capacity constraints
    for course in faculty_prefs.keys():
        capacity = get_target_hiring_number(course)
        if capacity == 0:
            # Course not hiring this semester
            del faculty_prefs[course]
            for student_list in student_prefs.values():
                if course in student_list:
                    student_list.remove(course)
```

### Soft Constraints (Preferences, not requirements)

These are handled through the preference ranking system:
- **Higher course grade**: More points in tiebreaker
- **Higher GPA**: More points in tiebreaker
- **Student preference**: Slight bonus in tiebreaker

(Previous-grader status is excluded — see "Returning graders are NOT matched here" at the top of this doc.)

## Stability Verification

```python
def verify_stability(
    matches: Dict[str, str],  # student -> course
    student_prefs: Dict[str, List[str]],
    faculty_prefs: Dict[str, List[str]]
) -> bool:
    """
    Check if matching is stable.
    
    A matching is unstable if there exists a (student, course) pair where:
    1. Student prefers course over current assignment
    2. Course prefers student over one of its current assignees
    
    If such a pair exists, they form a "blocking pair".
    """
    for student, current_course in matches.items():
        student_pref_list = student_prefs.get(student, [])
        # A matched course outside the (post-pruning) preference list — e.g. a manual
        # override — has no "better" courses to compare against; skip safely.
        if current_course not in student_pref_list:
            continue
        better_courses = student_pref_list[:student_pref_list.index(current_course)]

        for better_course in better_courses:
            faculty_pref_list = faculty_prefs.get(better_course, [])
            # If the course never ranked this student, it can't form a blocking pair.
            if student not in faculty_pref_list:
                continue

            # Only consider assignees this course actually ranked (guards .index()).
            current_assignees = [
                s for s, c in matches.items()
                if c == better_course and s in faculty_pref_list
            ]

            student_rank = faculty_pref_list.index(student)

            # A course with an unfilled open slot that ranks the student is itself a
            # blocking opportunity; otherwise compare against its worst current assignee.
            if not current_assignees:
                return False
            worst_assignee_rank = max(
                faculty_pref_list.index(a) for a in current_assignees
            )
            if student_rank < worst_assignee_rank:
                # Blocking pair found!
                return False

    return True
```

## Matching Metrics

```python
def calculate_metrics(
    matches: Dict[str, str],
    student_prefs: Dict[str, List[str]],
    faculty_prefs: Dict[str, List[str]]
) -> MatchingMetrics:
    """Calculate quality metrics for matching."""
    
    # Guard the empty-match case (e.g. every applicant excluded by do_not_hire/rank-3,
    # or an early run) so reporting never crashes on a successful-but-empty result.
    if not matches:
        return MatchingMetrics(
            total_positions=sum(get_target_hiring_number(c) for c in get_all_courses()),
            matched_positions=0,
            unmatched_positions=get_total_positions(),
            student_satisfaction=0.0,
            faculty_satisfaction=0.0,
            choice_distribution={1: 0, 2: 0, 3: 0, 4: 0, 5: 0, "other": 0},
            faculty_rank_distribution={1: 0, 2: 0, 3: 0, "unranked": 0},
        )

    # Student satisfaction
    choice_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, "other": 0}
    for student, course in matches.items():
        pref_list = student_prefs.get(student, [])
        if course in pref_list and pref_list.index(course) < 5:
            choice_counts[pref_list.index(course) + 1] += 1
        else:
            # Manual override outside the 5 ranked choices, or course not in prefs.
            choice_counts["other"] += 1

    # Weight: 1st choice = 1.0, 2nd = 0.8, 3rd = 0.6, 4th = 0.4, 5th = 0.2; "other" = 0
    student_satisfaction = sum(
        choice_counts[i] * (1.0 - (i - 1) * 0.2)
        for i in range(1, 6)
    ) / len(matches)

    # Faculty satisfaction
    faculty_rank_counts = {1: 0, 2: 0, 3: 0, "unranked": 0}
    for student, course in matches.items():
        ranking = get_faculty_ranking(course, student)
        if ranking is None or ranking.faculty_rank not in (1, 2, 3):
            # Manual override to an un-ranked course leaves no faculty ranking row.
            faculty_rank_counts["unranked"] += 1
        else:
            faculty_rank_counts[ranking.faculty_rank] += 1
    
    # Weight: rank 1 = 1.0, rank 2 = 0.7, rank 3 = 0.3
    faculty_satisfaction = (
        faculty_rank_counts[1] * 1.0 +
        faculty_rank_counts[2] * 0.7 +
        faculty_rank_counts[3] * 0.3
    ) / len(matches)
    
    return MatchingMetrics(
        total_positions=sum(get_target_hiring_number(c) for c in get_all_courses()),
        matched_positions=len(matches),
        unmatched_positions=get_total_positions() - len(matches),
        student_satisfaction=student_satisfaction,
        faculty_satisfaction=faculty_satisfaction,
        choice_distribution=choice_counts,
        faculty_rank_distribution=faculty_rank_counts
    )
```

## Re-Matching on Decline

After offers are sent (via REDCap), declines re-open slots. The matcher must support an incremental re-run:

```python
def rematch_on_declines(semester: str, declined: List[Tuple[str, str]]) -> MatchingResults:
    """
    Handle students who declined their offer.

    declined: list of (vunetid, course_number) that were offered and declined.

    Steps:
    1. Remove declined assignments and re-open those slots.
    2. Remove the declining students from the candidate pool (they're out).
    3. Re-run faculty-proposing Gale-Shapley restricted to:
       - Affected courses (those with newly-opened slots), and
       - Remaining unmatched students who applied to those courses.
    4. Merge new matches with the existing finalized set.
    5. Iterate until no further declines (each REDCap round may produce more).
    """
    ...
```

This loop is required because the legacy process had no programmatic way to handle declines and students fell through the cracks — the failure mode the Fall 2024 coverage test is designed to catch.

## Manual Overrides

After automatic matching, allow manual adjustments:

```python
def manual_override(
    semester: str,
    vunetid: str,
    old_course: Optional[str],
    new_course: str,
    reason: str
) -> bool:
    """
    Manually reassign student to different course.
    
    Checks:
    1. Student qualified for new course
    2. New course has capacity
    3. No hard constraints violated
    """
    # Validate
    if not is_qualified(vunetid, new_course):
        raise ValidationError(f"Student not qualified for {new_course}")
    
    if is_course_full(new_course, semester):
        raise ValidationError(f"Course {new_course} is at capacity")
    
    # Remove old assignment
    if old_course:
        remove_assignment(semester, vunetid, old_course)
    
    # Add new assignment
    add_assignment(
        semester=semester,
        vunetid=vunetid,
        course_number=new_course,
        assignment_type="manual",
        notes=reason
    )
    
    # Log override for audit
    log_manual_override(semester, vunetid, old_course, new_course, reason)
    
    return True
```

## Testing Requirements

### Unit Tests
```python
def test_stable_matching_basic():
    """Test basic 2x2 matching scenario."""
    # Setup: 2 students, 2 courses, clear preferences
    # Expected: Stable matching found
    pass

def test_blocking_pair_detection():
    """Test that blocking pairs are correctly identified."""
    pass

def test_hard_constraints():
    """Test that hard constraints are never violated."""
    # do_not_hire, rank 3, no grade
    pass

def test_tiebreaking():
    """Test tiebreaker logic when faculty rank ties."""
    pass
```

### Integration Test: Fall 2024 Coverage
```python
def test_fall_2024_coverage():
    """
    Load Fall 2024 historical data and run matching.
    PASS CRITERION: every student who was actually placed in F24 gets
    placed somewhere qualifying. Assignment-identity match is diagnostic only.
    """
    load_historical_data("F24")
    # Note: returning graders go through the REDCap pre-process first.
    place_returning_graders_from_redcap("F24")

    results = run_stable_matching("F24")

    actual_placed = set(get_actual_assignments("F24").keys())
    predicted_placed = set(results.assignments.keys())

    missed = actual_placed - predicted_placed
    assert not missed, f"{len(missed)} F24-placed students unmatched: {sorted(missed)[:10]}"

    # Diagnostic only — NOT a pass/fail bar
    identity_rate = calculate_match_rate(results.assignments, get_actual_assignments("F24"))
    print(f"Diagnostic: identity-match rate = {identity_rate:.1%}")
```

## Algorithm Configuration

Allow tuning via config:

```python
class MatchingConfig:
    # Tiebreaker weights
    grade_weight: float = 1.0
    gpa_weight: float = 10.0
    student_preference_weight: float = 1.0

    # Constraints
    allow_rank_3_assignments: bool = False
    require_course_grade: bool = True
    minimum_gpa: Optional[float] = None

    # Matching options
    maximize_student_satisfaction: bool = True
    maximize_faculty_satisfaction: bool = True
```
