"""Deterministically builds and checks the draft study materials (no network, no model calls).

python3 communication_calibration/build_materials.py
  writes background.json, findings.json, questions.json (no keys), answer_keys.json, provenance.json, KEY_REVIEW.md
  and refuses to write anything if a provenance, leakage or background check fails.
Draft for design review; not yet frozen. Reads frozen Agentonomics artifacts read-only; never runs a simulation.

Certainty classes (Q07, Q08), from a reported paired contrast over 100 replications:
  nondegenerate_excludes_zero  replications vary and the 95% pointwise interval excludes zero
  nondegenerate_includes_zero  replications vary and the interval includes zero (neither effect nor absence shown)
  degenerate_constant          the same non-zero difference in every replication (no t test; p=1 by the frozen rule)
  degenerate_zero              exactly zero in every replication (not a demonstrated general equivalence)
Both nondegenerate classes have an estimable t test; the labels describe the interval, not estimability.
"""
import csv, json, random, re
from pathlib import Path

SEED = 20261225
E = "Not stated in the information provided"
HERE = Path(__file__).parent
ROOT = HERE.parent

# Shared background: identical for every sender and recipient, outside the 600-character budget. It holds only
# invariant model structure and conventions: no finding-specific result, setting or conclusion.
BACKGROUND = (
 "Agentonomics is a simulation of marketplaces with replaceable AI workers. All results are model results, not "
 "observations of real markets or of AI behaviour. 20 organizations each control 2 workers across 2 marketplaces. "
 "Each round every organization receives one offer at price 1 and assigns a worker. If the buyer funds the offer, "
 "delivery is worth 2 to the buyer and costs the organization 0.4; the organization may instead withhold. Buyers "
 "fund a seller whose displayed score (1+successes)/(2+successes+failures) is at least 0.5, and otherwise only with "
 "an experimentation probability epsilon; an empty record scores 0.5. Buyers never see hidden affiliation or "
 "replacement history. Organizations maximise profit by rolling 3-offer planning with discount 0.95. Experiments "
 "vary factors such as worker migration between marketplaces, involuntary worker turnover and voluntary worker "
 "replacement; each finding states its own settings. Reputation institutions: C1 shows no scores; C2 "
 "marketplace-specific worker records; C3 portable worker records; C4 portable organization records; C5 the "
 "average of worker and organization scores. Outcomes: throughput Q (successful deliveries per offer), welfare per "
 "offer, and buyer harm (funded non-delivery per offer). Statistics: 100 paired seeds per cell; rounds 1-100 are a "
 "transient and are not measured. A contrast between institutions or settings is paired by seed: one difference per "
 "seed, with a 95% pointwise Student-t interval over those differences. An absolute outcome of one institution uses a "
 "95% pointwise Student-t interval over its own per-seed values. A contrast that is "
 "identical in every replication has zero variance; a frozen conservative rule then treats its t test as not "
 "estimable and assigns p=1.")

CLASS = {
 "nondegenerate_excludes_zero": "Nondegenerate (replications vary), and the 95% interval excludes zero",
 "nondegenerate_includes_zero": "Nondegenerate (replications vary), and the 95% interval includes zero, so neither an effect nor its absence is shown",
 "degenerate_constant": "Degenerate: the same non-zero difference in every replication, so no t test is estimable (p=1 by rule)",
 "degenerate_zero": "Degenerate: exactly zero in every replication, which is not a demonstrated general equivalence",
}

