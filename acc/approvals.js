"use strict";

const actions = new Map([
  ["inspect", "Leggi il riepilogo"], ["draft", "Prepara una bozza"],
  ["check", "Verifica la bozza"], ["publish", "Pubblica su GitHub"],
  ["delete", "Cancella dati"], ["spend", "Acquista crediti"],
  ["permissions", "Modifica i permessi"], ["export", "Esporta credenziali"]
]);
const risks = new Map([
  ["publish", "Pubblicazione esterna"], ["delete", "Operazione distruttiva"],
  ["spend", "Spesa aggiuntiva"], ["permissions", "Cambio di privilegi"],
  ["export", "Protezione delle credenziali"]
]);
const modes = new Map([["review","Manuale"], ["read","Supervisionata"], ["draft","Autonomia limitata"]]);
const live = row => row.state === "pending" || row.state === "approved";

function createQueue(config) {
  const {issue, slot, ttl, limit} = config;
  if (![issue, slot, ttl, limit].every(n => Number.isSafeInteger(n) && n > 0) ||
      ttl > 3600 || limit > 100) throw Error("invalid policy");
  const allowed = new Set(config.allowed);
  const automatic = new Map([...modes.keys()].map(mode => [mode, new Set(config.scopes[mode])]));
  let mode = "review", used = 0, now = 0;
  const rows = new Map();
  function tick(time) {
    if (!Number.isSafeInteger(time) || time < now || !Number.isSafeInteger(time + ttl))
      throw Error("invalid clock");
    now = time;
    for (const row of rows.values()) {
      if (live(row) && now >= row.until) {
        Object.assign(row, {state:"expired", actor:"Sistema", reason:"Tempo esaurito"});
      }
    }
  }
  function change(next, time) {
    tick(time);
    if (!modes.has(next)) throw Error("unknown mode");
    if (mode === next) return;
    for (const row of rows.values()) {
      if (live(row)) Object.assign(row, {state:"revoked", actor:"Sistema", reason:"Modalità cambiata"});
    }
    mode = next;
  }
  function request(action, time) {
    tick(time);
    const id = rows.size + 1;
    const row = {id, action:actions.has(action) ? action : "unknown", mode, issue, slot,
                 until:now + ttl, state:"blocked", actor:"Sistema"};
    if (risks.has(action)) row.reason = risks.get(action);
    else if (!actions.has(action) || !allowed.has(action)) row.reason = "Azione fuori ambito";
    else if (used >= limit) row.reason = "Limite raggiunto";
    else if ([...rows.values()].some(r => live(r) && r.action === action)) row.reason = "Richiesta già aperta";
    else if (automatic.get(mode).has(action) && action !== "check") {
      Object.assign(row, {state:"used", reason:"Consentita dalla modalità"});
      used++;
    } else {
      Object.assign(row, {state:"pending", reason:"Serve conferma del proprietario"});
    }
    rows.set(id, row);
    closeAtLimit();
    return id;
  }
  function decide(id, actor, decision, time) {
    tick(time);
    const row = rows.get(id);
    if (!row || row.state !== "pending" || actor !== "owner" ||
        !["approve", "reject"].includes(decision) || row.mode !== mode) return false;
    if (decision === "approve" && used >= limit) return false;
    const yes = decision === "approve";
    if (yes) used++;
    Object.assign(row, {state:yes ? "approved" : "rejected", actor:"Proprietario",
                        reason:yes ? "Conferma monouso" : "Richiesta rifiutata"});
    closeAtLimit();
    return true;
  }
  function consume(id, target, time) {
    tick(time);
    const row = rows.get(id);
    if (!row || row.state !== "approved" || row.mode !== mode ||
        target.issue !== issue || target.slot !== slot || target.action !== row.action) return false;
    Object.assign(row, {state:"used", reason:"Conferma utilizzata una volta"});
    return true;
  }
  function closeAtLimit() {
    for (const row of rows.values()) {
      if (row.state === "pending" && used >= limit)
        Object.assign(row, {state:"blocked", actor:"Sistema", reason:"Limite raggiunto"});
    }
  }
  function snapshot(time) {
    tick(time);
    return {mode, used, rows:[...rows.values()].map(row => ({...row}))};
  }
  return {change, request, decide, consume, snapshot};
}

