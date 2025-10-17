# Grader Assignment System - Matching Algorithm Specification

## Overview

The matching algorithm assigns students to grading positions based on:
1. **Student preferences** (ranked course choices 1-5)
2. **Faculty rankings** (1=Best, 2=Acceptable, 3=Not suitable)
3. **Student qualifications** (grades, GPA, previous experience)
4. **Constraints** (do_not_hire flags, position limits)

## Algorithm: Modified Gale-Shapley (Stable Matching)

### Why Stable Matching?
- Ensures no student-course pair would prefer each other over their current assignments
- Produces fair, justifiable assignments
- Handles conflicting preferences systematically

### Algorithm Steps

```python
def run_stable_matching(semester: str) -> MatchingResults:
    """
    Modified Gale-Shapley algorithm for grader assignment.
    
    Properties:
    - Student-proposing (students "propose" to courses)
    - Courses "accept" or "reject" based on faculty preferences
    - Iterates until stable matching found or no more proposals possible
    """
    
    # Step 1: Initialize
    unmatched_students = get_all_applicants(semester)
    course_matches = {course: [] for course in get_all_courses(semester)}
    student_matches = {}
    
    # Step 2: Build preference lists
    student_preferences = build_student_preference_lists(semester)
    faculty_preferences = build_faculty_preference_lists(semester)
    
    # Step 3: Apply hard constraints
    apply_constraints(student_preferences, faculty_preferences)
    
    # Step 4: Run matching iterations
    while unmatched_students:
        student = unmatched_students.pop(0)
        
        # Get student's next preferred course (not yet proposed to)
        course = get_next_preference(student, student_preferences)
        
        if course is None:
            # Student has exhausted all preferences
            continue
        
        # Course evaluates student
        if should_accept(course, student, faculty_preferences, course_matches):
            # Accept student
            if student in student_matches:
                # Student was previously matched, unmatch old course
                old_course = student_matches[student]
                course_matches[old_course].remove(student)
            
            student_matches[student] = course
            course_matches[course].append(student)
            
            # Check if course is over-capacity
            capacity = get_course_capacity(course)
            if len(course_matches[course]) > capacity:
                # Reject lowest-ranked student
                rejected = get_lowest_ranked_student(
                    course, 
                    course_matches[course], 
                    faculty_preferences
                )
                course_matches[course].remove(rejected)
                del student_matches[rejected]
                unmatched_students.append(rejected)
        else:
            # Course rejects student, add back to unmatched
            unmatched_students.append(student)
    
    # Step 5: Verify stability
    is_stable = verify_stability(student_matches, student_preferences, faculty_preferences)
    
    return MatchingResults(
        assignments=student_matches,
        is_stable=is_stable,
        metrics=calculate_metrics(student_matches, student_preferences, faculty_preferences)
    )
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
    2. Previous grader experience (yes > no)
    3. Course grade (A+ > A > A- > B+ > ...)
    4. Overall GPA (higher > lower)
    5. Student preference (1 > 2 > 3 > 4 > 5)
    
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
    
    # Previous grader: +100 points
    if is_previous_grader(vunetid):
        score += 100
    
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
- **Previous grader experience**: +100 points in tiebreaker
- **Higher course grade**: More points in tiebreaker  
- **Higher GPA**: More points in tiebreaker
- **Student preference**: Slight bonus in tiebreaker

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
        # Get courses student prefers to current assignment
        student_pref_list = student_prefs[student]
        better_courses = student_pref_list[:student_pref_list.index(current_course)]
        
        for better_course in better_courses:
            # Would this course prefer student over its worst current assignee?
            current_assignees = [s for s, c in matches.items() if c == better_course]
            faculty_pref_list = faculty_prefs[better_course]
            
            # Find worst current assignee
            worst_assignee_rank = max(
                faculty_pref_list.index(a) for a in current_assignees
            )
            student_rank = faculty_pref_list.index(student)
            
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
    
    # Student satisfaction
    choice_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
    for student, course in matches.items():
        pref_list = student_prefs[student]
        choice_num = pref_list.index(course) + 1
        choice_counts[choice_num] += 1
    
    # Weight: 1st choice = 1.0, 2nd = 0.8, 3rd = 0.6, 4th = 0.4, 5th = 0.2
    student_satisfaction = sum(
        choice_counts[i] * (1.0 - (i-1) * 0.2)
        for i in range(1, 6)
    ) / len(matches)
    
    # Faculty satisfaction
    faculty_rank_counts = {1: 0, 2: 0, 3: 0}
    for student, course in matches.items():
        ranking = get_faculty_ranking(course, student)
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

### Integration Test: Fall 2024 Recreation
```python
def test_fall_2024_matching():
    """
    Load Fall 2024 historical data and run matching.
    Target: 80%+ match with actual Fall 2024 assignments.
    """
    # Load historical data
    load_historical_data("F24")
    
    # Run matching
    results = run_stable_matching("F24")
    
    # Load actual F24 assignments
    actual = get_actual_assignments("F24")
    
    # Compare
    match_rate = calculate_match_rate(results.assignments, actual)
    
    assert match_rate >= 0.80, f"Match rate {match_rate} < 80%"
```

## Algorithm Configuration

Allow tuning via config:

```python
class MatchingConfig:
    # Tiebreaker weights
    previous_grader_bonus: int = 100
    grade_weight: float = 1.0
    gpa_weight: float = 10.0
    student_preference_weight: float = 1.0
    
    # Constraints
    allow_rank_3_assignments: bool = False
    require_course_grade: bool = True
    minimum_gpa: Optional[float] = None
    
    # Matching options
    prefer_previous_graders: bool = True
    maximize_student_satisfaction: bool = True
    maximize_faculty_satisfaction: bool = True
```