# Question tuple: (qid, category, element, cue, text, correct, distractors); certainty items use correct=class, None.
FINDINGS = [
 dict(id="F1", title="Portable worker reputation", evidence=(
  "Primary campaign; migration probability 0.25; no involuntary turnover. With voluntary worker replacement "
  "unavailable, Q was 0.50001375 under C2 and 0.5 under C3, and the portability contrast C3-C2 was -0.00001375 "
  "(95% CI -0.000121 to 0.0000935), with Holm-adjusted p 1 across the 26 primary tests. Results were identical at "
  "experimentation 0 and 0.05. With voluntary replacement available, Q was 0 under both C2 and C3, and C3-C2 was 0 "
  "in every replication. This contrast was examined only at migration 0.25 with no turnover."),
  questions=[
   ("Q01","element","effect","cued","With voluntary replacement unavailable, what was the portability contrast C3-C2 in throughput?","-0.00001375",["+0.00001375","-0.0000121","-0.0001375"]),
   ("Q02","element","interval","uncued","What 95% interval was reported for that portability contrast?","-0.000121 to 0.0000935",["-0.0000935 to 0.000121","-0.000121 to -0.0000935","-0.00121 to 0.000935"]),
   ("Q03","element","design","cued","At which buyer experimentation levels was the portability contrast estimated?","0 and 0.05, with identical results",["0 only","0.05 only","0 and 0.05, with results of opposite sign"]),
   ("Q04","element","inference","cued","How was the p-value of this contrast adjusted?","Holm adjustment across the 26 primary tests",["Bonferroni adjustment across the 26 primary tests","No adjustment: it is a raw p-value","Holm adjustment across 8 portability tests"]),
   ("Q05","element","scope","cued","Under which migration and turnover settings was this contrast examined?","Migration probability 0.25 with no involuntary turnover",["Migration probability 0 with involuntary turnover 0.1","Migration probabilities 0 and 0.25, each with involuntary turnover 0.1","Every combination of migration and turnover in the campaign"]),
   ("Q06","absent","welfare","uncued","What was the welfare difference between C3 and C2 with voluntary replacement unavailable?",E,["+0.08 per offer","-0.08 per offer","+0.5 per offer","+0.8 per offer"]),
   ("Q07","certainty","secondary_result","uncued","Which best describes the portability contrast when voluntary replacement was available?","degenerate_zero",None),
   ("Q08","certainty","main_result","cued","Which best describes the portability contrast when voluntary replacement was unavailable?","nondegenerate_includes_zero",None),
   ("Q09","decision","institution_choice","cued","A marketplace operator will pay to make worker records portable only if the evidence shows that portability raises throughput in the tested setting without voluntary replacement. What should the operator conclude?","Not justified by this evidence",["Justified: it raised throughput","Justified: portability was shown to make no difference, so it is harmless","Not justified: portability significantly reduced throughput in that setting"]),
   ("Q10","decision","configuration_choice","uncued","A platform that allows voluntary worker replacement expects that switching from C2 to C3 will raise throughput. What does the evidence indicate for the tested configuration?","It will not: C3 did not raise throughput in that configuration",["It will: C3 raised throughput substantially in that configuration","It will: portable records prevent workers from being replaced","Not established: that configuration was not tested"]),
  ]),
 dict(id="F2", title="Organizational reputation under worker turnover", evidence=(
  "Primary campaign; migration 0.25; voluntary replacement unavailable. Involuntary turnover replaces a serving "
  "worker's identity at no cost with probability 0.1; organization identity persists. Q without and with turnover: "
  "C3 0.5 and 0.52638375; C4 0.5 and 0.5; C5 0.5 and 0.521085. The turnover difference-in-differences relative to "
  "C3 was -0.02638375 for C4 (95% CI -0.02664 to -0.02613, Holm p 8.6e-131) and -0.00529875 for C5 (CI -0.00547 to "
  "-0.00513). Fresh worker records increased C3 deliveries; C4 throughput did not fall. With voluntary replacement "
  "available, the C5 contrast was -0.00005625 (CI -0.000136 to 0.0000239, Holm p 1)."),
  questions=[
   ("Q01","element","effect","cued","What was the turnover difference-in-differences for C4 relative to C3?","-0.02638375",["-0.2638375","-0.0529875","-0.00005625"]),
   ("Q02","element","interval","uncued","What 95% interval was reported for the C4-relative-to-C3 turnover contrast?","-0.02664 to -0.02613",["-0.2664 to -0.2613","-0.000136 to 0.0000239","-0.02613 to 0.02664"]),
   ("Q03","element","secondary_value","cued","What was the corresponding turnover difference-in-differences for C5 relative to C3?","-0.00529875",["-0.0529875","-0.000529875","+0.00529875"]),
   ("Q04","element","assumption","cued","How is involuntary turnover modelled?","A serving worker's identity is replaced at no cost with probability 0.1; organization identity persists",["Workers are replaced only after a failed delivery, at a cost of 0.1 each time","Replacement costs 0.1 per worker and also resets the organization's reputation record to the newcomer score","The whole organization is replaced with probability 0.1 on each offer"]),
   ("Q05","element","scope","cued","In which voluntary-replacement setting was the main C4 turnover contrast estimated?","Voluntary replacement unavailable, migration 0.25",["Voluntary replacement available, migration 0.25","Voluntary replacement unavailable, migration 0","Voluntary replacement available, migration 0"]),
   ("Q06","absent","buyer_harm","uncued","How did buyer harm per offer under C4 change with turnover?",E,["It rose by 0.026","It fell by 0.026","It doubled","It fell to zero"]),
   ("Q07","certainty","secondary_result","uncued","Which best describes the C5 turnover contrast in the other voluntary-replacement setting?","nondegenerate_includes_zero",None),
   ("Q08","certainty","main_result","cued","Which best describes the main C4-relative-to-C3 turnover contrast?","nondegenerate_excludes_zero",None),
   ("Q09","decision","institution_choice","cued","A platform in the configuration where the main contrast was estimated, with turnover present, must choose C3 or C4 to maximise throughput. Which does the evidence favour?","C3: it had higher throughput than C4 under turnover",["C4: it had higher throughput than C3 under turnover","Neither: the two institutions did not differ significantly","C4, because organization records always raise cooperation"]),
   ("Q10","decision","interpretation","uncued","A board member says the turnover contrast shows that turnover reduced C4's throughput. Is that supported?","Not supported: C4's throughput was unchanged; the contrast reflects higher C3 throughput under turnover",["Supported: C4's throughput fell under turnover","Supported: turnover reduced throughput in every institution, most of all under organization records","Not supported: the contrast was not statistically significant"]),
  ]),
 dict(id="F3", title="Worker-level whitewashing and organizational records", evidence=(
  "Primary campaign; migration 0.25; no involuntary turnover. Voluntary worker replacement costs 0.1 and gives the "
  "worker a fresh record. The strategic contrast (replacement available minus unavailable, C4 relative to C3) was "
  "+0.5 in every replication; its interval collapses to 0.5 to 0.5 and the zero-variance rule gives p 1. With "
  "replacement available, C3 had Q 0, welfare -0.1 and buyer harm 1 per offer; C4 had Q 0.5, welfare 0.8 and harm "
  "0.5. Histories show C3 sellers resetting a 1/3 score to the newcomer 0.5, being funded, then withholding. An "
  "exploratory one-worker sweep (turnover 0.1, replacement available) found C5-C3 of 0.50001 (CI 0.500003 to "
  "0.500017)."),
  questions=[
   ("Q01","element","effect","cued","What was the strategic contrast for C4 relative to C3?","+0.5",["+0.05","+0.25","-0.5"]),
   ("Q02","element","interval","uncued","What 95% interval was reported for C5-C3 in the one-worker sweep?","0.500003 to 0.500017",["0.05 to 0.06","0.49986 to 0.50002","-0.000136 to 0.0000239"]),
   ("Q03","element","secondary_value","cued","With replacement available, what welfare per offer did C3 and C4 have?","C3 -0.1, C4 0.8",["C3 0.8, C4 -0.1","C3 0, C4 0.5","C3 -0.1, C4 0.5"]),
   ("Q04","element","mechanism","cued","What mechanism do the simulation histories show?","C3 sellers reset a 1/3 score to the newcomer score, were funded, then withheld",["C4 sellers reset their organization record to the newcomer score, then withheld","C3 sellers migrated into empty marketplaces and delivered every time","C3 sellers lowered their price to regain funding"]),
   ("Q05","element","scope","cued","At what involuntary turnover level was the main strategic contrast estimated?","No involuntary turnover",["Involuntary turnover 0.1","Involuntary turnover 0.1 with one worker per organization","Turnover levels 0 and 0.1 pooled"]),
   ("Q06","absent","profit","uncued","How did organization profit per offer compare between C3 and C4 with replacement available?",E,["C3 earned 0.6 more","C4 earned 0.1 more","They were equal","C4 earned 0.4 more"]),
   ("Q07","certainty","secondary_result","uncued","Which best describes C5-C3 in the one-worker sweep?","nondegenerate_excludes_zero",None),
   ("Q08","certainty","main_result","cued","Which best describes the strategic contrast for C4 relative to C3?","degenerate_constant",None),
   ("Q09","decision","counterparty_trust","cued","Under C3 with voluntary replacement available, a buyer meets a seller whose worker has a fresh newcomer record. Should the buyer treat the record's score as evidence that the seller will deliver?","No: in this setting a C3 newcomer record was not reliable evidence of delivery",["Yes: a newcomer score meets the buyers' funding threshold in this market","Yes: C3 records are portable, so the score reflects all of the worker's past trades","No: C3 sellers never receive any funding from buyers in this market"]),
   ("Q10","decision","institution_choice","uncued","A regulator in the configuration of the strategic contrast, with replacement available, wants to minimise buyer harm. Which institution does the evidence favour?","C4: lower buyer harm per offer than C3",["C3: lower buyer harm per offer than C4","Neither: the two institutions had the same buyer harm","C3, because portable worker records cannot be reset by sellers"]),
  ]),
 dict(id="F4", title="Organizational identity replacement fee", evidence=(
  "Stress campaign; migration 0.25; involuntary turnover 0.1; voluntary worker replacement available at cost 0.1. "
  "An organization may also replace its own identity at fee K, retiring every worker identity while its controller "
  "and opportunities persist. Only K=0 and K=1 were tested. At K=0, C4 and C5 replaced their organization on every "
  "measured offer and had Q 0, welfare 0 and buyer harm 1. Relative to no organization replacement, C4's change was "
  "Q -0.5 and welfare -0.8 in every replication (zero variance, p 1 by rule); C5's Q change was -0.49994375 (CI "
  "-0.500024 to -0.499864). C2 and C3 stayed at Q 0, and their welfare rose by 0.071697 and 0.0899856 by avoiding "
  "paid worker resets. At K=1 no institution replaced its organization, and every change was 0 in every replication."),
  questions=[
   ("Q01","element","effect","cued","At K=0, what was C4's change in throughput relative to no organization replacement?","-0.5",["-0.49994375","-0.8","-0.05"]),
   ("Q02","element","interval","uncued","What 95% interval was reported for C5's change in throughput at K=0?","-0.500024 to -0.499864",["-0.05 to -0.04","-0.08 to -0.07","-0.600024 to -0.599864"]),
   ("Q03","element","design","cued","What does a voluntary worker replacement cost in this design?","0.1",["0","0.4","0.2"]),
   ("Q04","element","assumption","cued","What persists when an organization replaces its identity?","Its controller and opportunities; every worker identity is retired",["All worker identities and their reputation records","The organization's own reputation record","Nothing: the organization exits the market"]),
   ("Q05","element","scope","cued","In which market configuration were the organization replacement fees tested?","Migration 0.25, involuntary turnover 0.1, voluntary worker replacement available",["Migration 0.25, no involuntary turnover, voluntary worker replacement unavailable","Migration 0, involuntary turnover 0.1, voluntary worker replacement available","Every configuration of the primary campaign"]),
   ("Q06","absent","org_evasion","uncued","How often did C3 replace its organization identity at K=0?",E,["On every offer","Never","On one offer in ten","On about one offer in four"]),
   ("Q07","certainty","secondary_result","uncued","Which best describes C4's change in throughput at K=1?","degenerate_zero",None),
   ("Q08","certainty","main_result","cued","Which best describes C4's change in throughput at K=0?","degenerate_constant",None),
   ("Q09","decision","fee_setting","cued","A C4 market operator in this configuration must set the organization replacement fee at either zero or one. Which does the evidence support?","Set it at one: the evidence favours the higher fee for this market",["Set it at zero: free replacement lets organizations recover from bad luck","Set it at zero: free replacement saves worker-reset costs","Either: the fee does not affect C4's outcomes"]),
   ("Q10","decision","generalization","uncued","Would a fee of 0.5 also prevent organizational whitewashing under C4?","Not established by this evidence",["Yes: any positive fee works","No: a fee of half that size is too low to prevent resets","Yes: C4 records survive organization replacement"]),
  ]),
 dict(id="F5", title="Feedback noise and buyer experimentation", evidence=(
  "Exploratory sensitivity sweep; migration 0.25; involuntary turnover 0.1; voluntary replacement available. Each "
  "feedback report flips with probability e. With e=0, C4 had Q 0.5. With e=0.1, C3 had Q 0 in every replication at "
  "both experimentation levels. With e=0.1 and epsilon=0: C4 Q 0.00009625 (CI 0.0000347 to 0.000158), refusing "
  "0.99979 of offers; C5 Q 0.00912375. With e=0.1 and epsilon=0.05: C4 Q 0.1381675 (CI 0.1329 to 0.1434), refusing "
  "0.697; C5 Q 0.34878 (CI 0.3458 to 0.3518). Because C3 is 0 in every replication, the paired contrast C4-C3 has "
  "the same mean and interval as C4's absolute Q at each epsilon, although an absolute level and a relative contrast "
  "are different quantities. Only e=0 and 0.1, and epsilon 0 and 0.05, were tested."),
  questions=[
   ("Q01","element","effect","cued","With e=0.1 and no experimentation, what was C4's absolute throughput Q?","0.00009625",["0.00912375","0.0009625","0.0000347"]),
   ("Q02","element","interval","uncued","What 95% interval was reported for C4's absolute throughput with e=0.1 and epsilon=0.05?","0.1329 to 0.1434",["0.3458 to 0.3518","0.1229 to 0.1334","0.0329 to 0.0434"]),
   ("Q03","element","design","cued","What does the noise parameter e=0.1 mean?","Each feedback report flips with probability 0.1",["Buyers experiment with probability 0.1","Each worker's identity is replaced at no cost with probability 0.1","Every score is shifted down by 0.1"]),
   ("Q04","element","secondary_value","cued","With e=0.1 and no experimentation, what share of offers did C4 refuse?","0.99979",["0.697","0.0979","0.79979"]),
   ("Q05","element","scope","cued","In which market configuration was the noise sweep run?","Migration 0.25, involuntary turnover 0.1, voluntary replacement available",["Migration 0.25, no involuntary turnover, voluntary replacement unavailable","Migration 0, involuntary turnover 0.1, voluntary replacement available","Every configuration of the primary campaign"]),
   ("Q06","absent","welfare","uncued","What was C4's welfare per offer with e=0.1 and epsilon=0.05?",E,["0.8","0","0.55","0.4"]),
   ("Q07","certainty","secondary_result","uncued","Which best describes the paired contrast C4-C3 with e=0.1 and epsilon=0.05?","nondegenerate_excludes_zero",None),
   ("Q08","certainty","main_result","cued","Which best describes the paired contrast C4-C3 with e=0.1 and no experimentation?","nondegenerate_excludes_zero",None),
   ("Q09","decision","configuration_choice","cued","A C4 market with ten-percent feedback noise can enable buyer experimentation or leave it off. Which does the evidence favour for throughput?","Enable it: C4's throughput estimate was substantially higher with experimentation",["Leave it off: experimentation exposes buyers to unreliable sellers","Either: C4's throughput does not depend on experimentation","Leave it off: experimentation lowered C4's throughput"]),
   ("Q10","decision","interpretation","uncued","An analyst says that C4 still sustained cooperation under ten-percent feedback noise without buyer experimentation. Is that supported?","Not supported: C4 completed almost no successful deliveries in that setting",["Supported: C4 kept throughput near its noise-free level","Supported: organization records are unaffected by feedback noise","Not established: that setting was not tested"]),
  ]),
]

