# Change Review Study

This is the replication package for Experimentation & Evaluation, Assignment 2. It tests whether unified or side-by-side diffs affect the accuracy and speed of reviewing proposed changes. Each participant uses both layouts and reviews the same 16 scenarios as everyone else, in either Python or everyday English.

## Run locally

1. Extract the ZIP and open a terminal in the project folder. Run `python3 serve.py` on macOS or Linux, or `py -3 serve.py` on Windows. The study server uses Python 3.10 or newer and runs without internet access or extra packages.
2. On the organizer’s computer, open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) in a recent desktop browser. Keep the terminal running during collection. If port 8000 is in use, add `--port 8001` to the server command and open [http://127.0.0.1:8001/](http://127.0.0.1:8001/).
3. Use [pilot mode](http://127.0.0.1:8000/#mode=pilot) for practice runs. These rows are marked `pilot` in the CSV and the analysis excludes them. The main study address assigns formal session numbers.

## Host online

GitHub Pages serves the participant page at `https://sir-21.github.io/Experiment-2/participant/`. The hosted Python API in `render.yaml` uses Render's free web service. The first request after an idle period can take longer while the service starts.

The hosted API uses the private `SiR-21/Experiment-2-data` repository. Initialize its default branch with `responses.csv`, `session_numbers.txt`, and `participant_counter.txt` from the current `data/` folder when continuing existing collection. Provide `STUDY_GITHUB_TOKEN` in Render as a fine-grained GitHub token with Contents read and write access to that private repository. Set `studyHostedApi` in `participant/hosted-config.js` to the deployed HTTPS service origin and push the participant site. The API stores each response batch and its assignment state in the private repository before confirming the save.

Use the hosted link for collection once it is connected. Clone the private data repository once, then run `git pull` there to retrieve updates. To view the private dashboard locally, run `python3 serve.py --data-dir /path/to/Experiment-2-data` from this project. Open `/analyse` on that local server.

## Pilot and recruit

- Pilot with at least one person comfortable reading Python and one person who is unsure or uncomfortable. Use pilot mode. Check whether they understand Yes/No, both comparison layouts and the short rules. Ask whether either display required scrolling and note the approximate session length. Record actual issues, changes and the version used. Freeze the materials and analysis rules before the study.
- Invite Prof. Gabriele Bavota and Giuseppe Crupi. Aim for at least 20 real participants, ideally at least 10 per track. Friends and classmates who qualify can participate independently. Record recruitment counts and convenience sampling for the report. A participant has one session, and there is no passing score.
- The app asks whether participants can comfortably read Python and assigns the Code or Text track from their answer.
- The server assigns the next participant ID and study session number when the participant submits the setup form. Study session numbers start at **19** and advance across both tracks. A restart after an unfinished attempt receives a new ID and session number. Report the final sequence counts and any imbalance from attrition.

## Share and collect

Run each session independently on the organizer’s computer. Use the same browser, screen and input device when possible. The local server records each assignment in `data/session_numbers.txt` and appends the 16 review responses from each finished session to `data/responses.csv`.

`data/participant_counter.txt` holds the last issued participant number. A fresh study starts at `0` and issues `ID_01`. Setting the file to `10` before starting a session issues `ID_11` if higher numbers have yet to be used. The server considers both the counter and previously issued IDs, so previously assigned IDs stay reserved. Keep the counter, assignment log and responses together when moving or backing up the study.

Limit access to the study files and keep recruitment contacts separate from the CSV dataset. Share the participant instructions with participants. Follow your course’s collection and retention instructions.

### Participant workflow

1. Open the study page on the organizer’s laptop or desktop. Close other distracting windows and keep the study tab active.
2. Read the instructions, answer the short background form and choose whether to take part. The study assigns your participant ID when you continue to practice.
3. Complete two practice reviews, one per layout. Practice includes an explanation after each response.
4. Complete two blocks of eight tasks. For every task, choose **Show task**, read the request and proposed changes, and answer **Yes** or **No**. Pauses between tasks are untimed. The study gives no correctness feedback.
5. Wait for the final screen to confirm that your responses are saved. The organizer can then select **Start next participant** for a fresh setup form. Refreshing or closing the tab before finishing abandons the current session.

### Invitation text

> I’m running a short study for a university course. You’ll review changes to everyday rules or short Python snippets, depending on your experience. Participation is voluntary. Please complete the practice and review tasks by yourself. The study assigns a participant ID and saves your responses and timings under that ID when you finish. Thanks for helping.

## Design and measurement plan

**Treatment.** Diff layout has two levels, unified and side by side. Layout is within-participant, which controls for stable differences in review skill and baseline speed. Code versus text track is determined by self-reported ability to read Python and is an observational grouping. A cohort difference cannot establish a causal effect of programming proficiency because cohort and material differ together.

**Stimuli.** Four rule rows and two numeric fields per row in both tracks. Each proposal makes both requested edits and shows two changed rows. Eight proposals additionally change an unrequested value in an already edited row. Equal changed-line counts prevent participants from answering by counting highlights. Scenario sets X and Y contain four Yes and four No proposals each. The before and after values, request, answer key, colors, change markers, and Yes/No interaction are shared across layouts. The track variants convey the same rules in code or prose. See `TASKS.md` and `participant/scenarios.js`.

**Counterbalancing.** The same four-sequence cycle runs independently in each track. New track slots start at 19, leaving slots 1–18 available for earlier exports. The study-wide session number tracks participation across both tracks. Within each block, the app shuffles the eight tasks using a fixed versioned seed derived from track and slot. The CSV stores the seed, slot and realized order. Each participant sees each scenario once, gets eight trials per layout and has four Yes and four No trials per layout.

| Sequence | Track slots | First block | Second block |
| --- | --- | --- | --- |
| A | 1, 5, 9, … | X, unified | Y, side by side |
| B | 2, 6, 10, … | X, side by side | Y, unified |
| C | 3, 7, 11, … | Y, unified | X, side by side |
| D | 4, 8, 12, … | Y, side by side | X, unified |

A/B and C/D are complementary pairs. Ten completed consecutive slots in a track give five unified-first and five side-by-side-first sessions, and each scenario appears five times per layout. A full four-slot cycle also crosses each scenario set with both block positions and layouts. Inspect actual counts after dropout.

**Controls.** Use the same neutral instructions, two feedback-enabled practice trials, hidden research hypotheses, no measured feedback, and unchanged response buttons and styling. Practice follows the assigned layout order and uses separate scenarios. Use current desktop browsers, a browser viewport at least 760 CSS pixels wide, and the same device throughout a session. Remote hardware, interruptions and outside help remain partly uncontrolled. Optional background answers describe programming frequency and previous diff tool use.

**Timing.** The browser records elapsed time using a monotonic clock, from the animation-frame callback that enables the buttons immediately before the task’s first paint to the first registered Yes/No activation. Setup, practice and pauses between tasks are untimed for the study. The app records tab hiding/window blur and viewport resizing during a shown task. Times include reading and input, and are estimates of display-to-response latency on the participant’s device.

**Outcomes.** Compare each participant’s percent correct in each layout using all 16 valid responses. Analyze response time independently, using each participant’s median of eligible correct responses per layout. Eligibility requires an active, unchanged display, a response of at least 250 ms and at most 60 s, and at least three eligible trials in each layout for a pair. Trial exclusions are counted in this order: incorrect, interrupted (blur/hidden/resize), too short, too long. The minimum per layout avoids basing a median on one or two fast replies. Repeat the timing summary without the long-time cap to check sensitivity.

**Inference.** The effect is the mean of the participant-level paired differences (side by side minus unified). Participant-level pairing avoids treating correlated trials from the same person as independent. Using the median within a participant and layout reduces the impact of isolated pauses on a skewed latency distribution. The script gives track-stratified percentile bootstrap intervals for paired mean differences (10,000 resamples), and two-sided paired sign-flip tests for the two pooled outcomes. The sign-flip test assumes the participant differences are sign-symmetric under the null. It enumerates signs when there are at most 16 nonzero differences and uses 49,999 seeded draws otherwise. Holm adjustment covers the two pooled outcomes. Track summaries are exploratory. All random calculations use the fixed analysis seed 4815. Small samples and fixed items limit precision and generalization. Consider accuracy and time together, including any trade-off.

## Reproduce the results

The server creates `data/responses.csv` as participants finish. Add `/analyse` to the local server address to see the latest paired accuracy and response-time charts, layout statistics, tests and timing exclusions. **Refresh analysis** reads the saved file again.

Use the commands below to generate tables and figures for the report. Use a new results folder for each changed data snapshot, especially if rerunning after fixing a duplicate.

From the project root on macOS or Linux with Python 3.10 or newer:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r analysis/requirements.txt
.venv/bin/python analysis/analyze.py data/responses.csv --out results
```

On Windows with the Python launcher:

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r analysis\requirements.txt
.venv\Scripts\python.exe analysis\analyze.py data\responses.csv --out results
```

The analyzer accepts the shared CSV, older individual exports, or a directory of CSVs. It checks the app version, task order, answer key, scores, duplicate rows and completeness. It reports pilot sessions, malformed or incomplete sessions, and duplicate assignments in `intake_audit.csv`. If two complete study IDs use the same track and slot, both stay out pending organizer review. Check the original files, resolve the conflict according to your intake record, and rerun from a fresh input folder. Never choose a file based on the score it produces.

| Output | Use |
| --- | --- |
| `intake_audit.csv` | Check included and excluded records. Keep this internal if filenames contain contact information. |
| `accepted_trials.csv` | Validated input trials for replication. |
| `participant_metrics.csv` | Per-layout accuracy, timing counts and medians for each participant. |
| `report_tables.md` | Table 1 sample and balance, Table 2 paired outcomes and tests, Table 3 timing exclusions, Table 4 timing sensitivity. |
| `figure_1_accuracy.*`, `figure_2_time.*` | Colored box plots in PNG and SVG. Lines connect paired participant points. Boxes show the interquartile range, horizontal bars the median, and whiskers extend to the farthest values within 1.5 IQR. Individual points show all included participants. |

Use `report-template.docx` to draft the report and transfer it to the [course report template](https://docs.google.com/document/d/15bMj3uRYM_1-wCPNZNBcXN3XaaIgWIdU_XxSeQloqb4/edit?usp=sharing). Replace every bracketed field with actual information. In the Results section, give both layout values, signed differences, uncertainty, and exact table/figure references. Record real departures from the plan and report any missing cohorts or inconclusive results accurately. Include the course-required generative-tool disclosure. Submit the report on iCorsi and include the source, instructions and allowed replication data and outputs with the submission.

## CSV reference

- `version`, `mode`, `participant_id` identify the app version, session type and participant. Formal participants receive sequential IDs such as `ID_01`, `ID_02` and `ID_03`. Pilots receive random IDs.
- `session_number` is the study-wide number assigned at setup, starting at 19. Pilot rows leave this field blank.
- `track`, `slot`, `sequence`, `seed` define the assigned design.
- `programming_frequency` and `diff_familiarity` capture background responses.
- `trial` is the 1–16 presentation position. `block`, `scenario`, `layout` identify the specific stimulus. Leading zeros in scenario IDs are meaningful, so leave the saved CSV unchanged.
- `expected`, `answer`, `correct` store the answer key, given answer and automatic score (1/0).
- `rt_ms` is the elapsed time in milliseconds. `attention_lost` and `resized` are 1/0 trial flags. `viewport_width` and `viewport_height` record CSS pixels at timer start.

## Generative-tool disclosure

OpenAI Codex was used to help design the counterbalancing and controls, draft the matched scenarios and practice feedback, implement the browser app and CSV export, build and test the analysis scripts, and draft the replication instructions and report template. Software checks used automated test responses kept outside the replication package. Results tables, sample counts and interpretations in the report must come from actual collection and analysis. Add any subsequent tool use and document your own pilot checks, edits, validation and interpretation.
