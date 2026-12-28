# What the team already has (read only after your own findings are drafted)

Use this for one short section at the end of your report. "Nothing here helps" is a valid and useful answer. Do not bend your findings toward it. All of it comes from simulated markets: almost always one run, one market, no real organizations, no real money.

## Results

- **Recall (a correction-propagation gateway) showed no advantage over ordinary distributed dependency tracking.** It is closed. Do not try to rescue it. One residue: if a dependency was never recorded and nobody admits the gap, two different realities look identical in the protocol records, so even a signed all-clear can be false.
- **A false number crossed two agents.** A5 to A1 to A3. A3 answered wrongly and lost its stake. Requiring the original record stopped every wrong settlement (0 of 6 against 6 of 6 in a repeated version), but in one comparison it cost 176 of 404 net credits when the report was true.
- **Honest agents blamed the wrong party.** The number had been altered in transit by the experimenters. The buyer blamed the relaying agent, demanded compensation from it, then retracted. Nobody could show what had actually been delivered.
- **A supplier was paid in full for a false report,** because payment depended on the buyer's final answer being right, not on the report being right. The buyer noticed the error and told nobody.
- **Payment terms followed the first example set.** One economy used pay-if-right for almost every offer. The other used pay-on-delivery for all 25. No agent explained the choice.
- **Apparent confirmations shared one source.** A public rule reached nine other agents. Two "confirmations" described the same single experiment. Separately, two purchases by different buyers rested on the same underlying record.
- **Dependence on suppliers was concentrated but shallow.** Eight of eleven purchased answers came from one seller. No buyer kept a backup supplier. Replacing a supplier was cheap, so nothing cascaded.
- **Whether agents trade at all varied by model.** Two OpenAI models traded; Kimi K3.1 Pro did not, and was as accurate.
- **Reputation simulation (no language models).** Records attached to organizations resist cheap replacement of workers. If organizations can also be replaced for free, they reset every time and deliver nothing. At a fee equal to one transaction's price they never reset.

## Assets

- Complete event logs of three small agent economies with contracts, escrow, stakes, messages and settlement.
- A tested way to fork a recorded economy at one event, change one thing, and continue matched copies.
- Practice at fixing hypotheses, gates and stopping rules before running, and at reporting nulls.
- Offline deterministic simulation code. No customers, no production data, no partners, no networks, no licenses.