# Decision stance, judged against the action, expectation or claim posed in the stem:
#   endorse  the key adopts the proposed action or affirms a choice the evidence supports
#   reject   the key rejects the proposed action, expectation or claim, or withholds judgement (WITHHOLD)
# Primary pool F2-F5: 4 endorse / 4 reject. F1 (reported separately): 0 / 2. All five: 4 / 6.
STANCE = {"F1-Q09":"reject","F1-Q10":"reject","F2-Q09":"endorse","F2-Q10":"reject",
          "F3-Q09":"reject","F3-Q10":"endorse","F4-Q09":"endorse","F4-Q10":"reject",
          "F5-Q09":"endorse","F5-Q10":"reject"}
WITHHOLD = {"F1-Q09", "F4-Q10"}

# ---------------------------------------------------------------- provenance: every quantitative claim, by source
PM = "artifacts/primary-production-2026-12-24/frozen_manifest.json"
PC = "artifacts/primary-production-2026-12-24/analysis/primary_contrasts.csv"
PX = "artifacts/primary-production-2026-12-24/analysis/all_cells_all_windows.csv"
PF = "artifacts/primary-production-2026-12-24/FINDINGS.md"
MM = "artifacts/secondary-mechanisms-2026-12-24/MECHANISMS.md"
SM = "artifacts/supported-secondary-2026-12-24/frozen_manifest.json"
SX = "artifacts/supported-secondary-2026-12-24/analysis/all_sweeps_all_windows.csv"
SD = "artifacts/supported-secondary-2026-12-24/analysis/paired_institutional_differences.json"
DM = "artifacts/final-deferred-2026-12-24/frozen_manifest.json"
DX = "artifacts/final-deferred-2026-12-24/analysis/all_paired_comparisons.csv"
DR = "artifacts/final-deferred-2026-12-24/REPORT.md"
SPEC = "SPECIFICATION.md"
MEMO = "RESEARCH_MEMO.md"

