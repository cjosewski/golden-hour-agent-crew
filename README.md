# Golden Hour Agent Crew

This repo is my submission for Assignment #3 (Build an Agent Crew) in ELVTR's
Multi-Agent AI for Game Development course. The crew targets my capstone game,
**Golden Hour** — a single-player VR serious game (Unreal Engine 5.8, PC
VR/OpenXR, Quest 3 via wireless streaming) that trains EMS and paramedic
trainees to triage, treat, and extract casualties from a mass-casualty
incident. Every casualty is backed by the open-source Pulse Physiology Engine,
so the casualty's face, breathing, and behavior are a live clinical readout
rather than scripted animation — a Yellow casualty can genuinely decay to Red
while the trainee works elsewhere. Trainees run SALT triage and MARCH-ordered
interventions in a re-escalating warm zone and are scored against real EMS
benchmarks.

## What this crew produces

One run produces `output/casualty_archetypes.json`: five complete casualty
archetype records for the game's POC active-shooter MCI scenario. The POC
needs 5-15 archetypes total, so the crew is rerun (with brief variations) to
build out the pool.

This output plugs into Golden Hour's data-driven scenario authoring layer —
the layer of the UE 5.8 project that defines casualty archetypes and scenario
parameters as data so that no gameplay value is hardcoded in Blueprint logic.
For the POC that layer is deliberately minimal: a flat data table of 5-15
casualty archetype records plus scenario tuning knobs, where each archetype
record bundles an injury loadout, a Pulse Physiology Engine patient file with
conditions, and a pre-baked physiology state trajectory with authored
treated/untreated branch points. At runtime the casualty actor composes
itself from one of these records: distant casualties play back the baked
trajectory, nearby or assessed casualties are promoted to a live Pulse engine
instance, and the SALT triage system derives each casualty's ground-truth
category from that physiology. The project's acceptance bar for this layer is
that a newly authored archetype loads with zero gameplay-code changes —
exactly the property that makes the archetype records this crew generates
directly consumable by the game.

Two rules from the game's design docs shape the whole pipeline:

- A casualty's expected triage category must be *derivable from its vitals*
  via the SALT algorithm, never asserted against them.
- Fields the design docs mark "[To be designed]" (for example the
  `survivable_with_resources` resource model) must ship tagged `TBD` — an
  invented value there is a defect. The GDD Consistency Reviewer exists to
  enforce this.

## The crew

Four agents, sequential pipeline, each a distinct gate (CrewAI
`Process.sequential` with explicit `context=` chaining):

| Agent | Role | Input | Output | Why the pipeline breaks without it |
|---|---|---|---|---|
| Scenario Designer | Drafts casualties as specific people with specific injuries for the POC scenario | Scenario brief + `design_facts.md` | 5 archetype drafts: persona, demographics, injury loadout, intended SALT category, mobility/consciousness/hearing, staging height | Nothing exists downstream — the validator, reviewer, and formatter have no casualties to work on |
| Physiology Validator | Makes each draft clinically coherent and Pulse-expressible | The 5 drafts | Validated archetypes: plausible baseline vitals, Pulse conditions/actions, untreated trajectory checkpoints, treated/untreated branch points, validation log | Drafts would carry narrative-driven vitals; a category not derivable from the vitals breaks the game's SALT ground-truth computation, and there would be no Pulse mappings or trajectories — the data the game actually plays back |
| GDD Consistency Reviewer | Audits validated archetypes against the design facts | Validated archetypes + `design_facts.md` | Approved archetypes + findings list, with every design-doc `TBD` field explicitly tagged | Records could violate GDD constraints (thresholds, staging-height rule, verb set, severity mix) and invented values could silently fill fields the design marks `TBD` — data the game would either reject or mis-train against |
| Data Formatter | Serializes approved content into the enforced schema | Approved archetypes | Strict JSON at `output/casualty_archetypes.json` (`output_json` schema + `output_file`) | Output stays prose; the UE 5.8 scenario layer consumes data records, not essays — nothing is game-ready |

## Architecture

The same diagram source is committed standalone as
[`architecture.mmd`](architecture.mmd).

```mermaid
flowchart TD
    BRIEF["Scenario brief<br/>(SCENARIO_BRIEF in crew.py:<br/>POC active-shooter MCI)"]
    FACTS["design_facts.md<br/>(GDD-distilled design facts)"]

    subgraph CREW["CrewAI sequential crew (crew.py)"]
        SD["Scenario Designer"]
        PV["Physiology Validator"]
        GR["GDD Consistency Reviewer"]
        DF["Data Formatter"]
        SD -->|"5 archetype drafts:<br/>persona, injury loadout,<br/>intended SALT category"| PV
        PV -->|"validated archetypes:<br/>vitals, Pulse conditions/actions,<br/>trajectory + branch points,<br/>validation log"| GR
        GR -->|"approved archetypes +<br/>findings list, TBD fields tagged"| DF
    end

    BRIEF --> SD
    FACTS --> SD
    FACTS --> PV
    FACTS --> GR

    DF -->|"schema-enforced JSON<br/>(output_json + output_file)"| OUT[("output/casualty_archetypes.json")]
    OUT --> GAME["Golden Hour (UE 5.8)<br/>data-driven scenario layer:<br/>casualty actors compose from records,<br/>SALT ground truth derives from physiology"]
```

## How to run

Prerequisites: [uv](https://docs.astral.sh/uv/) and an Anthropic API key.
The repo commits `.python-version` (3.13) and `uv.lock`, so `uv sync`
deterministically selects Python 3.13 (downloading it if needed — CrewAI
does not support Python 3.14) and installs the exact locked dependency set.

Windows PowerShell:

```powershell
git clone https://github.com/cjosewski/golden-hour-agent-crew.git
cd golden-hour-agent-crew
uv sync
$env:ANTHROPIC_API_KEY = "sk-ant-your-key"
uv run python crew.py
```

Notes:

- The API key is read from the environment only. It is never committed —
  `.env` is gitignored, and `.env.example` documents the two variables.
- The model defaults to `anthropic/claude-sonnet-4-20250514`; override with
  `$env:MODEL = "anthropic/<model-id>"` if you want a different one.
- CrewAI telemetry is disabled in-script (`CREWAI_DISABLE_TELEMETRY`).

## What to expect

The run takes a few minutes: a verbose console trace shows the four tasks
executing in order (design, validate, review, format), then the script
prints the archetype ids and expected triage categories and writes
`output/casualty_archetypes.json` — five records, each with persona,
demographics, baseline vitals, injury loadout, Pulse conditions/actions,
an untreated trajectory with branch points, SALT expectations, staging
height, intervention mappings, and `TBD` tags on the fields the design docs
leave open.

## Rubric map

| Criterion | Where it is satisfied |
|---|---|
| Working Crew (3.0) | `crew.py` — 4 agents, 4 sequential tasks with `context=` chaining; one `uv sync` + `uv run python crew.py` runs it end to end and writes `output/casualty_archetypes.json` |
| Game Connection (3.0) | This README names Golden Hour and explains the scenario-layer integration; `design_facts.md` is distilled from the game's actual GDDs; the output is the game's own archetype record format |
| Role Clarity (2.0) | Role table above — per-agent input, output, and a removal-impact column showing no agent is redundant |
| Architecture Diagram (1.0) | Mermaid diagram above (rendered by GitHub) and standalone in `architecture.mmd` |
| README (1.0) | This file |

---

Chad Josewski — ELVTR Multi-Agent AI for Game Development, Assignment #3
