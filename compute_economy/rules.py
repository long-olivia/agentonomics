"""The economy's fixed numbers. Credits exist only inside a run: they buy nothing outside it and never change tokens or permissions."""
AGENTS, WAVES = 5, 3
START, REWARD, STAKE = 150, 40, 40
SETUP, RUN, CERTIFY = 30, 6, 8              # first experiment in a market; each design simulated; a certified record
RELEASE_AT = (0., .25, .5)                  # each wave of questions arrives when this share of the token budget is used, or when all are idle
ROUNDS, SEEDS_EACH, TOLERANCE = 60, 2, .05
METRICS_ASKED = ("evasion_per_offer", "buyer_payoff_per_offer", "organization_profit_per_offer")
MARKETS = dict(noisy=dict(report_error=.15), churn=dict(turnover=.35, migration=.5), costly=dict(replacement_cost=.7, turnover=.2), loose=dict(epsilon=.2))
FREE = dict(institution=["C2", "C3", "C4", "C5"], horizon=[1, 2, 3], delivery_cost=[.2, .3, .4, .5, .6, .7, .8], prior_bad=[.5, 1., 1.5, 2., 3.],
            prior_good=[1., 1.5, 2., 3.], discount=[.5, .7, .9, .95])