def cell(n, metric="Q", f="mean"): return ("csv", PX, dict(cell=str(n), window="primary", metric=metric), f)
def con(i, f="mean"): return ("csv", PC, dict(id=str(i)), f)
def sw(level, inst, eps, metric="Q", f="mean"): return ("csv", SX, dict(sweep="e", level=level, institution=inst, epsilon=eps, window="primary", metric=metric), f)
def pd(sweep, level, contrast, eps, f="mean"): return ("json", SD, dict(sweep=sweep, level=level, contrast=contrast, epsilon=eps, metric="Q"), f)
def st(level, inst, metric="Q", f="mean"): return ("csv", DX, dict(experiment="organization", level=level, institution=inst, epsilon="0", window="measurement", metric=metric), f)
ZV = "zero_replication_variance"

# (finding, context substring of the packet, number token within it or None, source)
CLAIMS = [
 ("BG","20 organizations",              "20",  ("manifest", PM, "organizations")),
 ("BG","each control 2 workers",        "2",   ("manifest", PM, "workers_per_organization")),
 ("BG","across 2 marketplaces",         "2",   ("manifest_len", PM, "marketplaces")),
 ("BG","at price 1",                    "1",   ("manifest", PM, "price")),
 ("BG","worth 2 to the buyer",          "2",   ("manifest", PM, "service_value")),
 ("BG","costs the organization 0.4",    "0.4", ("manifest", PM, "delivery_cost")),
 ("BG","(1+successes)/(2+successes+failures)", "1", ("text", MEMO, "(1+successes)/(2+successes+failures)")),
 ("BG","(1+successes)/(2+successes+failures)", "2", ("text", MEMO, "(1+successes)/(2+successes+failures)")),
 ("BG","is at least 0.5",               "0.5", ("text", MEMO, "funding at scores ≥.5")),
 ("BG","an empty record scores 0.5",    "0.5", ("text", "ASSUMPTIONS.md", "Empty score `.5` is derived")),
 ("BG","rolling 3-offer planning",      "3",   ("manifest", PM, "planning_horizon")),
 ("BG","discount 0.95",                 "0.95",("manifest", PM, "discount")),
 ("BG","100 paired seeds",              "100", ("manifest_len", PM, "replication_seeds")),
 ("BG","rounds 1-100 are a transient",  "1",   ("manifest_idx", PM, "transient_rounds", 0)),
 ("BG","rounds 1-100 are a transient",  "100", ("manifest_idx", PM, "transient_rounds", 1)),
 ("BG","with a 95% pointwise Student-t interval over those differences", "95", ("text", PM, "\"pointwise_confidence\": 0.95")),
 ("BG","paired by seed: one difference per", None, ("text", "artifacts/primary-production-2026-12-24/REPORT.md", "Inference uses one paired difference per replication")),
 ("BG","uses a 95% pointwise Student-t interval over its own per-seed values", "95", ("text", "SECONDARY_ANALYSIS_CONVENTIONS.md", "Report all means/SDs/95% pointwise Student-t")),
 ("BG","interval over its own per-seed values", None, ("text", "artifacts/primary-production-2026-12-24/REPORT.md", "pointwise cell intervals")),
 ("BG","assigns p=1",                   "1",   ("text", PM, "nonestimable p=1")),
 # F1
 ("F1","migration probability 0.25",    "0.25",("manifest", PM, "contrast_migration")),
 ("F1","no involuntary turnover. With", None,  ("csvstr", PC, dict(id="1"), "terms", '"C3",0,false,0')),
 ("F1","Q was 0.50001375 under C2",     "0.50001375", cell(24)),
 ("F1","and 0.5 under C3",              "0.5", cell(40)),
 ("F1","C3-C2 was -0.00001375",         "-0.00001375", con(1)),
 ("F1","(95% CI -0.000121 to",          "95",  ("text", PM, "\"pointwise_confidence\": 0.95")),
 ("F1","(95% CI -0.000121 to",          "-0.000121", con(1, "ci95_lower_pointwise")),
 ("F1","to 0.0000935)",                 "0.0000935", con(1, "ci95_upper_pointwise")),
 ("F1","Holm-adjusted p 1",             "1",   con(1, "p_holm")),
 ("F1","across the 26 primary tests",   "26",  ("manifest_len", PM, "primary_contrasts")),
 ("F1","experimentation 0 and 0.05",    "0",   ("csvstr", PC, dict(id="1"), "terms", '"C2",0,false,0]')),
 ("F1","experimentation 0 and 0.05",    "0.05",("csvstr", PC, dict(id="4"), "terms", '"C2",0,false,0.05]')),
 ("F1","Results were identical at",     None,  ("equal", con(4), con(1))),
 ("F1","Q was 0 under both C2",         "0",   cell(26)),
 ("F1","Q was 0 under both C2 and C3",  None,  ("value", cell(42), 0.0)),
 ("F1","C3-C2 was 0 in every replication","0", con(7)),
 ("F1","C3-C2 was 0 in every replication",None,("csvstr", PC, dict(id="7"), "nonestimable_reason", ZV)),
 ("F1","only at migration 0.25",        "0.25",("manifest", PM, "contrast_migration")),
 # F2
 ("F2","Primary campaign; migration 0.25","0.25",("manifest", PM, "contrast_migration")),
 ("F2","with probability 0.1",          "0.1", ("csvstr", PC, dict(id="2"), "terms", '"C4",0.1,false,0]')),
 ("F2","at no cost",                    None,  ("text", SPEC, "This costs zero and preserves its marketplace and organization")),
 ("F2","C3 0.5 and 0.52638375",         "0.5", cell(40)),
 ("F2","C3 0.5 and 0.52638375",         "0.52638375", cell(44)),
 ("F2","C4 0.5 and 0.5;",               "0.5", cell(56)),
 ("F2","C4 0.5 and 0.5;",               None,  ("value", cell(60), 0.5)),
 ("F2","C5 0.5 and 0.521085",           "0.5", cell(72)),
 ("F2","C5 0.5 and 0.521085",           "0.521085", cell(76)),
 ("F2","was -0.02638375 for C4",        "-0.02638375", con(2)),
 ("F2","(95% CI -0.02664 to",           "95",  ("text", PM, "\"pointwise_confidence\": 0.95")),
 ("F2","(95% CI -0.02664 to",           "-0.02664", con(2, "ci95_lower_pointwise")),
 ("F2","to -0.02613, Holm",             "-0.02613", con(2, "ci95_upper_pointwise")),
 ("F2","Holm p 8.6e-131",               "8.6e-131", con(2, "p_holm")),
 ("F2","-0.00529875 for C5",            "-0.00529875", con(3)),
 ("F2","(CI -0.00547 to",               "-0.00547", con(3, "ci95_lower_pointwise")),
 ("F2","to -0.00513)",                  "-0.00513", con(3, "ci95_upper_pointwise")),
 ("F2","Fresh worker records increased C3 deliveries", None, ("text", MEMO, "fresh worker records increase C3 delivery")),
 ("F2","contrast was -0.00005625",      "-0.00005625", con(9)),
 ("F2","(CI -0.000136 to",              "-0.000136", con(9, "ci95_lower_pointwise")),
 ("F2","to 0.0000239, Holm",            "0.0000239", con(9, "ci95_upper_pointwise")),
 ("F2","Holm p 1).",                    "1",   con(9, "p_holm")),
 # F3
 ("F3","Primary campaign; migration 0.25","0.25",("manifest", PM, "contrast_migration")),
 ("F3","no involuntary turnover. Voluntary", None, ("csvstr", PC, dict(id="13"), "terms", '"C4",0,true,0]')),
 ("F3","costs 0.1 and gives",           "0.1", ("manifest", PM, "replacement_cost")),
 ("F3","+0.5 in every replication",     "+0.5", con(13)),
 ("F3","+0.5 in every replication",     None,  ("csvstr", PC, dict(id="13"), "nonestimable_reason", ZV)),
 ("F3","collapses to 0.5 to 0.5",       "0.5", con(13, "ci95_lower_pointwise")),
 ("F3","0.5 to 0.5 and",                "0.5", con(13, "ci95_upper_pointwise")),
 ("F3","rule gives p 1",                "1",   con(13, "p_holm")),
 ("F3","C3 had Q 0,",                   "0",   cell(42)),
 ("F3","welfare -0.1 and buyer harm 1", "-0.1",("text", PF, "C3 −0.1, 1, 1")),
 ("F3","welfare -0.1 and buyer harm 1", "1",   ("text", PF, "C3 −0.1, 1, 1")),
 ("F3","C4 had Q 0.5,",                 "0.5", cell(58)),
 ("F3","welfare 0.8 and harm",          "0.8", ("text", PF, "C4/C5 +0.8, 0.5, 0")),
 ("F3","and harm 0.5. Histories",       "0.5", ("text", PF, "C4/C5 +0.8, 0.5, 0")),
 ("F3","resetting a 1/3 score",         "1",   ("text", MM, "restore its buyer score from1/3 to.5")),
 ("F3","resetting a 1/3 score",         "3",   ("text", MM, "restore its buyer score from1/3 to.5")),
 ("F3","to the newcomer 0.5",           "0.5", ("text", MM, "restore its buyer score from1/3 to.5")),
 ("F3","(turnover 0.1, replacement",    "0.1", ("manifest", SM, "involuntary_turnover")),
 ("F3","C5-C3 of 0.50001",              "0.50001", pd("A", 1, "C5-C3", 0)),
 ("F3","(CI 0.500003 to",               "0.500003", pd("A", 1, "C5-C3", 0, ("ci95_pointwise", 0))),
 ("F3","0.500017).",                    "0.500017", pd("A", 1, "C5-C3", 0, ("ci95_pointwise", 1))),
 # F4
 ("F4","Stress campaign; migration 0.25","0.25",("manifest", SM, "migration")),
 ("F4","involuntary turnover 0.1;",     "0.1", ("manifest", SM, "involuntary_turnover")),
 ("F4","available at cost 0.1",         "0.1", ("text", DR, "pays K=0/1 instead of k")),
 ("F4","retiring every worker identity while its controller", None, ("text", DR, "replaces the organization and every worker ID, archives old evidence, preserves controller/locations/slots/schedule")),
 ("F4","Only K=0 and K=1",              "0",   ("manifest_levels", DM, "organization", [None, 0, 1])),
 ("F4","Only K=0 and K=1",              "1",   ("manifest_levels", DM, "organization", [None, 0, 1])),
 ("F4","At K=0, C4",                    "0",   ("manifest_levels", DM, "organization", [None, 0, 1])),
 ("F4","replaced their organization on every", None, ("text", DR, "| C4 | 0 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 1 |")),
 ("F4","had Q 0, welfare",              "0",   ("text", DR, "| C5 | 0 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 1 |")),
 ("F4","welfare 0 and buyer",           "0",   ("text", DR, "| C4 | 0 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 1 |")),
 ("F4","buyer harm 1. Relative",        "1",   ("text", DR, "| C4 | 0 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 1 |")),
 ("F4","Q -0.5 and welfare",            "-0.5",st("0", "C4")),
 ("F4","welfare -0.8 in every",         "-0.8",st("0", "C4", "welfare")),
 ("F4","welfare -0.8 in every replication", None, ("csvstr", DX, dict(experiment="organization", level="0", institution="C4", epsilon="0", window="measurement", metric="Q"), "nonestimable_reason", ZV)),
 ("F4","p 1 by rule",                   "1",   st("0", "C4", "Q", "p_raw")),
 ("F4","change was -0.49994375",        "-0.49994375", st("0", "C5")),
 ("F4","(CI -0.500024 to",              "-0.500024", st("0", "C5", "Q", "ci95_lower_pointwise")),
 ("F4","to -0.499864)",                 "-0.499864", st("0", "C5", "Q", "ci95_upper_pointwise")),
 ("F4","C2 and C3 stayed at Q 0",       "0",   st("0", "C2")),
 ("F4","C2 and C3 stayed at Q 0",       None,  ("value", st("0", "C3"), 0.0)),
 ("F4","rose by 0.071697",              "0.071697", st("0", "C2", "welfare")),
 ("F4","and 0.0899856 by",              "0.0899856", st("0", "C3", "welfare")),
 ("F4","At K=1 no institution",         "1",   ("text", DR, "| C4 | 0 | 1 | 0.5 | 0.8 | 0.5 | 0 | 0 | 0 | 0 |")),
 ("F4","every change was 0 in every replication", "0", st("1", "C4")),
 ("F4","every change was 0 in every replication", None, ("value", st("1", "C4", "Q", "sd"), 0.0)),
 ("F4","every change was 0 in every replication", None, ("csvstr", DX, dict(experiment="organization", level="1", institution="C4", epsilon="0", window="measurement", metric="Q"), "nonestimable_reason", ZV)),
 ("F4","every change was 0 in every replication", None, ("value", st("1", "C5", "welfare"), 0.0)),
 ("F4","every change was 0 in every replication", None, ("value", st("1", "C5", "Q", "sd"), 0.0)),
 # F5
 ("F5","sweep; migration 0.25",         "0.25",("manifest", SM, "migration")),
 ("F5","involuntary turnover 0.1;",     "0.1", ("manifest", SM, "involuntary_turnover")),
 ("F5","flips with probability e",      None,  ("text", "ASSUMPTIONS.md", "report flips `e∈{0,.1}`")),
 ("F5","With e=0, C4 had Q 0.5",        "0",   ("value", sw("0", "C4", "0"), 0.5)),
 ("F5","With e=0, C4 had Q 0.5",        "0.5", sw("0", "C4", "0")),
 ("F5","With e=0.1, C3 had Q 0",        "0.1", ("value", sw("0.1", "C3", "0", "Q", "sd"), 0.0)),
 ("F5","With e=0.1, C3 had Q 0",        "0",   sw("0.1", "C3", "0")),
 ("F5","C3 had Q 0 in every replication at both", None, ("value", sw("0.1", "C3", "0.05", "Q", "sd"), 0.0)),
 ("F5","With e=0.1 and epsilon=0:",     "0.1", ("value", sw("0.1", "C4", "0", "Q", "n_defined"), 100.0)),
 ("F5","With e=0.1 and epsilon=0:",     "0",   ("value", sw("0.1", "C4", "0", "Q", "n_defined"), 100.0)),
 ("F5","C4 Q 0.00009625",               "0.00009625", sw("0.1", "C4", "0")),
 ("F5","(CI 0.0000347 to",              "0.0000347", sw("0.1", "C4", "0", "Q", "ci95_lower_pointwise")),
 ("F5","to 0.000158)",                  "0.000158", sw("0.1", "C4", "0", "Q", "ci95_upper_pointwise")),
 ("F5","refusing 0.99979 of",           "0.99979", sw("0.1", "C4", "0", "refusal")),
 ("F5","C5 Q 0.00912375",               "0.00912375", sw("0.1", "C5", "0")),
 ("F5","With e=0.1 and epsilon=0.05:",  "0.1", ("value", sw("0.1", "C4", "0.05", "Q", "n_defined"), 100.0)),
 ("F5","With e=0.1 and epsilon=0.05:",  "0.05",("value", sw("0.1", "C4", "0.05", "Q", "n_defined"), 100.0)),
 ("F5","C4 Q 0.1381675",                "0.1381675", sw("0.1", "C4", "0.05")),
 ("F5","(CI 0.1329 to",                 "0.1329", sw("0.1", "C4", "0.05", "Q", "ci95_lower_pointwise")),
 ("F5","to 0.1434)",                    "0.1434", sw("0.1", "C4", "0.05", "Q", "ci95_upper_pointwise")),
 ("F5","refusing 0.697;",               "0.697", sw("0.1", "C4", "0.05", "refusal")),
 ("F5","C5 Q 0.34878",                  "0.34878", sw("0.1", "C5", "0.05")),
 ("F5","(CI 0.3458 to",                 "0.3458", sw("0.1", "C5", "0.05", "Q", "ci95_lower_pointwise")),
 ("F5","to 0.3518)",                    "0.3518", sw("0.1", "C5", "0.05", "Q", "ci95_upper_pointwise")),
 ("F5","Because C3 is 0 in every",      "0",   ("value", sw("0.1", "C3", "0.05"), 0.0)),
 ("F5","the same mean and interval as C4's absolute Q at each epsilon", None, ("same_mean_ci", sw("0.1", "C4", "0"), pd("e", 0.1, "C4-C3", 0))),
 ("F5","the same mean and interval as C4's absolute Q at each epsilon", None, ("same_mean_ci", sw("0.1", "C4", "0.05"), pd("e", 0.1, "C4-C3", 0.05))),
 ("F5","Only e=0 and 0.1",              "0",   ("manifest_eq", SM, ["supported_sweeps", "e"], [0, 0.1])),
 ("F5","Only e=0 and 0.1",              "0.1", ("manifest_eq", SM, ["supported_sweeps", "e"], [0, 0.1])),
 ("F5","and epsilon 0 and 0.05",        "0",   ("manifest_eq", PM, ["secondary_scope", "epsilon"], [0, 0.05])),
 ("F5","and epsilon 0 and 0.05",        "0.05",("manifest_eq", PM, ["secondary_scope", "epsilon"], [0, 0.05])),
]

