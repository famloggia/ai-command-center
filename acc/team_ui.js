"use strict";

const limits = {
  owner_limit: "limite del proprietario", cpu_slots: "CPU", memory: "memoria",
  token_budget: "budget iniziale", unknown_capacity_or_tokens: "stime incomplete"
};

function warning(plan, choice, budget) {
  if (choice.excluded_by.length)
    return "Fuori limite per " + choice.excluded_by.map(key => limits[key]).join(", ") + ".";
  if (plan.sizing.provisional || !choice.tokens || plan.ceiling == null)
    return "Completa le stime nello scenario prima di approvare.";
  if (!Number.isSafeInteger(budget) || budget < 0 || budget > plan.ceiling)
    return "Indica un numero intero tra 0 e " + plan.ceiling + ".";
  if (budget < choice.tokens[1])
    return "Per coprire la stima massima servono almeno " + choice.tokens[1] + " token.";
  return "";
}

function init() {
  const el = id => document.getElementById(id);
  const plan = JSON.parse(el("scenario").textContent);
  const {sizing, ceiling, lives} = plan;
  const labels = {orchestrator:"Orchestratore", developer:"Sviluppatori", qa:"QA",
                  reviewer:"Revisore", security:"Sicurezza", devops:"DevOps"};
  const count = n => n === 1 ? "1 sviluppatore" : n + " sviluppatori";
  function range(a) {
    if (!a.tokens) return "Token ignoti";
    return a.tokens.join("–") + " token";
  }
  const budget = el("budget");
  budget.max = budget.value = ceiling ?? "";
  el("mode").textContent = plan.demo ? "Demo · Dati simulati" : "Scenario locale";
  el("cap").textContent = "Tetto " + (ceiling ?? "ignoto");
  el("reason").textContent = sizing.rationale;
  el("method").textContent = sizing.waves + " fasi di lavoro · " + sizing.high_risk +
    " attività ad alto rischio. " + sizing.uncertainty;
  let choice = sizing.alternatives.find(a => a.developers === sizing.recommended_developers)
    || sizing.alternatives[0];
  const cards = sizing.alternatives.map(a => {
    const button = document.createElement("button");
    button.className = "option";
    const flag = a.excluded_by.length ? "Fuori limite" : sizing.provisional ? "Provvisorio" :
      a === choice ? "Consigliato" : "Disponibile";
    for (const [tag, text] of [["b", count(a.developers)], ["span", a.points + " punti"],
                               ["span", range(a)], ["em", flag]]) {
      const field = document.createElement(tag);
      field.textContent = text;
      if (tag === "em" && a.excluded_by.length) field.className = "bad";
      button.append(field);
    }
    button.onclick = () => { choice = a; update(); };
    el("choices").append(button);
    return button;
  });
  const roles = Object.keys(labels).map(key => {
    const label = document.createElement("label");
    label.textContent = labels[key];
    const select = document.createElement("select");
    if (key !== "orchestrator" && key !== "developer") select.add(new Option("Non incluso", ""));
    select.add(new Option("Permanente", "persistent"));
    select.add(new Option("Temporaneo", "temporary"));
    select.value = lives[key] || "";
    label.append(select);
    el("roles").append(label);
    return select;
  });

  function update(state = "draft") {
    const problem = warning(plan, choice, budget.valueAsNumber);
    if (problem && state === "approved") state = "draft";
    const locked = state !== "draft";
    for (const control of [...cards, ...roles, budget, el("autonomy")]) control.disabled = locked;
    cards.forEach((card, i) => card.setAttribute("aria-pressed", sizing.alternatives[i] === choice));
    const extra = Object.values(labels).slice(2).filter((_, i) => roles[i + 2].value);
    el("total").textContent = (1 + choice.developers + extra.length) + " agenti";
    el("roster").textContent = ["1 orchestratore", count(choice.developers), ...extra].join(" · ");
    el("range").textContent = range(choice);
    el("meter").hidden = !choice.tokens || !(budget.valueAsNumber > 0);
    if (!el("meter").hidden) {
      el("meter").max = budget.valueAsNumber;
      el("meter").value = choice.tokens[1];
    }
    el("warning").hidden = !problem;
    el("warning").textContent = problem;
    el("state").dataset.state = state;
    el("state").textContent = {draft:"Bozza", approved:"Approvato", rejected:"Rifiutato"}[state];
    el("approve").disabled = !!problem;
    el("approve").hidden = el("reject").hidden = locked;
    el("modify").hidden = !locked;
  }
  budget.oninput = () => update();
  roles.forEach(role => role.onchange = () => update());
  el("approve").onclick = () => update("approved");
  el("reject").onclick = () => update("rejected");
  el("modify").onclick = () => update();
  update();
}

if (typeof document !== "undefined") init();
if (typeof module !== "undefined") module.exports = {warning};
