"""Golden Hour casualty-archetype content crew.

ELVTR "Multi-Agent AI for Game Development" — Assignment #3.

Four agents run as a sequential CrewAI pipeline and emit a game-ready
casualty archetype data file for Golden Hour (UE 5.8, PC VR mass-casualty
triage trainer):

    Scenario Designer -> Physiology Validator -> GDD Consistency Reviewer
        -> Data Formatter -> output/casualty_archetypes.json

Design context comes from design_facts.md (distilled from the game's GDDs)
and is embedded directly into task descriptions — a plain file read, not RAG.
Fields the GDDs mark "[To be designed]" must stay tagged TBD in the output;
the reviewer agent exists to enforce that.
"""

import os
import sys
from pathlib import Path
from typing import Literal

# Telemetry opt-out must be in the environment before crewai is imported.
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")

from crewai import LLM, Agent, Crew, Process, Task
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Fail fast: no key, no run. LLM() does not validate credentials at
# construction time — without this check the failure surfaces mid-kickoff
# as an opaque provider error.
# ---------------------------------------------------------------------------
if not os.environ.get("ANTHROPIC_API_KEY"):
    sys.exit(
        "ANTHROPIC_API_KEY is not set.\n"
        'PowerShell:  $env:ANTHROPIC_API_KEY = "sk-ant-..."\n'
        "The key is read from the environment only; it is never stored in "
        "this repo (see .env.example and .gitignore)."
    )

HERE = Path(__file__).resolve().parent
# Anchor the cwd to the script directory: design_facts.md is resolved against
# HERE, but CrewAI resolves the relative output_file against the cwd — without
# this, running from another directory silently writes output/ elsewhere.
os.chdir(HERE)

DESIGN_FACTS_PATH = HERE / "design_facts.md"
if not DESIGN_FACTS_PATH.is_file():
    sys.exit(f"Missing {DESIGN_FACTS_PATH} — the crew's GDD-derived design context.")
DESIGN_FACTS = DESIGN_FACTS_PATH.read_text(encoding="utf-8")

OUTPUT_FILE = "output/casualty_archetypes.json"

SCENARIO_BRIEF = """\
POC scenario: one authored active-shooter mass-casualty-incident level,
single player, ~15-20 minutes in-scenario. The trainee starts in the WARM
zone (law enforcement has cleared but not secured the area) with an AI
Rescue Task Force escort; zones follow the TECC/Hartford Hot/Warm/Cold
model, and a shelter-in-place re-escalation event can interrupt treatment
mid-scenario. Casualty pool: 5-15 hand-managed full-fidelity archetypes,
adults only. The injury mix is limited to what the Pulse Physiology Engine
models and the warm-zone verb set treats: external hemorrhage, tension
pneumothorax, open/sucking chest wound, airway obstruction, plus
minor-injury (Green) presentations. Staging height is authored per
casualty: ground level or raised 40-70 cm (litter/gurney/bench/car seat),
with a meaningful share raised. Core flow: voice-driven SALT global sort
-> individual assessment -> MARCH-ordered treatment -> ribbon/tag ->
drag/carry extraction to the Casualty Collection Point.

This run must produce FIVE distinct archetypes that give a trainee a
meaningful SALT spread: at least one expected Red, one Yellow, one Green,
and one presentation that exercises the Black-or-Gray logic. No two
archetypes may share the same primary injury.
"""

# ---------------------------------------------------------------------------
# LLM configuration (native Anthropic provider — crewai[anthropic] extra).
# max_tokens: the Anthropic provider defaults to 4096, which truncates long
# completions at the limit. The validator and formatter must each emit all
# five fully detailed archetypes (trajectories, branch points, logs) in a
# single completion, so the strict LLM gets substantial headroom — a
# truncated completion means invalid JSON and a failed schema parse.
# ---------------------------------------------------------------------------
MODEL = os.environ.get("MODEL", "anthropic/claude-sonnet-4-20250514")

designer_llm = LLM(model=MODEL, temperature=0.6, max_tokens=8192)
strict_llm = LLM(model=MODEL, temperature=0.2, max_tokens=16384)


# ---------------------------------------------------------------------------
# Output schema. output_json on the final task enforces this shape; the
# UE 5.8 scenario layer's acceptance bar is that a new archetype record
# loads with zero gameplay-code changes, so this file is data, not prose.
# ---------------------------------------------------------------------------
class Demographics(BaseModel):
    age_years: int = Field(description="Adults only for the POC")
    sex: str
    height_cm: float
    weight_kg: float


class BaselineVitals(BaseModel):
    """Pre-insult Pulse patient starting state."""

    heart_rate_bpm: float
    respiratory_rate_bpm: float
    systolic_bp_mmhg: float
    diastolic_bp_mmhg: float
    spo2_percent: float
    capillary_refill_s: float