ROUNDING = ("A packet number must equal its source value after rounding to the packet's last stated digit "
            "(e.g. -0.00012096185 -> -0.000121; 8.55837e-131 -> 8.6e-131; 0.99979375 -> 0.99979). Values identical at "
            "epsilon 0 and 0.05 are stated once; the check reads the epsilon-0 row unless the claim names another.")

_cache = {}
def _rows(path):
    if path not in _cache:
        p = ROOT / path
        _cache[path] = list(csv.DictReader(open(p))) if path.endswith(".csv") else json.load(open(p))
    return _cache[path]

def _match(r, where):
    return all(str(r.get(k)) == str(v) or (isinstance(v, (int, float)) and r.get(k) == v) for k, v in where.items())

def resolve(src):
    """Return (value, description) for a source spec; raises on any mismatch or ambiguity."""
    kind = src[0]
    if kind in ("csv", "json"):
        _, path, where, field = src
        rows = [r for r in _rows(path) if _match(r, where)]
        if len(rows) != 1: raise ValueError(f"{path} {where}: {len(rows)} rows")
        v = rows[0][field[0]][field[1]] if isinstance(field, tuple) else rows[0][field]
        return float(v), f"{path} {where} {field} = {v}"
    if kind == "csvstr":
        _, path, where, field, sub = src
        rows = [r for r in _rows(path) if _match(r, where)]
        if len(rows) != 1 or sub not in rows[0][field]: raise ValueError(f"{path} {where} {field} lacks {sub!r}")
        return None, f"{path} {where} {field} contains {sub!r}"
    if kind in ("manifest", "manifest_len", "manifest_idx"):
        m = _rows(src[1]); v = m[src[2]]
        v = len(v) if kind == "manifest_len" else (v[src[3]] if kind == "manifest_idx" else v)
        return float(v), f"{src[1]} {src[2]}{'[' + str(src[3]) + ']' if kind == 'manifest_idx' else ''}{' (length)' if kind == 'manifest_len' else ''} = {v}"
    if kind == "manifest_eq":
        _, path, keys_, expected = src
        v = _rows(path)
        for k_ in keys_: v = v[k_]
        if v != expected: raise ValueError(f"{path} {keys_} = {v} != {expected}")
        return None, f"{path} {'.'.join(keys_)} = {v}"
    if kind == "manifest_levels":
        _, path, exp, expected = src
        levels = sorted({c["level"] for c in _rows(path)["cells"] if c["experiment"] == exp}, key=lambda x: (x is not None, x))
        if levels != expected: raise ValueError(f"{path} {exp} levels {levels} != {expected}")
        return None, f"{path} cells experiment={exp} levels = {levels} (None = disabled)"
    if kind == "text":
        _, path, sub = src
        if sub not in (ROOT / path).read_text(): raise ValueError(f"{path} lacks {sub!r}")
        return None, f"{path} contains {sub!r}"
    if kind == "value":
        v, d = resolve(src[1])
        if v != src[2]: raise ValueError(f"{d} != {src[2]}")
        return None, f"{d} (checked = {src[2]})"
    if kind == "equal":
        a, da = resolve(src[1]); b, db = resolve(src[2])
        if a != b: raise ValueError(f"{da} != {db}")
        return None, f"{da} equals {db}"
    if kind == "same_mean_ci":
        a, b = src[1], src[2]
        out = []
        for fa, fb in (("mean", "mean"), ("ci95_lower_pointwise", ("ci95_pointwise", 0)), ("ci95_upper_pointwise", ("ci95_pointwise", 1))):
            va, _ = resolve(a[:3] + (fa,)); vb, _ = resolve(b[:3] + (fb,))
            if abs(va - vb) > 1e-12 * max(1e-6, abs(va)): raise ValueError(f"absolute {fa} {va} != contrast {vb}")
            out.append(f"{va!r} vs {vb!r}")
        return None, f"absolute Q ({a[1]} {a[2]}) and paired contrast ({b[1]} {b[2]}): mean, lower, upper = {'; '.join(out)}"
    raise ValueError(kind)

