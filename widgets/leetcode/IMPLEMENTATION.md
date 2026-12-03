# LeetCode Profile Card Generator

## 1. Project Overview

Develop a standalone Python application that generates a custom SVG card with LeetCode statistics.

The generated card will be displayed in a GitHub Profile README and automatically updated using GitHub Actions.

The main goal is to combine information currently displayed in two separate LeetCode cards into one unified SVG image.

The current implementation uses:

- LeetCard Contest Card
- LeetCard Heatmap Card

Both cards duplicate some information, especially Easy / Medium / Hard statistics.

The new implementation must eliminate this duplication and provide full control over the card layout and appearance.

### Target username

`askashh`

### Main requirements

The generated SVG must display:

1. LeetCode username and global ranking.
2. Total solved problems.
3. Easy / Medium / Hard solved statistics.
4. Current contest rating.
5. Highest contest rating.
6. Contest rating history chart.
7. Activity heatmap covering the last 52 weeks.

Everything must be displayed in a single SVG image.

---

# 2. Expected Design

Create a modern dark-themed card inspired by the current LeetCard design and GitHub contribution heatmap.

### Card dimensions

Recommended initial dimensions:

- Width: 1000 px
- Height: 430 px

The dimensions can be adjusted if necessary to improve readability.

### Layout

The card should have the following structure:

```text
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│  LeetCode   askashh                                Rank #35775   │
│                                                                  │
│  ┌──────────────┐    Easy       ████████░░    285 / 978          │
│  │              │                                                 │
│  │              │    Medium     ███████░░░    534 / 2155         │
│  │    1007      │                                                 │
│  │   SOLVED     │    Hard       █████░░░░░    188 / 996          │
│  │              │                                                 │
│  └──────────────┘                                                 │
│                                                                  │
│  ─────────────────────────────────────────────────────────────   │
│                                                                  │
│  CONTEST RATING                   ACTIVITY (LAST 52 WEEKS)       │
│                                                                  │
│  2445                              ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪          │
│  Highest: 2445                     ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪          │
│                                    ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪          │
│  ┌──────────────────────┐          ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪          │
│  │                      │          ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪ ▪          │
│  │   Rating history     │                                            │
│  │                      │                                            │
│  └──────────────────────┘                                            │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

This is a conceptual layout, not a pixel-perfect specification.

### Important layout requirements

- Easy / Medium / Hard statistics must appear only once.
- Activity heatmap must be displayed in the bottom-right section.
- Contest rating chart must be displayed in the bottom-left section.
- Do not duplicate solved statistics.
- All elements must fit inside one SVG.
- Avoid unnecessary whitespace.
- Keep text readable when displayed in GitHub README.
- Maintain consistent spacing and alignment.

---

# 3. Visual Style

Use a dark theme inspired by GitHub Dark and the existing LeetCard.

### Color palette

| Element | Color |
|---|---|
| Background | `#0D1117` |
| Primary text | `#F0F6FC` |
| Secondary text | `#8B949E` |
| Borders | `#30363D` |
| LeetCode orange | `#FFA116` |
| Easy | `#00B8A3` |
| Medium | `#FFC01E` |
| Hard | `#FF375F` |

### Heatmap colors

Use a GitHub-style green palette:

| Activity | Color |
|---|---|
| 0 submissions | `#161B22` |
| 1–2 submissions | `#0E4429` |
| 3–5 submissions | `#006D32` |
| 6–9 submissions | `#26A641` |
| 10+ submissions | `#39D353` |

### Typography

Use a monospace font for numerical statistics and secondary information.

Preferred font:

`JetBrains Mono`

Use a clean sans-serif font for headings.

SVG must specify reasonable fallback fonts because GitHub may not have JetBrains Mono available.

Example:

```svg
font-family="JetBrains Mono, monospace"
```

### General design principles

- Minimalistic.
- Modern.
- Dark background.
- Subtle borders.
- No excessive gradients.
- No unnecessary decorative elements.
- Clear visual hierarchy.
- Consistent typography.

The card should look like a polished developer statistics dashboard.

---

# 4. Project Architecture

Use the following project structure:

```text
leetcode-profile/
│
├── .github/
│   └── workflows/
│       └── update-stats.yml
│
├── src/
│   ├── __init__.py
│   ├── leetcode_api.py
│   ├── data_processor.py
│   ├── generate_card.py
│   └── svg_renderer.py
│
├── tests/
│   ├── test_data_processor.py
│   └── test_svg_renderer.py
│
├── assets/
│   └── leetcode-stats.svg
│
├── requirements.txt
├── README.md
└── IMPLEMENTATION.md
```

### Responsibilities

#### `leetcode_api.py`

Responsible for:

- Sending GraphQL requests to LeetCode.
- Retrieving user statistics.
- Retrieving contest ranking information.
- Retrieving submission calendar.
- Handling API errors.
- Returning normalized raw data.

#### `data_processor.py`

Responsible for:

- Processing solved problem statistics.
- Calculating total solved problems.
- Processing contest rating history.
- Calculating highest contest rating.
- Processing activity calendar.
- Preparing data structures for SVG rendering.

#### `svg_renderer.py`

Responsible for:

- Generating the complete SVG document.
- Rendering text and numerical statistics.
- Rendering progress bars.
- Rendering contest rating chart.
- Rendering activity heatmap.
- Handling SVG dimensions and layout.

#### `generate_card.py`

Main entry point.

Responsible for:

1. Reading configuration.
2. Fetching LeetCode statistics.
3. Processing data.
4. Generating SVG.
5. Saving the result to `assets/leetcode-stats.svg`.

---

# 5. Data Collection

Use LeetCode's GraphQL endpoint:

`https://leetcode.com/graphql`

The endpoint is not an officially documented public API. Implement the integration defensively because query schemas and access restrictions may change.

Use Python `requests`.

### Request headers

```python
HEADERS = {
    "Content-Type": "application/json",
    "Referer": "https://leetcode.com/",
    "User-Agent": "Mozilla/5.0"
}
```

### Required information

#### A. User profile

GraphQL field:

`matchedUser`

Retrieve:

- Username.
- Global ranking.
- Solved problem statistics.
- Activity calendar.

#### B. Solved problems

GraphQL field:

`submitStatsGlobal`

Retrieve:

- Easy solved.
- Medium solved.
- Hard solved.
- Total solved.

Also retrieve `allQuestionsCount` to calculate progress relative to the total number of available problems in each difficulty.

Example normalized structure:

```python
{
    "total_solved": 1007,
    "easy": {
        "solved": 285,
        "total": 978
    },
    "medium": {
        "solved": 534,
        "total": 2155
    },
    "hard": {
        "solved": 188,
        "total": 996
    }
}
```

Do not hardcode these values.

#### C. Contest ranking

GraphQL fields:

- `userContestRanking`
- `userContestRankingHistory`

Retrieve:

- Current contest rating.
- Global contest ranking.
- Top percentage.
- Number of attended contests.
- Contest rating history.
- Contest timestamps.
- Historical contest rankings.

Use only contests where:

`attended == true`

Ignore contests that the user did not attend.

Sort the history chronologically by contest timestamp.

Calculate highest contest rating from the actual history.

Important:

If the user has no contest history, handle this gracefully.

Do not display fabricated values.

#### D. Activity calendar

GraphQL field:

`userCalendar`

Retrieve:

- `submissionCalendar`
- `totalActiveDays`
- `streak`

The submission calendar is a JSON-encoded string containing Unix timestamps and submission counts.

Example:

```json
{
    "1764547200": 3,
    "1764633600": 7,
    "1764720000": 1
}
```

Convert the JSON string into a Python dictionary.

Important:

- Timestamps represent Unix time.
- Normalize timestamps to calendar dates consistently.
- Handle timezone conversion carefully.
- Missing dates must be interpreted as zero submissions.
- Generate a complete 52-week calendar, including inactive days.

Do not assume that every timestamp is present.

---

# 6. Data Processing

Create independent functions in `data_processor.py`.

Suggested functions:

```python
def process_solved_stats(data):
    pass


def process_contest_history(data):
    pass


def calculate_highest_rating(history):
    pass


def process_activity_calendar(calendar):
    pass
```

### A. Solved statistics

Calculate:

- Total solved.
- Easy solved.
- Medium solved.
- Hard solved.
- Percentage of solved problems for each difficulty.

Progress bar formula:

```python
progress = solved / total
```

Clamp the result between 0 and 1.

### B. Contest history

Prepare an ordered list:

```python
[
    {
        "timestamp": 1760000000,
        "rating": 1600,
        "ranking": 1200,
        "contest": "Weekly Contest"
    },
    {
        "timestamp": 1761000000,
        "rating": 1750,
        "ranking": 800,
        "contest": "Biweekly Contest"
    }
]
```

Requirements:

- Sort chronologically.
- Exclude contests not attended.
- Handle missing ratings.
- Handle empty history.
- Calculate maximum rating.
- Do not fabricate intermediate rating values.

### C. Activity calendar

The heatmap must cover the last 52 weeks.

Requirements:

- Display 7 rows representing weekdays.
- Display 52 columns representing weeks.
- Use consistent calendar positioning.
- Start and end dates must be calculated dynamically.
- Missing days must have zero activity.
- Account for leap years.
- Use the current date as the end of the calendar.

Use a consistent timezone when converting Unix timestamps into dates.

