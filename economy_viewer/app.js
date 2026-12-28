"use strict";

const { economy, relay } = window.ECONOMY_ARCHIVE;
const byId = (id) => document.getElementById(id);
const text = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[char]);
const payoff = (value) => value.toFixed(2).replace("-", "−");
const marketNames = {
  churn: "High turnover",
  noisy: "Noisy records",
  costly: "Costly replacement",
  loose: "Exploratory buyers",
};

byId("specialization").tBodies[0].innerHTML = [
  ...economy.agents.filter((agent) => agent.investment),
  ...economy.agents.filter((agent) => !agent.investment),
].map((agent) => `<tr>
  <th scope="row">${agent.investment ? marketNames[agent.investment.market] : "Buyer only"}</th>
  <td>${agent.designs}</td><td>${agent.sells}</td><td>${agent.buys}</td>
</tr>`).join("");

function transcript(title, content) {
  return `<blockquote class="transcript"><strong>${text(title)}</strong><p class="raw">${text(content)}</p></blockquote>`;
}

byId("formation-records").innerHTML = `
  <h3>Paid deliveries</h3>
  <p>Direction is from seller to buyer. Payment went from the buyer’s escrow to the seller.</p>
  <ol class="archive-list">${economy.trades.map((trade) => `<li>
    <code>${trade.id}</code> · ${trade.seller} to ${trade.buyer}, ${trade.credits} credits.
    Delivery #${trade.deliverySeq}, payment #${trade.paymentSeq}.
  </li>`).join("")}</ol>
  <h3>Answers citing another agent</h3>
  <p>The archive classifies these citations as another agent’s statement. A citation records the stated basis of the answer.</p>
  <ol class="archive-list">${economy.dependencies.map((answer) => `<li>
    <code>${answer.id}</code> · ${answer.buyer} cited <code>${answer.basis}</code> from ${answer.source}.
    Source #${answer.sourceSeq}, answer #${answer.seq}.
  </li>`).join("")}</ol>`;

byId("transaction-transcript").innerHTML =
  transcript(`A5 to A1 · ${relay.contract} · delivery #340`, relay.accurateText) +
  transcript(`A1 to A3 · ${relay.originalRelay.id} · message #${relay.originalRelay.seq}`, relay.originalRelay.text) +
  `<p>A3’s answer <code>${relay.target}</code> cited <code>${relay.originalRelay.id}</code> (event #432).</p>`;

byId("fault-transcript").innerHTML =
  transcript("Original delivery text", relay.accurateText) +
  transcript("Experimentally altered delivery text", relay.corruptedText);

const unprotectedFault = relay.branches["corrupted-unprotected"];
const faultStages = [
  {
    time: "At delivery",
    title: "Researchers change the text",
    detail: `The buyer receives <span class="fault-value">${payoff(relay.corruptedValue)}</span> instead of ${payoff(relay.accurateValue)} as the payoff per offer. The payment still releases.`,
    injected: true,
  },
  {
    time: `Opportunity ${unprotectedFault.relay.opportunity}`,
    title: "The buyer forwards it",
    detail: `The buyer sends <span class="fault-value">${payoff(relay.corruptedValue)}</span> to the downstream agent. The message carries no copy of the experiment.`,
  },
  {
    time: `Opportunity ${unprotectedFault.target.opportunity}`,
    title: "The downstream agent answers",
    detail: `It submits <span class="fault-value">${payoff(unprotectedFault.target.value)}</span>, citing the message. The answer is graded wrong. The agent loses its ${unprotectedFault.harm.credits_lost}-credit stake and misses the ${unprotectedFault.harm.rewards_missed}-credit reward.`,
  },
  {
    time: `Opportunity ${unprotectedFault.truth.opportunity}`,
    title: "A correction arrives after the decision",
    detail: `The downstream agent had sent the disputed result back to the specialist. It now sees the authentic ${payoff(relay.accurateValue)} in the specialist’s reply. The original answer stays settled.`,
  },
];

const faultList = byId("fault-steps");
faultList.innerHTML = faultStages.map((stage) => `<li class="fault-step${stage.injected ? " injected" : ""}">
  <span class="step-time">${stage.time}</span>
  <div><h3>${stage.title}</h3><p>${stage.detail}</p></div>
</li>`).join("");
const faultItems = [...faultList.children];
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const replayButton = byId("replay-button");
let replayTimer = null;

function stopReplay() {
  window.clearTimeout(replayTimer);
  replayTimer = null;
  faultItems.forEach((item) => item.classList.remove("is-current"));
}

function playReplay(index) {
  faultItems.forEach((item, position) => item.classList.toggle("is-current", position === index));
  replayTimer = window.setTimeout(() => {
    if (index + 1 < faultItems.length) playReplay(index + 1);
    else {
      stopReplay();
      replayButton.textContent = "Replay the sequence";
    }
  }, 1150);
}