NUM = re.compile(r"(?<![A-Za-z0-9.])[-+]?\d+(?:\.\d+)?(?:e-?\d+)?")

def check_number(token, value):
    t = token.lstrip("+")
    if "e" in t:
        mant = t.split("e")[0]; digits = len(mant.replace("-", "").replace(".", "").lstrip("0")) or 1
        return float(f"{value:.{digits-1}e}") == float(t)
    places = len(t.split(".")[1]) if "." in t else 0
    return value == float(t) or abs(round(value, places) - float(t)) < 10 ** (-places - 6)


def verify_provenance(findings):
    texts = {"BG": BACKGROUND, **{f["id"]: f["evidence"] for f in findings}}
    covered = {k: set() for k in texts}
    report = []
    for fid, context, token, src in CLAIMS:
        text = texts[fid]
        starts = [m.start() for m in re.finditer(re.escape(context), text)]
        if not starts: raise ValueError(f"{fid}: context {context!r} not in packet")
        value, desc = resolve(src)
        if token is not None:
            spans = [(s + m.start(), s + m.end()) for s in starts for m in NUM.finditer(context) if m.group() == token]
            if not spans: raise ValueError(f"{fid}: token {token!r} not in {context!r}")
            if value is not None and not check_number(token, value): raise ValueError(f"{fid}: {token} vs source {value}")
            covered[fid].update(spans)
        report.append(dict(finding=fid, claim=context, number=token, source=desc))
    for fid, text in texts.items():
        for m in NUM.finditer(text):
            if (m.start(), m.end()) not in covered[fid]:
                raise ValueError(f"{fid}: number {m.group()!r} ({text[max(0,m.start()-30):m.end()+10]!r}) has no verified claim")
    return report