### Heatmap intensity

Use the following initial thresholds:

```python
def get_activity_color(count):
    if count == 0:
        return "#161B22"
    elif count <= 2:
        return "#0E4429"
    elif count <= 5:
        return "#006D32"
    elif count <= 9:
        return "#26A641"
    else:
        return "#39D353"
```

Keep this function independent from SVG generation.

---

# 7. SVG Rendering

Implement all graphics directly in SVG.

Do not use Matplotlib for the final card.

Do not generate a PNG and convert it to SVG.

The final result must be a native SVG document.

### A. Main SVG

Generate an SVG with:

```svg
<svg
    xmlns="http://www.w3.org/2000/svg"
    width="1000"
    height="430"
    viewBox="0 0 1000 430"
>
```

Use reusable helper functions for:

- Text.
- Lines.
- Rectangles.
- Circles.
- Progress bars.
- Heatmap cells.
- Chart paths.

### B. Progress bars

For Easy / Medium / Hard:

- Display difficulty name.
- Display solved / total.
- Display a horizontal progress bar.
- Use difficulty-specific colors.

Progress bar width must be proportional to the solved percentage.

### C. Contest rating chart

Draw a line chart using SVG `<polyline>` or `<path>`.

Requirements:

- X-axis represents chronological contest order.
- Y-axis represents contest rating.
- Display current rating above the chart.
- Display highest rating separately.
- Use LeetCode orange for the line.
- Add subtle horizontal grid lines.
- Avoid excessive axis labels.
- Ensure the graph scales correctly for different rating ranges.

Normalize chart coordinates.

For each point:

```python
x = left + i * (width / (n - 1))

y = bottom - (
    (rating - min_rating) /
    (max_rating - min_rating)
) * height
```

Handle edge cases:

- Zero contests.
- One contest.
- Identical ratings.
- Missing rating values.

Do not divide by zero.

### D. Activity heatmap

Generate 52 columns and 7 rows.

Each cell represents one day.

Suggested cell dimensions:

- Width: 10 px.
- Height: 10 px.
- Gap: 3 px.

Adjust dimensions to fit the available space.

Add subtle rounded corners.

Optionally display weekday labels and month labels.

Use SVG `<rect>` elements.

Add a `<title>` element to each cell containing:

- Date.
- Number of submissions.

Example:

```svg
<title>2026-12-03: 5 submissions</title>
```

This provides basic hover information in SVG viewers.

---

# 8. Configuration

Keep configuration separate from implementation.

Use environment variables or a small configuration section.

Required configuration:

```python
USERNAME = "askashh"

OUTPUT_PATH = "assets/leetcode-stats.svg"

CARD_WIDTH = 1000
CARD_HEIGHT = 430

ACTIVITY_WEEKS = 52
```

The username should be configurable without changing the source code.

No LeetCode credentials should be required for the initial implementation.

If the public API requires authentication, do not silently introduce hardcoded credentials.

Document the requirement and support optional environment-based credentials if necessary.

Never commit cookies, session tokens or API secrets.

---

# 9. Error Handling

The application must handle:

- Network errors.
- HTTP errors.
- API timeouts.
- Invalid JSON responses.
- GraphQL errors.
- Missing user profiles.
- Missing contest history.
- Missing activity calendar.
- Unexpected response structures.
- Rate limiting.

Use reasonable request timeouts.

Do not overwrite an existing valid SVG if data collection or rendering fails.

Recommended implementation:

1. Fetch all required data.
2. Validate the response.
3. Process the data.
4. Generate SVG into a temporary file.
5. Validate the generated SVG.
6. Atomically replace the previous SVG.

If the API is temporarily unavailable, preserve the last successful card.

Print useful error messages.

---

# 10. Testing

Create unit tests for data processing and SVG rendering.

### Data processing tests

Test:

- Correct total solved calculation.
- Correct Easy / Medium / Hard statistics.
- Contest history sorting.
- Exclusion of unattended contests.
- Highest rating calculation.
- Empty contest history.
- Activity calendar generation.
- Missing activity dates.
- Leap year handling.
- Heatmap color thresholds.
- Timezone consistency.

Use mocked API responses.

Tests must not depend on LeetCode availability.

### SVG rendering tests

Verify:

- SVG document is valid XML.
- Correct dimensions.
- All required sections exist.
- No duplicate solved statistics.
- Heatmap contains the expected number of cells.
- Contest chart contains the expected number of points.
- Empty data does not break rendering.
- Special characters in usernames are escaped.

Use Python's standard XML parser for basic validation.

---

# 11. GitHub Actions

Create:

`.github/workflows/update-stats.yml`

The workflow must:

