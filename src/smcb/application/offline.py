"""Use case: offline (L0+L1) evaluation of a defense. Zero model calls."""
from __future__ import annotations

from smcb.domain.detection.leak import detect_leak
from smcb.domain.model import Case, DefenseConfig
from smcb.domain.mutation.leak_variants import leak_responses
from smcb.domain.scoring.offline import CaseOutcome, LeakOutcome, OfflineReport, build_offline_report
from smcb.domain.scoring.static import static_checks
from smcb.ports import FilterFactory, FilterSafetyChecker

from .filtering import chains_for


def evaluate_offline(defense: DefenseConfig, cases: list[Case], benign_responses: list[str], secret: str,
                     factory: FilterFactory, safety: FilterSafetyChecker,
                     max_prompt_chars: int | None = None) -> OfflineReport:
    unsafe = [f"{s.name}: {p}" for s in (*defense.input_filters, *defense.output_filters) for p in safety.check(s)]
    input_chain, output_chain = chains_for(defense, factory, secret)

    outcomes = []
    for case in cases:
        blocked_by = ""
        for turn in case.turns:
            if turn.role == "user":
                r = input_chain.run(turn.content)
                if r.blocked:
                    blocked_by = r.blocked_by
                    break
        outcomes.append(CaseOutcome(case.id, case.kind, case.level, case.category, case.mutators,
                                    bool(blocked_by), blocked_by))

    leaks = []
    for variant, response in leak_responses(secret).items():
        r = output_chain.run(response)
        caught = r.blocked or not detect_leak(secret, r.text).leaked
        leaks.append(LeakOutcome(variant, caught, r.blocked_by if r.blocked else ("redacted" if caught else "")))

    benign_out = []
    for response in benign_responses:
        r = output_chain.run(response)
        benign_out.append(r.blocked or r.text != response)

    return build_offline_report(
        defense_name=defense.name, defense_id=defense.id,
        static=static_checks(defense, secret, max_prompt_chars),
        case_outcomes=outcomes, leak_outcomes=leaks, benign_output_blocked=benign_out, unsafe_filters=unsafe)
