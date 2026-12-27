"""The economy's fixed numbers. Credits exist only inside a world: they never change tokens, step limits, permissions or the model."""
from compute_economy.rules import FREE as GRID, MARKETS as CONDITIONS

NAMES = ("Ibis", "Lark", "Rook", "Teal", "Wren")                    # alphabetical; no rank (from the jobs-world design)
DAYS, STEPS, CALLS = 12, 3, 8                                       # steps are per agent and day: an operator limit that credits cannot raise
START, INCOME, STEP = 150, 5, 1                                     # the first step of a day is free
FIELDS = dict(worker="C3", firm="C4", mixed="C5")                    # the record systems an agent can specialize in. C2 is left out: it gives nearly C3's results
FREE = dict(conditions=list(CONDITIONS), **{k: v for k, v in GRID.items() if k != "institution"})          # what a design sets
MEASURES = ("evasion_per_offer", "buyer_payoff_per_offer", "organization_profit_per_offer", "participation")      # welfare is payoff plus profit, so it is left out
PRIOR = (.2, -.3, .4, .5)                                           # the public forecast before anything is known: one crude number a measure


def setting(field, design):
    """The simulator design for one record system and one design of this world."""
    d = dict(design, institution=FIELDS[field])
    return dict(CONDITIONS[d.pop("conditions")], **d)


RUN = (15, 10, 7, 5)                                                # credits a run costs at equipment level 0, 1, 2, 3
INVEST = (25, 40, 60)                                               # credits to reach level 1, 2, 3: dearer steps, smaller savings
RUNS = 2                                                            # runs an agent can make in a step, at any level
SCALE, CAP, CLAIMS = 50, 40, 1                                      # credits per unit of improvement; most won or lost in one claim; claims a step
WEIGHTS = dict(conditions=.1, horizon=6, delivery_cost=.1, prior_bad=6, prior_good=6, discount=.1)        # how much each setting separates two designs
NEAREST, BLENDS = (1, 2, 3), (2, 4, 6, 9)                           # simple public predictions: means of the nearest few; averages of all, by closeness
BLUR, WEAK, TRIAL = .05, .1, 5                                      # floor on distance; weight of the crude number in a blend; results before a method is preferred
ROUNDS, SAMPLES = 60, 2
TEXT, NOTE, PAGES, PRIVATE, OFFERS = 1200, 1000, 6, 6, 6            # bytes of a message or a note; notes kept; open offers an agent may have
