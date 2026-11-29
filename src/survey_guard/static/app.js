const state = { pairs: [], pair: null, demo: false, llmAvailable: false, lastResult: null };
const $ = (id) => document.getElementById(id);

const dimensionLabels = {
  concept: "Concept mesuré",
  population: "Population / portée",
  reference_period: "Période de référence",
  scale_direction: "Sens du codage",
  response_count: "Nombre de réponses"
};
const verdictLabels = { different: "Différent", identical: "Identique", indeterminate: "Indéterminé" };
const provenanceLabels = { rule: "Règle Python", llm: "Qwen local", gold: "Annotation humaine" };

function optionMarkup(question) {
  if (!question.responses.length) return `<div class="response-option">${escapeHtml(question.responses_raw)}</div>`;
  return question.responses.map(item => `<div class="response-option"><b>${escapeHtml(item.code)}</b><span>${escapeHtml(item.label)}</span></div>`).join("");
}

function escapeHtml(value) {
  const node = document.createElement("div");
  node.textContent = value ?? "";
  return node.innerHTML;
}

function renderQuestion(question, side) {
  $(`meta${side}`).textContent = `${question.survey_programme} · ${question.year.replaceAll("\n", ", ")}`;
  $(`question${side}`).textContent = question.text;
  $(`responses${side}`).innerHTML = optionMarkup(question);
  const source = $(`source${side}`);
  source.hidden = !question.source_url;
  if (question.source_url) source.href = question.source_url;
}

function renderResults(assessments, method, latency) {
  state.lastResult = { assessments, method, latency_ms: latency || 0 };
  const differences = assessments.filter(item => item.verdict === "different").length;
  const abstentions = assessments.filter(item => item.verdict === "indeterminate").length;
  $("resultSummary").textContent = `${differences} alerte${differences > 1 ? "s" : ""} · ${abstentions} abstention${abstentions > 1 ? "s" : ""}${latency ? ` · ${Math.round(latency)} ms` : ""}`;
  const labels = state.demo ? { ...provenanceLabels, gold: "Référence de la démo" } : provenanceLabels;
  $("results").innerHTML = assessments.map((item, index) => `
    <article class="result-card" style="animation-delay:${index * 45}ms">
      <div><span class="dimension-name">${dimensionLabels[item.dimension]}</span><span class="provenance">${labels[item.provenance] || method}</span></div>
      <span class="verdict ${item.verdict}">${verdictLabels[item.verdict]}</span>
      <p class="explanation">${escapeHtml(item.explanation)}</p>
      <div class="evidence">${(item.evidence || []).map(e => `<div class="quote"><b>${e.side.toUpperCase()}</b> “${escapeHtml(e.quote)}”</div>`).join("") || `<div class="quote">Aucun passage probant — abstention.</div>`}</div>
      <div class="review-control">
        <label for="decision-${item.dimension}">Votre décision</label>
        <select id="decision-${item.dimension}" class="decision-select" data-dimension="${item.dimension}">
          <option value="unsure">À revoir</option>
          <option value="confirm">Confirmer</option>
          <option value="reject">Corriger</option>
        </select>
        <select class="correction-select" data-correction="${item.dimension}" disabled>
          <option value="identical">Identique</option>
          <option value="different">Différent</option>
          <option value="indeterminate">Indéterminé</option>
        </select>
      </div>
    </article>`).join("");
  document.querySelectorAll(".decision-select").forEach(select => select.addEventListener("change", event => {
    const correction = document.querySelector(`[data-correction="${event.target.dataset.dimension}"]`);
    correction.disabled = event.target.value !== "reject";
  }));
}

function showNotice(message) {
  $("notice").textContent = message;
  $("notice").hidden = !message;
}

async function loadPair(id) {
  const response = await fetch(`/api/pairs/${id}`);
  if (!response.ok) throw new Error("Impossible de charger la paire.");
  state.pair = await response.json();
  renderQuestion(state.pair.question_a, "A");
  renderQuestion(state.pair.question_b, "B");
  renderResults(state.pair.gold, "gold");
  showNotice("");
}