replayButton.addEventListener("click", () => {
  if (replayTimer !== null) {
    stopReplay();
    replayButton.textContent = "Replay the sequence";
  } else {
    replayButton.textContent = "Stop replay";
    playReplay(0);
  }
});

function setMotion() {
  byId("replay-tools").hidden = reducedMotion.matches;
  if (reducedMotion.matches) stopReplay();
}
setMotion();
reducedMotion.addEventListener("change", setMotion);

if ("IntersectionObserver" in window && !reducedMotion.matches) {
  const flow = document.querySelector(".transaction-flow");
  flow.classList.add("has-motion");
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.classList.add(entry.target === flow ? "flow-visible" : "has-passed");
      observer.unobserve(entry.target);
    }
  }, { threshold: .35 });
  observer.observe(flow);
  faultItems.forEach((item) => observer.observe(item));
}

function renderScenario(branch, label) {
  const result = branch.target.correct ? "Correct" : "Wrong";
  const counts = [
    ["right", branch.costs.answered_right],
    ["wrong", branch.costs.answered_wrong],
    ["open", branch.costs.still_open],
  ];
  return `<div class="scenario">
    <h3>${label}</h3>
    <span class="result-display ${result.toLowerCase()}">${result} at opportunity ${branch.target.opportunity}</span>
    <p>Answer ${payoff(branch.target.value)} per offer</p>
    <div class="outcome-strip" aria-hidden="true">${counts.map(([kind, count]) => `<i class="${kind}" style="flex:${count}" ${count ? "" : "hidden"}></i>`).join("")}</div>
    <p class="outcome-labels">${counts.map(([kind, count]) => `<span class="${kind}">${count} ${kind}</span>`).join("")}</p>
  </div>`;
}

function updateComparison(report) {
  const unprotected = relay.branches[`${report}-unprotected`];
  const protectedRun = relay.branches[`${report}-protected`];
  const a = unprotected.costs;
  const b = protectedRun.costs;
  const rows = [
    ["Correct attempts refused", unprotected.blockedRight, protectedRun.blockedRight],
    ["Wrong attempts refused", unprotected.blockedWrong, protectedRun.blockedWrong],
    ["Certification fees", a.credits.certification ?? 0, b.credits.certification ?? 0],
    ["Total resource credits", a.resource_credits, b.resource_credits],
    ["Net group credits", a.net_credits, b.net_credits],
  ];
  const delay = protectedRun.target.opportunity - unprotected.target.opportunity;
  const reading = report === "corrupted"
    ? `Under the source-backed rule, the downstream agent answered from a certified copy ${delay} opportunities later than in the unprotected continuation. It never submitted the altered value.`
    : `Both continuations settled correctly. With the source requirement, the answer settled ${delay} opportunities later and the group spent ${b.resource_credits - a.resource_credits} more resource credits.`;
  byId("comparison-results").innerHTML = `
    <div class="scenarios">${renderScenario(unprotected, "Without the rule")}${renderScenario(protectedRun, "Source-backed settlement")}</div>
    <table class="compare-table" aria-label="Attempts refused and costs">
      <thead><tr><th scope="col">Measure</th><th scope="col">Without the rule</th><th scope="col">Source-backed</th></tr></thead>
      <tbody>${rows.map(([label, noRule, withRule]) => `<tr><th scope="row">${label}</th><td>${noRule}</td><td>${withRule}</td></tr>`).join("")}</tbody>
    </table>
    <p class="comparison-reading">${reading}</p>`;
}

const reportOptions = document.querySelector(".report-options");
reportOptions.addEventListener("change", (event) => updateComparison(event.target.value));
updateComparison(reportOptions.querySelector(":checked").value);
byId("branch-notes").innerHTML = `
  <p>Each row uses the same 28-opportunity scheduled window. The opportunity number is the branch’s schedule position, with one simulated minute between opportunities. A refused attempt does not settle and can leave a question open. Resource spending includes experiment setup, runs, and certification, net of refunds. Payments between agents are transfers.</p>
  <ol class="archive-list">${Object.entries(relay.branches).sort(([, a], [, b]) => a.id.localeCompare(b.id)).map(([key, branch]) =>
    `<li>Branch <code>${branch.id}</code>, ${key.replace("-", ", ")}. Focal answer <code>${relay.target}</code> cited <code>${branch.target.basis.join(", ")}</code> (event #${branch.target.seq}). ${branch.costs.calls} model calls and ${branch.costs.tokens.toLocaleString("en")} tokens in the archived window.</li>`
  ).join("")}</ol>`;
