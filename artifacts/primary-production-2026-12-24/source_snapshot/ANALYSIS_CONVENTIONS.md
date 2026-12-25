# Primary analysis conventions — frozen before production

Source: SPECIFICATION.md §§8–9, A17/A20–A22/P05-C/P08. These operational
conventions describe analysis only. They change no economic behavior, primary
estimand, contrast, condition, horizon, seed, or recording window. All underlying
events and unrounded diagnostic values remain in the compressed audit streams.

- Exactly 100 paired replication contrasts; Q uses successful funded exchanges
  divided by all 8,000 post-transient offers per cell/replication. Compute integer
  numerator contrasts before dividing, avoiding false variance from cancellation.
  Use sample standard deviation, Student-t df=99, two-sided pointwise 95% CIs,
  and one Holm family of 26. Zero-variance vectors have collapsed pointwise
  intervals and an undefined t statistic: conservative p=1, with an explicit
  nonestimable reason, including when the constant difference is nonzero.
- Full (1–500), transient (1–100), and primary (101–500) summaries are retained.
  Inferential units are replications; transactions and organizations are never
  treated as independent replicates. Cell intervals and event diagnostics are
  descriptive, with no primary familywise claim. Conditional metrics report
  numerator/denominator and NA when zero. Report both pooled conditional rates
  and means over replications where a conditional metric is defined.
- “Following prior worker non-delivery” means the immediately previous offered
  opportunity for that latent worker was funded and withheld, whether the
  identity was subsequently replaced or not. Refusal does not count as
  non-delivery. Its fraction uses voluntary replacements as denominator; also
  retain counts. Pre/post reset scores and funding probabilities use current
  observations before/after the voluntary reset, and the cell's epsilon.
- The first post-turnover offer is the current offer after its before-funding
  turnover; simultaneous voluntary replacement remains separately logged.
  Newcomer access means the first buyer-facing offer for a final current ID,
  labeled initial/forced/voluntary. A forced ID immediately replaced voluntarily
  has no buyer exposure; both identity events remain in raw evidence.
- Migration diagnostics use the current identity's destination-local report
  count after forced turnover but before voluntary replacement. Report empty
  versus nonempty destination history and offered/funded/success/harm counts.
- Refusal spells are measured in offers for each latent worker and organization,
  without resetting at identity changes. Histograms record length, left censoring
  when entering a window already in refusal, and right censoring at window end.
- Recovery episodes begin at a below-threshold buyer observation. Count
  below-threshold offers (including entry) and actual funded successes until the
  next above/equal-threshold observation of the same ID in the same marketplace.
  The closing offer is excluded from the below-threshold duration. Migration or
  identity change censors the episode; record all simultaneous transition flags.
  Window boundaries are censored; an already-low same-ID/same-market history at
  entry is left-censored. These are offer-observation durations, not a claim to
  measure an unobserved exact round-end crossing. Effective scores may change
  through sibling organizational evidence. Raw events permit finer reanalysis.
- Sibling spillover exposure means the organization's immediately preceding
  offered opportunity involved the other slot and funded withholding, with the
  current worker ID unchanged since its previous offer. This is descriptive
  association, not a causal estimate. Signal MSE uses funded actual delivery,
  never reported feedback as the outcome, and remains selection-biased.
- Organization profit spread and worst decile are calculated over all 20 latent
  organizations per replication, including zero activity and losses; worst
  decile means the two lowest per-offer profits. No survival conditioning.
- No aggregate treatment results, p-values, or intervals are produced until all
  8,000 registered keys have complete, checksum-verified streams and summaries.
  Progress reports contain only completion/resource/failure information. Resume
  reruns the identical key; incomplete evidence is retained and marked. There is
  no significance-based stopping, replacement of seeds, or protocol amendment.
- All §10 sensitivities and replacement-pulse diagnostics remain predeclared but
  are deferred. Primary completion does not mean full experimental completion.