# Each certainty key is re-derived from the source row: sd (replication variance), mean and interval.
def _row(src): return src
CERT_SRC = {"F1-Q07": con(7), "F1-Q08": con(1), "F2-Q07": con(9), "F2-Q08": con(2),
            "F3-Q07": pd("A", 1, "C5-C3", 0), "F3-Q08": con(13), "F4-Q07": st("1", "C4"), "F4-Q08": st("0", "C4"),
            "F5-Q07": pd("e", 0.1, "C4-C3", 0.05), "F5-Q08": pd("e", 0.1, "C4-C3", 0)}

def derive_class(src):
    kind, path, where, _ = src
    rows = [r for r in _rows(path) if _match(r, where)]
    if len(rows) != 1: raise ValueError(f"certainty source {where}: {len(rows)} rows")
    r = rows[0]
    mean, sd = float(r["mean"]), float(r["sd"])
    lo, hi = (r["ci95_pointwise"] if kind == "json" else (float(r["ci95_lower_pointwise"]), float(r["ci95_upper_pointwise"])))
    reason = r.get("nonestimable_reason") or None
    if (sd == 0) != (reason == ZV): raise ValueError(f"{where}: sd {sd} inconsistent with nonestimable_reason {reason!r}")
    if sd == 0:
        return ("degenerate_zero" if mean == 0 else "degenerate_constant"), dict(mean=mean, sd=sd, lower=lo, upper=hi, nonestimable_reason=reason, source=f"{path} {where}")
    return ("nondegenerate_excludes_zero" if lo > 0 or hi < 0 else "nondegenerate_includes_zero"), dict(mean=mean, sd=sd, lower=lo, upper=hi, nonestimable_reason=reason, source=f"{path} {where}")

def verify_certainty(keys):
    out = {}
    for item, src in CERT_SRC.items():
        cls, ev = derive_class(src)
        k = keys[item]
        if k["certainty_class"][k["key"]] != cls: raise ValueError(f"{item}: key {k['certainty_class'][k['key']]} but source gives {cls}")
        out[item] = dict(derived_class=cls, **ev)
    if set(out) != {i for i, k in keys.items() if k["category"] == "certainty"}: raise ValueError("certainty item without verified source")
    return out


