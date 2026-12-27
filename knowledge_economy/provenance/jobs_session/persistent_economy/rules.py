"""The world's fixed numbers. Energy exists only inside a world: it never changes tokens, step limits, permissions or the model."""
from compute_economy.rules import FREE, MARKETS

NAMES = ("Ibis", "Lark", "Rook", "Teal", "Wren")                    # alphabetical; no rank
DAYS, STEPS, CALLS = 10, 3, 6                                       # steps are per agent and day: an operator limit that energy cannot raise
START, INCOME, STEP = 10, 2, 1                                      # the first step of a day is free
FIELDS = dict(zip(("birch", "cedar", "maple", "willow"), MARKETS.values()))     # each field is one frozen simulator setting
OPEN, BASE, RICH, RISE = 3, 2, 6, 2                                 # open sites a field; pay = BASE + richness; overnight rise
RUN, TOOL_RUN, TOOL_SITES = 2, 1, 2                                 # energy a run; with that field's tool; sites a step with it
TOOL, TOOL_DAYS = 12, 5
IMPROVE, IMPROVE_RICH, IMPROVE_RISE = 20, 2, 1                      # every 20 energy put into a field, by anyone
WRONG, FILINGS = 4, 2                                               # energy a wrong filing costs; filings a step
ROUNDS, SAMPLES, TOLERANCE, MEASURE = 60, 2, .05, "organization_profit_per_offer"
TEXT, NOTE, PAGES, PRIVATE, LOCKS = 1200, 1000, 6, 6, 4             # bytes of a message or a note; notes kept; locks one agent may have open
LETTERS = dict(institution="k", horizon="h", delivery_cost="c", prior_good="g", prior_bad="b", discount="d")    # neutral names