class Injury(BaseModel):
    injury_type: str = Field(
        description="POC injury space only: external hemorrhage, tension "
        "pneumothorax, open/sucking chest wound, airway obstruction, or a "
        "minor injury"
    )
    location: str
    severity: str


class PulseAction(BaseModel):
    """One Pulse condition/insult action instantiating part of the loadout."""

    action: str = Field(description="Pulse action name, e.g. Hemorrhage")
    parameters: str = Field(description="Compartment/severity summary")


class TrajectoryCheckpoint(BaseModel):
    time_s: int = Field(
        description="Candidate offset only — exact untreated decay timings "
        "are TBD pending Pulse trajectory baking"
    )
    state_summary: str = Field(description="Physiology state at this checkpoint")


class BranchPoint(BaseModel):
    """Authored fork where a trainee intervention swaps trajectories."""

    time_s: int
    intervention: str
    treated_outcome: str
    untreated_outcome: str


class Intervention(BaseModel):
    march_tier: str = Field(description="M, R, A, or supplemental")
    verb: str
    pulse_action: str = Field(description="The 1:1 Pulse action this maps to")


class PresentationNote(BaseModel):
    note: str
    physiology_variable: str = Field(
        description="The physiology variable this note traces to — design "
        "pillar: no scripted 'looks dramatic' content"
    )


class StagingHeight(BaseModel):
    placement: Literal["ground", "raised"]
    height_cm: int = Field(description="0 for ground; 40-70 for raised")
    surface: str = Field(description="ground, litter, gurney, bench, or car seat")


class CasualtyArchetype(BaseModel):
    archetype_id: str
    persona_descriptor: str = Field(
        description="A specific person, never a damage model"
    )
    demographics: Demographics
    baseline_vitals: BaselineVitals
    injury_loadout: list[Injury]
    pulse_conditions_actions: list[PulseAction]
    pre_baked_trajectory: list[TrajectoryCheckpoint]
    branch_points: list[BranchPoint]
    expected_initial_triage_category: Literal[
        "Green", "Yellow", "Red", "Gray", "Black"
    ] = Field(description="Must be derivable from the vitals via SALT")
    expected_decay_path: str = Field(
        description="Untreated category transitions; exact timings TBD "
        "pending Pulse baking"
    )
    mobility_behavior_state: Literal["Ambulatory", "Purposeful-Movement", "Still"]
    level_of_consciousness: str
    can_hear: bool = Field(
        description="Voice-command compliance gates on consciousness AND "
        "hearing, not leg function"
    )
    minor_injuries_only: bool
    hemorrhage_controlled_initial: bool
    survivable_with_resources: str = Field(
        description="The resource model is [To be designed] — this field "
        "carries a TBD tag, never a settled true/false"
    )
    staging_height: StagingHeight
    relevant_interventions: list[Intervention]
    presentation_notes: list[PresentationNote]


class CasualtyArchetypeFile(BaseModel):
    schema_version: str = Field(description='Use "0.1.0"')
    game: str = Field(description='Always "Golden Hour"')
    scenario: str = Field(description='Always "poc-active-shooter-mci"')
    archetypes: list[CasualtyArchetype] = Field(
        min_length=5, max_length=5, description="Exactly five archetypes"
    )


# ---------------------------------------------------------------------------
# Agents. Sequential pipeline, no delegation — each role is a distinct gate
# and the handoff artifacts are the contract between them.
# ---------------------------------------------------------------------------
scenario_designer = Agent(
    role="Scenario Designer",
    goal=(
        "Draft distinct, specific casualty archetypes for the Golden Hour "
        "POC active-shooter MCI scenario that give a trainee a meaningful "
        "SALT triage spread."
    ),
    backstory=(
        "An EMS training-scenario author who writes casualties as specific "
        "people caught in a specific incident, never as generic damage "
        "models. Works strictly inside the POC injury space: what the Pulse "
        "Physiology Engine models and the warm-zone verb set treats."
    ),
    llm=designer_llm,
    verbose=True,
    allow_delegation=False,
)

physiology_validator = Agent(
    role="Physiology Validator",
    goal=(
        "Make every archetype clinically coherent: vitals that follow from "
        "the injuries, a SALT category derivable from the vitals, and a "
        "Pulse-expressible trajectory with treated/untreated branch points."
    ),
    backstory=(
        "A critical-care paramedic turned simulation engineer. Treats vitals "
        "as outputs of injuries, not narrative flavor — if the numbers "
        "cannot produce the claimed triage category through the SALT "
        "algorithm, the numbers or the category must change, and the change "
        "gets logged."
    ),
    llm=strict_llm,
    verbose=True,
    allow_delegation=False,
)