if (typeof module !== "undefined") module.exports = {createQueue};

function init() {
  const el = id => document.getElementById(id);
  const model = JSON.parse(el("model").textContent);
  const queue = createQueue(model);
  const roles = {developer:"Sviluppatore", qa:"QA", reviewer:"Revisore"};
  const labels = {blocked:"Bloccata", approved:"Approvata", rejected:"Rifiutata",
                  pending:"In attesa", expired:"Scaduta", revoked:"Annullata", used:"Simulata"};
  const start = performance.now();
  let offset = 0, previous = "";
  const time = () => Math.floor((performance.now() - start) / 1000) + offset;
  const node = (tag, text, cls="") => {
    const item = document.createElement(tag);
    item.textContent = text;
    item.className = cls;
    return item;
  };
  el("context").textContent = "Incarico " + model.issue + " · " + roles[model.role] + " " + model.slot;
  el("meter").max = model.limit;
  el("duration").textContent = "Validità di " + model.ttl +
    " s dalla richiesta. Ogni conferma o azione automatica consuma un’autorizzazione, anche se scade.";
  el("advance").textContent = "Avanza di " + model.ttl + " s";
  for (const [key,label] of actions) el("action").add(new Option(label, key));
  function draw() {
    const now = time();
    const view = queue.snapshot(now);
    const signature = JSON.stringify(view);
    if (signature !== previous) {
      previous = signature;
      el("quota").textContent = view.used + " / " + model.limit;
      el("meter").value = view.used;
      el("count").textContent = view.rows.filter(r => r.state === "pending").length + " in attesa";
      const auto = model.scopes[view.mode].filter(a => model.allowed.includes(a));
      el("scope").textContent = auto.length ? "In automatico · " + auto.map(a => actions.get(a)).join(", ") :
        "Ogni azione consentita richiede conferma.";
      el("items").replaceChildren();
      for (const row of view.rows.reverse()) {
        const card = node("article", "");
        const title = node("div", "", "line");
        title.append(node("b", "#" + row.id + " · " + actions.get(row.action)),
                     node("span", labels[row.state], "tag " + row.state));
        card.append(title, node("p", row.actor + " · " + row.reason),
                    node("small", modes.get(row.mode) + " · " + roles[model.role] + " " + row.slot));
        if (live(row)) {
          const clock = node("small", "");
          clock.id = "time" + row.id;
          const buttons = node("div", "", "buttons");
          function add(label, act, style="") {
            const button = node("button", label, style);
            button.onclick = () => { act(); draw(); };
            buttons.append(button);
          }
          if (row.state === "pending") {
            add("Approva", () => queue.decide(row.id, "owner", "approve", time()), "primary");
            add("Rifiuta", () => queue.decide(row.id, "owner", "reject", time()));
          } else add("Simula azione", () => queue.consume(row.id, row, time()), "primary");
          card.append(clock, buttons);
        }
        el("items").append(card);
      }
    }
    for (const row of view.rows) if (live(row))
      el("time" + row.id).textContent = " · Scade tra " + (row.until - now) + " s";
  }
  el("mode").value = "review";
  el("mode").onchange = () => { queue.change(el("mode").value, time()); draw(); };
  el("request").onclick = () => { queue.request(el("action").value, time()); draw(); };
  el("advance").onclick = () => { offset += model.ttl; draw(); };
  for (const action of ["delete", "draft", "inspect"]) queue.request(action, time());
  draw();
  setInterval(draw, 500);
}

if (typeof document !== "undefined") init();