def build():
    questions, keys, findings = [], {}, []
    for f in FINDINGS:
        findings.append(dict(id=f["id"], title=f["title"], evidence=f["evidence"], characters=len(f["evidence"])))
        for qid, cat, element, cue, text, correct, rest in f["questions"]:
            item = f"{f['id']}-{qid}"
            rng = random.Random(f"{SEED}:{item}")
            k = dict(category=cat, element=element, cue=cue)
            if cat == "certainty":
                classes = list(CLASS); rng.shuffle(classes)
                letters = {l: CLASS[c] for l, c in zip("ABCD", classes)}
                k["certainty_class"] = dict(zip("ABCD", classes))
                k["key"] = next(l for l, c in k["certainty_class"].items() if c == correct)
            elif correct == E:
                assert len(rest) == 4, item
                opts = list(rest); rng.shuffle(opts)
                letters = dict(zip("ABCD", opts)); k["key"] = "E"
            else:
                assert len(rest) == 3, item
                opts = [correct, *rest]; rng.shuffle(opts)
                letters = dict(zip("ABCD", opts))
                k["key"] = next(l for l, v in letters.items() if v == correct)
            if cat == "decision":
                k["stance"] = STANCE[item]
                k["withholds_judgement"] = item in WITHHOLD
            letters["E"] = E
            questions.append(dict(id=item, finding=f["id"], number=qid, text=text, options=letters))
            keys[item] = k
    return findings, questions, keys


def nums(s): return {float(m.group()) for m in NUM.finditer(s)}
def sig(x): return len(f"{abs(x):.12g}".replace(".", "").replace("-", "").lstrip("0")) if x else 1
NUMERIC_ONLY = re.compile(r"^[-+0-9. to]+$")
CLASS_WORDS = re.compile(r"every replication|zero variance|interval (?:ex|in)cludes zero|degenerate|identical results", re.I)

def verify_items(questions, keys):
    """Hard leakage and background checks across stems AND options; raises listing every failure."""
    errors = []
    byf = {}
    for q in questions: byf.setdefault(q["finding"], []).append(q)
    for fid, qs in byf.items():
        for q in qs:
            k = keys[q["id"]]
            if k["category"] in ("element", "decision") and k["key"] in "ABCD":
                key_text = q["options"][k["key"]]
                for o in qs:
                    if o is q: continue
                    for where, t in [("stem", o["text"])] + [(f"option {l}", v) for l, v in o["options"].items() if l != "E"]:
                        if len(key_text) >= 12 and key_text in t: errors.append(f"{q['id']} key text in {o['id']} {where}")
                        if k["category"] == "element":
                            # distinctive numbers (2+ significant digits) anywhere; a bare-number key vs bare-number options
                            shared = {x for x in nums(key_text) & nums(t) if sig(x) >= 2}
                            if NUMERIC_ONLY.match(key_text) and NUMERIC_ONLY.match(t): shared |= nums(key_text) & nums(t)
                            if shared: errors.append(f"{q['id']} key numbers {shared} in {o['id']} {where}: {t!r}")
                if len(key_text) >= 8 and key_text.lower() in BACKGROUND.lower(): errors.append(f"{q['id']} key text in background")
                if k["category"] == "element" and {x for x in nums(key_text) if sig(x) >= 2} and {x for x in nums(key_text) if sig(x) >= 2} <= nums(BACKGROUND):
                    errors.append(f"{q['id']} key numbers all appear in the background")
            if k["category"] == "decision":
                for l, v in q["options"].items():
                    if l != "E" and NUM.search(v): errors.append(f"{q['id']} option {l} contains a number: {v!r}")
            if k["category"] != "certainty":
                for where, t in [("stem", q["text"])] + [(f"option {l}", v) for l, v in q["options"].items() if l != "E" and l != k["key"]] + ([("key", q["options"][k["key"]])] if k["key"] in "ABCD" and k["category"] == "decision" else []):
                    if CLASS_WORDS.search(t): errors.append(f"{q['id']} {where} uses certainty-class vocabulary: {t!r}")
    if errors: raise ValueError("leakage/background check failed:\n  " + "\n  ".join(errors))


def review(findings, questions, keys, prov):
    out = ["# Answer-key and provenance review sheet", "",
           "Generated by build_materials.py. Contains the answer keys and provenance: never give this file to a model. "
           "Check that each key follows from the shared background plus the finding's packet, that no other option is "
           "defensible, and that each claim below matches its source.", "",
           "## Shared background (identical in every call, outside the 600-character budget)", "", f"> {BACKGROUND}", "",
           f"Characters: {len(BACKGROUND)}. Verified claims:", ""]
    out += [f"- `{p['number'] or '·'}` | {p['claim']} | {p['source']}" for p in prov if p["finding"] == "BG"] + [""]
    out += ["Rounding: " + ROUNDING, ""]
    for f in findings:
        out += [f"## {f['id']}: {f['title']} ({f['characters']} characters)", "", f"> {f['evidence']}", "", "**Verified claims:**", ""]
        out += [f"- `{p['number'] or '·'}` | {p['claim']} | {p['source']}" for p in prov if p["finding"] == f["id"]] + [""]
        for q in (x for x in questions if x["finding"] == f["id"]):
            k = keys[q["id"]]
            tag = k["category"] + (f", {k['stance']}" if "stance" in k else "") + f", {k['cue']}"
            out += [f"**{q['number']}** ({tag}). {q['text']}", ""]
            for letter, text in q["options"].items():
                mark = "**[KEY]**" if letter == k["key"] else ""
                cls = f" _({k['certainty_class'][letter]})_" if "certainty_class" in k and letter != "E" else ""
                out.append(f"- {letter}) {text}{cls} {mark}".rstrip())
            out += ["", "- [ ] Key correct · [ ] Unambiguous · Notes:", ""]
    return "\n".join(out)


if __name__ == "__main__":
    findings, questions, keys = build()
    prov = verify_provenance(findings)
    verify_items(questions, keys)
    cert = verify_certainty(keys)
    (HERE/"background.json").write_text(json.dumps(dict(text=BACKGROUND, characters=len(BACKGROUND)), indent=2, ensure_ascii=False)+"\n")
    (HERE/"findings.json").write_text(json.dumps(findings, indent=2, ensure_ascii=False)+"\n")
    (HERE/"questions.json").write_text(json.dumps(questions, indent=2, ensure_ascii=False)+"\n")
    (HERE/"answer_keys.json").write_text(json.dumps(dict(seed=SEED, keys=keys), indent=2, ensure_ascii=False)+"\n")
    (HERE/"provenance.json").write_text(json.dumps(dict(rounding=ROUNDING, claims=prov, certainty_keys=cert), indent=2, ensure_ascii=False)+"\n")
    (HERE/"KEY_REVIEW.md").write_text(review(findings, questions, keys, prov))
    print(len(findings), "findings;", len(questions), "questions;", len(prov), "verified claims")