gdd_reviewer = Agent(
    role="GDD Consistency Reviewer",
    goal=(
        "Approve only archetypes that conform to the Golden Hour design "
        "facts, with every [To be designed] field explicitly tagged TBD "
        "rather than filled with invented values."
    ),
    backstory=(
        "The design-document gatekeeper for a data-driven project where no "
        "gameplay value may be hardcoded or invented. Reads generated "
        "content against the GDD-derived facts line by line; an invented "
        "value in a TBD field is a defect, not initiative."
    ),
    llm=strict_llm,
    verbose=True,
    allow_delegation=False,
)

data_formatter = Agent(
    role="Data Formatter",
    goal=(
        "Emit the approved archetypes as a single schema-exact JSON record "
        "set consumable by Golden Hour's data-driven scenario layer."
    ),
    backstory=(
        "A tools engineer for the scenario-authoring pipeline. Preserves "
        "upstream content faithfully and produces strictly structured data "
        "— formatting, never re-authoring."
    ),
    llm=strict_llm,
    verbose=True,
    allow_delegation=False,
)

# ---------------------------------------------------------------------------
# Tasks. context=[...] chains each task to the previous task's output;
# DESIGN_FACTS is embedded where the agent needs the GDD constraints.
# ---------------------------------------------------------------------------
design_task = Task(
    description=(
        "Draft casualty archetypes for the Golden Hour POC scenario.\n\n"
        f"SCENARIO BRIEF:\n{SCENARIO_BRIEF}\n\n"
        "DESIGN FACTS (distilled from the game's GDDs — constraints, not "
        f"suggestions):\n{DESIGN_FACTS}\n\n"
        "Draft exactly 5 archetypes. For each, provide:\n"
        "- a working archetype id (slug) and a persona descriptor: a "
        "specific person (name, age, what they were doing when the shooting "
        "started) — never a damage model;\n"
        "- demographics: age, sex, height, weight (adults only);\n"
        "- an injury loadout: type, body location, severity — drawn only "
        "from the POC injury space;\n"
        "- the intended initial SALT triage category with one-sentence "
        "reasoning;\n"
        "- mobility/behavior state (Ambulatory / Purposeful-Movement / "
        "Still), level of consciousness, and whether the casualty can hear;\n"
        "- staging height: ground, or raised 40-70 cm with the surface "
        "named.\n"
        "Cover the SALT spread required by the brief and vary staging "
        "heights across the set."
    ),
    expected_output=(
        "Five archetype drafts in clearly separated sections, each with "
        "persona, demographics, injury loadout, intended triage category "
        "with reasoning, mobility/consciousness/hearing, and staging height."
    ),
    agent=scenario_designer,
)

validate_task = Task(
    description=(
        "Clinically validate the five archetype drafts from the Scenario "
        "Designer and express each one in Pulse Physiology Engine terms.\n\n"
        "DESIGN FACTS (the SALT algorithm and thresholds are in section 5, "
        "the treatment verb set in section 6, your checklist in section "
        f"8):\n{DESIGN_FACTS}\n\n"
        "For each draft:\n"
        "1. Assign physiologically plausible baseline vitals — heart rate, "
        "respiratory rate, systolic/diastolic BP, SpO2, capillary refill — "
        "consistent with the injury loadout. Correct any clinically "
        "implausible value: major uncontrolled hemorrhage must trend toward "
        "tachycardia and poor perfusion, a tension pneumothorax toward "
        "respiratory distress and falling SpO2.\n"
        "2. Verify the intended triage category is DERIVABLE from those "
        "vitals via the section 5 algorithm. If not, change the vitals or "
        "the category and state which you changed and why.\n"
        "3. Express the injuries as Pulse conditions/insult actions (e.g. "
        "Hemorrhage with compartment and severity, TensionPneumothorax, "
        "AirwayObstruction) — one entry per injury.\n"
        "4. Draft the untreated state trajectory: 3-5 time-stamped "
        "checkpoints describing how the physiology evolves with no "
        "intervention. Times are candidates only — exact decay timings are "
        "TBD pending Pulse baking, and must be labeled as such.\n"
        "5. Author treated/untreated branch points: for each relevant "
        "intervention, the decision time, the treated outcome, and the "
        "untreated outcome.\n"
        "6. Keep a validation log: every correction made and every check "
        "that passed.\n"
        "Do not resolve fields the design facts mark TBD."
    ),
    expected_output=(
        "The five archetypes, each with baseline vitals, Pulse "
        "conditions/actions, an untreated trajectory of time-stamped "
        "checkpoints, and branch points per intervention — followed by a "
        "validation log listing corrections and passed checks."
    ),
    agent=physiology_validator,
    context=[design_task],
)

