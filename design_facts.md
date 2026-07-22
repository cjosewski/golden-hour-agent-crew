# Golden Hour — Design Facts for Casualty Archetype Generation

Distilled design context for the agent crew (Scenario Designer -> Physiology
Validator -> GDD Consistency Reviewer -> Data Formatter) that generates
casualty archetype data records. Facts are distilled from the game's design
documents. Where the design says "[To be designed]", the fact is marked
**TBD** below — generated records must carry those fields explicitly tagged
`TBD`, never invented values.

## 1. Game Summary

- **Golden Hour** is a single-player VR serious game: a mass-casualty
  incident (MCI) triage trainer for EMS/paramedic trainees.
- Unreal Engine 5.8, PC VR (OpenXR), Blueprint-only codebase.
- Every casualty is backed by the open-source **Pulse Physiology Engine**
  (whole-body human physiology simulation).
- Core loop: voice-driven SALT global sort -> individual assessment ->
  MARCH-ordered life-threat treatment -> triage ribbon/tag -> extraction to
  the Casualty Collection Point (CCP), under a dynamic threat state.

## 2. Design Pillars That Constrain Casualty Data

1. **Clinical truth under pressure** — if drama conflicts with what the
   physiology simulation would produce, the physiology wins.
2. **The face is a vital sign** — every visible expression (pain,
   consciousness, respiratory distress, pallor) must trace to a physiology
   variable. No scripted "looks dramatic" content ships.
3. **Doctrine, not heroics** — trainee actions are bounded by real warm-zone
   scope of practice; out-of-scope actions are scored violations, not blocks.
4. **Safe to fail** — failure routes to debrief insight, never punishment.
5. **The scene listens** — a casualty's compliance with a spoken command must
   trace to their physiological state (consciousness, hearing, mobility).
   An unconscious or deaf casualty never complies just because their legs work.

## 3. POC Demo Scenario

- One authored active-shooter MCI level, single player, ~15-20 min in-scenario.
- Zones per TECC doctrine: **Hot / Warm / Cold**. Scenario starts in the
  **Warm zone** (cleared, not secure) with an AI Rescue Task Force escort.
- A **re-escalation event** (shelter-in-place order) can interrupt treatment
  mid-scenario; its timing is a scenario tuning knob (TBD).
- **5-15 casualty archetypes**, adults only (pediatric is a later milestone).
- Injury space: external hemorrhage, tension pneumothorax, open/sucking chest
  wound, airway obstruction, plus minor-injury (Green) presentations.
- **Staging height** is authored per casualty: ground-level or raised
  (40-70 cm — litter/gurney/bench/car seat). A meaningful share are raised.
- Scenario end: time limit, all reachable casualties extracted, or facilitator
  stop. Unreached casualties are a valid, scored outcome.

## 4. Casualty Archetype Data Shape

An archetype is three linked pieces:

1. **Injury loadout** — typed, located, severity-rated injuries.
2. **Pulse patient file + conditions** — demographics, baseline vitals, and
   the Pulse insult actions that instantiate the injuries.
3. **Pre-baked state trajectory with treated/untreated branch points** —
   serialized physiology checkpoints over time; the untreated path is the
   baseline, and authored branch points fork the trajectory when a relevant
   intervention is applied.

Per-record fields: archetype id; persona descriptor (a specific person, never
a damage model); demographics; baseline vitals; injury loadout; Pulse
conditions/actions; baked trajectory; branch points; expected initial triage
category (must be derivable from the vitals — see §5); expected untreated
decay path; mobility/behavior state (Ambulatory / Purposeful-Movement /
Still); consciousness + hearing capability flags; minor_injuries_only;
initial hemorrhage_controlled; survivable_with_resources (**TBD** — see §7);
staging height; relevant interventions with their 1:1 Pulse action mappings;
optional presentation notes (each must cite its physiology variable).

Scenario-level data (separate from archetypes): casualty count/mix, injury
severity distribution, environmental stressor parameters (ambient audio
intensity, time-to-re-escalation), zone timers.

## 5. Triage Model (SALT — what the validator enforces)

Categories: **Green (Minimal), Yellow (Delayed), Red (Immediate),
Gray (Expectant), Black (Dead)**. START is a later config option, not POC.

**Global sort** (voice, once per cluster): walk -> assessed third; wave /
purposeful movement -> assessed second; still or obvious life threat ->
assessed first. Produces an assessment queue, not a category.

**Individual assessment algorithm**:
1. Lifesaving interventions may precede categorization (hemorrhage control,
   airway opening, needle decompression).
2. Not breathing after one airway reposition -> **Black**. Stop.
3. If breathing, evaluate four booleans: obeys commands / purposeful
   movement; peripheral pulse present; NOT in respiratory distress; major
   hemorrhage controlled.
4. All four true -> minor injuries only ? **Green** : **Yellow**.
5. Any false -> survivable_with_resources ? **Red** : **Gray**.

**Thresholds**: RR > 30 breaths/min = respiratory-distress trigger (safe
range 25-35; a START-derived quantitative stand-in for SALT's qualitative
question, pending clinical confirmation). Capillary refill > 2.0 s or absent
radial pulse = poor perfusion (safe range 1.5-3.0 s).

**Dynamic re-triage**: ground truth recomputes continuously from live
physiology; a Yellow casualty can decay to Red unattended, with no alert to
the trainee. The trainee's call is scored against ground truth at the moment
of tagging; the latest call before extraction is scored, all calls are logged.

**Benchmarks**: under-triage <5%, over-triage <50% (published trauma-committee
benchmarks, pending adoption as the pass bar); 30-60 s per patient;
tourniquet applied ≤120 s.

## 6. Treatment Verb Set (warm-zone, exhaustive for POC)

MARCH-tiered, each mapping 1:1 to a Pulse action:
- **M (Massive hemorrhage)**: tourniquet; wound packing + pressure dressing.
- **R (Respiration)**: chest seal (vented preferred); needle decompression.
- **A (Airway)**: NPA/OPA adjuncts; recovery position (unconscious casualties).
- Plus: supplemental oxygen; drag/carry extraction to the CCP.
M and R tiers are never blurred under one label. IV fluids, spinal
immobilization, and full workups are out of scope (cold-zone care).

## 7. Explicit TBDs — leave tagged, never invent

- `survivable_with_resources` resource model (Red-vs-Gray split) — no numbers
  exist; requires clinical-SME design. Records must tag it TBD.
- LOD promotion/demotion triggers, distances, and live-engine budget.
- Re-triage recomputation cadence (likely tied to the ~20 ms Pulse tick).
- Mobility/behavior-state derivation rules from physiology.
- Per-intervention success windows other than the tourniquet's 120 s.
- Exact untreated decay timings (pending trajectory baking in Pulse).
- Time-to-re-escalation and the per-zone permitted-action matrix.

## 8. Validator Checklist

1. Expected triage category is derivable from the record's vitals via the §5
   algorithm — never asserted against them.
2. Vitals are physiologically coherent with the injury loadout (e.g., major
   uncontrolled hemorrhage trends toward tachycardia, poor perfusion).
3. Mobility state is consistent with consciousness (unconscious => Still) and
   voice compliance gates on consciousness + hearing (§2, Pillar 5).
4. Every injury maps to a Pulse-modelable insult; every listed intervention
   maps to a real Pulse action in the §6 verb set.
5. Branch points reference interventions valid for the injury loadout.
6. All §7 TBD fields are present and explicitly tagged, not filled in.
7. Adults only; no CBRN content (ballistic scenario only); gore described at
   the minimum fidelity needed for clinical recognition.