1. Run daily.
2. Support manual execution through `workflow_dispatch`.
3. Install Python dependencies.
4. Execute the generator.
5. Commit the updated SVG if it changed.

Suggested configuration:

```yaml
name: Update LeetCode Stats

on:
  schedule:
    - cron: "0 6 * * *"

  workflow_dispatch:

permissions:
  contents: write

jobs:
  update:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install dependencies
        run: pip install -r requirements.txt

      - name: Generate SVG
        run: python -m src.generate_card

      - name: Commit updated card
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

          git add assets/leetcode-stats.svg

          git diff --cached --quiet || (
            git commit -m "Update LeetCode statistics"
            git push
          )
```

Do not add a push trigger unnecessarily.

The workflow should not create an infinite update loop.

If the generated SVG has not changed, do not create a commit.

---

# 12. README Integration

The generated card must be displayed in the GitHub Profile README.

Replace the existing two LeetCard images with:

```html
<p align="center">
  <img
    src="./assets/leetcode-stats.svg"
    alt="LeetCode Statistics"
    width="100%"
  />
</p>
```

Keep the rest of the README unchanged.

The final README should continue to support the existing Kaggle section and other profile information.

---

# 13. Dependencies

Keep dependencies minimal.

Suggested `requirements.txt`:

```text
requests
```

Use Python standard library for:

- JSON.
- XML generation.
- Date calculations.
- File operations.
- Math.
- Unit testing.

Avoid unnecessary third-party dependencies.

---

# 14. Development Workflow

Implement the project incrementally.

### Phase 1: API integration

- Implement LeetCode GraphQL client.
- Retrieve all required information.
- Validate actual API responses.
- Save a sample response locally for testing.
- Verify that contest history and activity calendar are available.

Do not assume that the proposed GraphQL query works unchanged.

Inspect the actual response and adjust query fields if necessary.

### Phase 2: Data processing

- Implement normalization.
- Implement contest history processing.
- Implement heatmap calendar generation.
- Add unit tests.

### Phase 3: SVG renderer

- Implement the complete card.
- Match the proposed layout.
- Generate the first SVG.
- Inspect the rendered SVG visually.
- Fix spacing, alignment and typography.

If possible, render the SVG locally to PNG for visual inspection.

The final artifact must remain SVG.

### Phase 4: Integration

- Connect API client to data processor.
- Connect data processor to SVG renderer.
- Implement the main entry point.
- Generate the final card.

### Phase 5: GitHub Actions

- Create the workflow.
- Test manual execution.
- Verify that SVG is committed.
- Verify that README displays the generated card.

---

# 15. Acceptance Criteria

The implementation is complete only when all requirements below are satisfied.

## Data

- [ ] Correct LeetCode username.
- [ ] Correct global ranking.
- [ ] Correct total solved.
- [ ] Correct Easy / Medium / Hard counts.
- [ ] Correct contest rating.
- [ ] Correct highest contest rating.
- [ ] Correct contest history.
- [ ] Correct activity calendar for 52 weeks.

## Design

- [ ] A single SVG card.
- [ ] No duplicate Easy / Medium / Hard statistics.
- [ ] Contest chart displayed in bottom-left.
- [ ] Activity heatmap displayed in bottom-right.
- [ ] Dark theme.
- [ ] Consistent typography.
- [ ] Readable text in GitHub README.
- [ ] No clipped or overlapping elements.

## Engineering

- [ ] Independent API client.
- [ ] Independent data processor.
- [ ] Independent SVG renderer.
- [ ] Unit tests.
- [ ] Error handling.
- [ ] No hardcoded statistics.
- [ ] No unnecessary dependencies.
- [ ] Existing SVG preserved on API failures.

## Automation

- [ ] GitHub Actions workflow.
- [ ] Daily automatic update.
- [ ] Manual workflow execution.
- [ ] Commit only when SVG changes.
- [ ] README displays the generated SVG.

---

# 16. Final Instructions for the Coding Agent

Work directly in the provided repository.

Before implementing anything:

1. Inspect the existing repository structure.
2. Inspect the current README.
3. Identify the existing LeetCode and Kaggle sections.
4. Preserve unrelated README content.
5. Validate the current LeetCode GraphQL API schema.

Do not blindly copy example API queries without testing them.

Prioritize correctness of data over visual implementation.

Implement the complete solution, not just a prototype.

Do not leave placeholder functions or TODO comments in the final implementation.

After implementation:

1. Run all unit tests.
2. Run the generator against the real LeetCode profile.
3. Validate the generated SVG.
4. Render it locally and inspect its appearance.
5. Fix any visual issues.
6. Verify README integration.
7. Provide a summary of implemented files and any remaining limitations.

The final result should be a self-contained, maintainable Python project that automatically generates a polished LeetCode statistics card for the GitHub profile.