async function analyse() {
  const method = $("methodSelect").value;
  if (method === "gold") {
    renderResults(state.pair.gold, method);
    showNotice(state.demo ? "Verdicts préparés pour l’exemple fictif." : "Annotations du corpus pilote, jamais transmises au modèle.");
    return;
  }
  $("analyseButton").disabled = true;
  $("analyseButton").querySelector("span").textContent = "Analyse en cours…";
  showNotice("");
  try {
    const response = await fetch("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question_a: state.pair.question_a, question_b: state.pair.question_b, method })
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Échec de l’analyse");
    renderResults(payload.assessments, method, payload.latency_ms);
  } catch (error) {
    showNotice(`${error.message}. Lancez llama.cpp ou choisissez « Règles Python » / « Annotation de référence ».`);
  } finally {
    $("analyseButton").disabled = false;
    $("analyseButton").querySelector("span").textContent = "Analyser la paire";
  }
}

function resultPayload() {
  return {
    exported_at: new Date().toISOString(),
    pair: state.pair,
    result: state.lastResult
  };
}

function downloadFile(name, content, type) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

function exportJson() {
  downloadFile(`${state.pair.id}-${state.lastResult.method}.json`, JSON.stringify(resultPayload(), null, 2), "application/json");
}

function exportCsv() {
  const quote = value => `"${String(value ?? "").replaceAll('"', '""')}"`;
  const rows = [["pair_id", "method", "dimension", "verdict", "explanation", "evidence"]];
  state.lastResult.assessments.forEach(item => rows.push([
    state.pair.id,
    state.lastResult.method,
    item.dimension,
    item.verdict,
    item.explanation,
    (item.evidence || []).map(e => `${e.side}: ${e.quote}`).join(" | ")
  ]));
  downloadFile(`${state.pair.id}-${state.lastResult.method}.csv`, rows.map(row => row.map(quote).join(",")).join("\n"), "text/csv;charset=utf-8");
}

async function saveReview() {
  const button = $("saveReview");
  const byDimension = Object.fromEntries(state.lastResult.assessments.map(item => [item.dimension, item]));
  const items = [...document.querySelectorAll(".decision-select")].map(select => {
    const dimension = select.dataset.dimension;
    const correction = document.querySelector(`[data-correction="${dimension}"]`);
    return {
      dimension,
      model_verdict: byDimension[dimension].verdict,
      decision: select.value,
      corrected_verdict: select.value === "reject" ? correction.value : null,
      note: ""
    };
  });
  button.disabled = true;
  try {
    const response = await fetch("/api/reviews", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pair_id: state.pair.id, method: state.lastResult.method, items, reviewer_note: "" })
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Revue non enregistrée");
    showNotice(`Revue enregistrée : ${payload.review_id}`);
  } catch (error) {
    showNotice(error.message);
  } finally {
    button.disabled = false;
  }
}

async function init() {
  const [pairsResponse, healthResponse] = await Promise.all([fetch("/api/pairs"), fetch("/api/llm/health")]);
  if (!pairsResponse.ok) throw new Error("Impossible de charger le corpus.");
  state.pairs = await pairsResponse.json();
  if (!state.pairs.length) throw new Error("Le corpus ne contient aucune paire.");
  state.demo = state.pairs[0].demo;
  const health = await healthResponse.json();
  state.llmAvailable = health.available;
  $("pairCount").textContent = state.pairs.length;
  $("pairKind").textContent = state.demo ? "paire fictive" : "paires annotées";
  $("datasetCredit").textContent = state.demo ? "Questions fictives · Démonstration" : "Make it Green! · Infra4NextGen";
  $("llmStatus").classList.add(health.available ? "online" : "offline");
  const model = health.model?.replace(/^Qwen\//, "").replace(/-Instruct-GGUF:Q4_K_M$/, "") || "Qwen";
  $("llmStatus").lastChild.textContent = health.available ? ` ${model} local prêt` : " Qwen local hors ligne";
  $("pairSelect").innerHTML = state.pairs.map(pair => `<option value="${pair.id}">${escapeHtml(pair.label)} — ${pair.survey_a} / ${pair.survey_b}</option>`).join("");
  const energy = state.pairs.find(pair => pair.label === "Energy Prices") || state.pairs[0];
  $("pairSelect").value = energy.id;
  if (!health.available) $("methodSelect").value = "gold";
  await loadPair(energy.id);
}

$("pairSelect").addEventListener("change", event => loadPair(event.target.value));
$("analyseButton").addEventListener("click", analyse);
$("exportJson").addEventListener("click", exportJson);
$("exportCsv").addEventListener("click", exportCsv);
$("saveReview").addEventListener("click", saveReview);
init().catch(error => showNotice(error.message));