review_task = Task(
    description=(
        "Review the validated archetypes against the design facts. You are "
        "the last gate before formatting; anything you miss ships to the "
        "game.\n\n"
        f"DESIGN FACTS:\n{DESIGN_FACTS}\n\n"
        "Check every archetype against:\n"
        "- the triage thresholds: RR > 30 breaths/min respiratory-distress "
        "trigger, capillary refill > 2.0 s / absent radial pulse poor "
        "perfusion, and the section 5 algorithm;\n"
        "- the staging-height rule: ground or raised 40-70 cm, with a "
        "meaningful share of the set raised;\n"
        "- POC scenario fit: adults only, POC injury space only, "
        "interventions drawn only from the section 6 warm-zone verb set "
        "with 1:1 Pulse mappings;\n"
        "- severity mix: the five archetypes together must span the SALT "
        "spread required by the scenario;\n"
        "- required fields: every field in section 4 present for every "
        "archetype;\n"
        "- section 7 TBDs: survivable_with_resources and exact decay "
        "timings must be explicitly tagged TBD — flag and fix any record "
        "that treats them as settled;\n"
        "- presentation notes, if any, each cite the physiology variable "
        "they trace to.\n"
        "Fix what the design facts alone let you fix; record everything in "
        "a findings list (finding, archetype, resolution)."
    ),
    expected_output=(
        "The five approved archetypes — complete, corrected, TBD fields "
        "explicitly tagged — followed by a findings list giving each "
        "finding's archetype and resolution."
    ),
    agent=gdd_reviewer,
    context=[validate_task],
)

format_task = Task(
    description=(
        "Convert the approved archetypes into the final machine-readable "
        "record set for Golden Hour's data-driven scenario layer. Emit data "
        "matching the enforced schema — no commentary.\n\n"
        "Field semantics:\n"
        "- archetype_id: unique slug; persona_descriptor: the "
        "specific-person description.\n"
        "- demographics and baseline_vitals: numeric values exactly as "
        "approved by the reviewer.\n"
        "- injury_loadout: one entry per injury with type, location, "
        "severity.\n"
        "- pulse_conditions_actions: one entry per Pulse insult action with "
        "its parameter summary.\n"
        "- pre_baked_trajectory: the untreated checkpoints; times remain "
        "candidates (exact timings TBD pending Pulse baking).\n"
        "- branch_points: decision time, intervention, treated and "
        "untreated outcomes.\n"
        "- expected_initial_triage_category: one of Green, Yellow, Red, "
        "Gray, Black — exactly as the reviewer approved.\n"
        "- expected_decay_path: untreated category transitions, noting "
        "that exact timings are TBD.\n"
        "- survivable_with_resources: copy the reviewer's TBD tag verbatim "
        "— the resource model is [To be designed]; never emit a settled "
        "true/false.\n"
        "- staging_height: placement ground or raised, height_cm (0 for "
        "ground, 40-70 for raised), and the surface.\n"
        "- relevant_interventions: MARCH tier, verb, and the 1:1 Pulse "
        "action.\n"
        "- presentation_notes: each entry names the physiology variable it "
        "traces to.\n"
        "Preserve the reviewer's content faithfully. Formatting, not "
        "re-authoring."
    ),
    expected_output=(
        "A single JSON object with schema_version, game, scenario, and an "
        "archetypes array of five complete casualty archetype records."
    ),
    agent=data_formatter,
    context=[review_task],
    output_json=CasualtyArchetypeFile,  # the class, not an instance
    output_file=OUTPUT_FILE,
    create_directory=True,
)

crew = Crew(
    agents=[scenario_designer, physiology_validator, gdd_reviewer, data_formatter],
    tasks=[design_task, validate_task, review_task, format_task],
    process=Process.sequential,
    verbose=True,
)

if __name__ == "__main__":
    result = crew.kickoff()
    # json_dict is populated only when the final task's output_json conversion
    # succeeded; on a flaky run CrewAI falls back to raw text, and indexing
    # into it would crash after the pipeline already finished.
    data = result.json_dict
    if not data:
        sys.exit(
            "Structured output conversion failed — the crew ran, but the "
            f"final task's output was not schema-valid JSON. Inspect "
            f"{Path(OUTPUT_FILE).resolve()} for the raw output."
        )
    print(f"\nWrote {len(data['archetypes'])} casualty archetypes to {OUTPUT_FILE}:")
    for archetype in data["archetypes"]:
        print(
            f"  {archetype['archetype_id']}: "
            f"{archetype['expected_initial_triage_category']}"
        )
