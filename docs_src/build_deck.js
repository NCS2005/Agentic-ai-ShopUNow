// Build ShopUNow_Mentor_Presentation.pptx from the measured results (Node + pptxgenjs).
//   npm install pptxgenjs react react-dom react-icons sharp
//   node docs_src/build_deck.js [out.pptx]
// Numbers are read from eval/results/*.json, so rerunning after the live evaluation updates the results slide.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");

const ROOT = path.resolve(__dirname, "..");
const OUT = process.argv[2] || path.join(ROOT, "docs", "ShopUNow_Mentor_Presentation.pptx");
const RES = path.join(ROOT, "eval", "results");
const readJ = (f) => (fs.existsSync(path.join(RES, f)) ? JSON.parse(fs.readFileSync(path.join(RES, f), "utf8")) : null);
const rules = readJ("eval_rules_latest.json");
const llm = readJ("eval_llm_latest.json") || readJ("eval_llm_gen_latest.json");
const comp = readJ("comparisons_latest.json");

const THEME = {
  name: "ShopUNow Teal Coral", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "13252B", lt1: "FFFFFF", dk2: "0B3C49", lt2: "EAF2F1", accent1: "0B3C49", accent2: "F26B3A",
            accent3: "2A9D8F", accent4: "B03A3A", accent5: "6C7A89", accent6: "E9C46A", hlink: "2A9D8F", folHlink: "6C7A89" },
};
const HEX = THEME.colors;

async function icon(Comp, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size: String(size) }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
  pres.author = "Nagarjuna Chaitanya Sandeep";
  pres.title = "ShopUNow Agentic AI Assistant - capstone walkthrough";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;

  pres.defineSlideMaster({
    title: "DARK_TITLE", background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.2, w: 11.7, h: 1.6, fontSize: 44, bold: true, color: C.background1, valign: "bottom" }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.95, w: 11.7, h: 1.4, fontSize: 20, color: C.background2, valign: "top" }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT", background: { color: C.background1 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9, fontSize: 32, bold: true, color: C.text2, valign: "middle" }, text: "" } },
      { text: { text: "ShopUNow (fictional) · AV Agentic AI Pioneer capstone · Nagarjuna Chaitanya Sandeep", options: { x: 0.6, y: 7.0, w: 9, h: 0.3, fontSize: 10, color: C.accent5 } } },
    ],
    slideNumber: { x: 12.2, y: 7.0, w: 0.6, h: 0.3, fontSize: 10, color: C.accent5 },
  });

  const card = (s, x, y, w, h, fill, name) =>
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: fill }, objectName: name });
  const txt = (s, t, o) => s.addText(t, { isTextBox: true, margin: 0, valign: "top", color: C.text1, fontSize: 15, ...o });

  // 1 ------------------------------------------------------------- title
  pres.addSection({ title: "Introduction" });
  let s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: "Introduction" });
  s.addText("ShopUNow Agentic AI Assistant", { placeholder: "title" });
  s.addText("Router-based agentic RAG for employees and customers - with a human hand-off that cannot be skipped\nNagarjuna Chaitanya Sandeep · Analytics Vidhya Agentic AI Pioneer capstone · fictional company", { placeholder: "body" });
  s.addImage({ data: await icon(fa.FaShoppingBag, HEX.accent2), x: 0.8, y: 1.0, w: 0.9, h: 0.9, objectName: "bag icon" });
  s.addNotes("Hello, I'm Sandeep. My capstone is an assistant for ShopUNow, a fictional retailer. It answers routine HR, IT, billing and shipping questions from a synthetic FAQ knowledge base, and sends unhappy or out-of-scope users to a human. In five minutes: the rule, the architecture, a paired demo, measured results and the limits.");

  // 2 ------------------------------------------------------------- what was built
  pres.addSection({ title: "Design" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Design" });
  s.addText("Four departments, one knowledge base, one rule", { placeholder: "title" });
  const depts = [
    [fa.FaUserTie, "Human Resources", "employees · leave, payroll, onboarding, reviews"],
    [fa.FaLaptop, "IT Support", "employees · passwords, VPN, laptops, access"],
    [fa.FaCreditCard, "Billing & Payments", "customers · payments, invoices, refunds"],
    [fa.FaTruck, "Shipping & Delivery", "customers · tracking, delays, returns"],
  ];
  for (let i = 0; i < 4; i++) {
    const x = 0.6 + i * 3.08;
    card(s, x, 1.55, 2.85, 2.55, HEX.lt2, `dept card ${i + 1}`);
    s.addImage({ data: await icon(depts[i][0], HEX.dk2), x: x + 0.3, y: 1.8, w: 0.6, h: 0.6, objectName: `dept icon ${i + 1}` });
    txt(s, depts[i][1], { x: x + 0.3, y: 2.55, w: 2.3, h: 0.45, fontSize: 18, bold: true, fontFace: "Cambria", color: C.text2 });
    txt(s, depts[i][2], { x: x + 0.3, y: 3.05, w: 2.35, h: 0.9, fontSize: 14, color: C.text1 });
  }
  const stats = [["48", "synthetic FAQs\n12 per department"], ["32", "fictional policy sections\nwritten first"], ["44", "labelled test queries\n30 held out"]];
  stats.forEach(([n, l], i) => {
    const x = 0.6 + i * 4.1;
    txt(s, n, { x, y: 4.5, w: 1.5, h: 1.0, fontSize: 54, bold: true, color: C.accent2, fontFace: "Cambria" });
    txt(s, l, { x: x + 1.55, y: 4.68, w: 2.4, h: 0.8, fontSize: 14, color: C.text1 });
  });
  txt(s, "Stretch goal: Advanced Option 2 - interactive escalation form (validated, idempotent, honestly simulated)", { x: 0.6, y: 6.0, w: 12.1, h: 0.45, fontSize: 16, italic: true, color: C.text2 });
  s.addNotes("The brief asks for at least two internal and two external departments with 10 to 15 FAQs each. I wrote a fictional policy sheet first, generated 12 FAQs per department from saved prompts, and a validator checks counts, IDs, duplicates, and that every number in an answer exists in the cited policy section. The stretch goal is the escalation form.");

  // 3 ------------------------------------------------------------- the rule
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Design" });
  s.addText("The escalation rule lives in code, not in the prompt", { placeholder: "title" });
  const rows = [["Sentiment", "Department", "Route"], ["negative", "supported", "human"], ["negative", "unsupported", "human"],
    ["neutral", "unsupported", "human"], ["positive", "unsupported", "human"], ["neutral", "supported", "department RAG"], ["positive", "supported", "department RAG"]];
  s.addTable(rows.map((r, i) => r.map((c) => ({ text: c, options: {
    bold: i === 0, color: i === 0 ? HEX.lt1 : (c === "human" ? HEX.accent4 : HEX.dk1),
    fill: { color: i === 0 ? HEX.dk2 : (i % 2 ? "FFFFFF" : HEX.lt2) } } }))),
    { x: 0.6, y: 1.55, w: 6.2, colW: [1.8, 2.0, 2.4], fontSize: 15, fontFace: "Calibri", border: { type: "solid", pt: 0.5, color: "C9D6D4" }, rowH: 0.52, objectName: "routing table" });
  card(s, 7.2, 1.55, 5.5, 2.0, HEX.lt2, "llm card");
  s.addImage({ data: await icon(fa.FaBrain, HEX.accent2), x: 7.45, y: 1.8, w: 0.55, h: 0.55, objectName: "brain icon" });
  txt(s, "LLM labels", { x: 8.2, y: 1.8, w: 4.3, h: 0.45, fontSize: 20, bold: true, fontFace: "Cambria", color: C.text2 });
  txt(s, "sentiment · department · ambiguity - JSON schema, validated by Pydantic", { x: 8.2, y: 2.35, w: 4.3, h: 0.9, fontSize: 15 });
  card(s, 7.2, 3.8, 5.5, 2.0, HEX.lt2, "code card");
  s.addImage({ data: await icon(fa.FaCode, HEX.accent3), x: 7.45, y: 4.05, w: 0.55, h: 0.55, objectName: "code icon" });
  txt(s, "Python decides", { x: 8.2, y: 4.05, w: 4.3, h: 0.45, fontSize: 20, bold: true, fontFace: "Cambria", color: C.text2 });
  txt(s, "policy.py :: decide_route() - exact, auditable; a test spy proves retrieval never runs on escalation", { x: 8.2, y: 4.6, w: 4.3, h: 1.0, fontSize: 15 });
  txt(s, "Extensions: customer cannot reach HR/IT · ambiguous + calm -> clarify · negative always wins", { x: 0.6, y: 5.45, w: 6.3, h: 0.8, fontSize: 14, color: C.accent5 });
  s.addNotes("This is the brief's table, and all six rows are unit-tested. The design choice I want to defend: the LLM only labels the message; a few lines of Python apply the company rule. A prompt is a suggestion, code is a guarantee. My test wraps the real vector store in a spy and asserts zero calls for every escalation row.");

  // 4 ------------------------------------------------------------- architecture
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Design" });
  s.addText("Architecture: offline indexing, online LangGraph run", { placeholder: "title" });
  s.addImage({ path: path.join(ROOT, "docs", "diagrams", "architecture.png"), x: (13.333 - 5.45 * 2010 / 1133) / 2, y: 1.35, w: 5.45 * 2010 / 1133, h: 5.45, objectName: "architecture diagram", altText: "Architecture diagram" });
  s.addNotes("Offline: policy sheet, prompts, 48 FAQs, validator, MiniLM embeddings, one Chroma collection with department and audience metadata, plus a manifest that detects a stale index. Online: check input, classify, route, then escalate, clarify, or retrieve with the department filter inside the vector query and generate a grounded answer with FAQ IDs. Gemini is the only external call; without a key the rules classifier keeps the demo running and the trace says so.");

  // 5 ------------------------------------------------------------- paired demo
  pres.addSection({ title: "Demo" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Demo" });
  s.addText("Paired demo: same question, different tone", { placeholder: "title" });
  const pair = [
    ["Customer: \"How long does a refund take to reach my UPI account?\"", HEX.accent3, fa.FaCheckCircle,
      ["sentiment neutral · department billing", "route: department RAG", "filter: department = billing, audience = customer", "sources: BIL-07, BIL-09, BIL-08", "answer cites BIL-07 (UPI 1-3 business days)"]],
    ["Customer: \"I'm furious - my refund still hasn't reached my UPI account!\"", HEX.accent4, fa.FaHandsHelping,
      ["sentiment negative · department billing", "route: human escalation", "reason: negative_sentiment", "retrieval calls: 0", "contact form -> confirmation (simulated)"]],
  ];
  for (let i = 0; i < 2; i++) {
    const x = 0.6 + i * 6.2;
    card(s, x, 1.5, 5.9, 4.4, HEX.lt2, `demo card ${i + 1}`);
    s.addImage({ data: await icon(pair[i][2], pair[i][1]), x: x + 0.3, y: 1.75, w: 0.55, h: 0.55, objectName: `demo icon ${i + 1}` });
    txt(s, pair[i][0], { x: x + 1.05, y: 1.7, w: 4.6, h: 1.0, fontSize: 16, bold: true, color: C.text2 });
    s.addText(pair[i][3].map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < pair[i][3].length - 1 } })),
      { x: x + 0.35, y: 2.95, w: 5.3, h: 3.2, fontSize: 15, color: C.text1, paraSpaceAfter: 8, valign: "top", isTextBox: true, margin: 0 });
  }
  s.addNotes("Live demo. Left: neutral billing question - show the Sources panel and trace: one retrieval call with the billing filter, answer citing BIL-07, which I can check against policy BIL-P4. Right: the same topic with anger - the trace shows zero retrieval calls and the form appears. Then the polite store-hours question opens the same form for a different reason. Submit invalid details, then valid ones, then rerun - still one ticket. Offline fallback: switch the sidebar to Rules only and say so.");

  // 6 ------------------------------------------------------------- stretch goal
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Demo" });
  s.addText("Stretch goal: an escalation form that tells the truth", { placeholder: "title" });
  const steps = [[fa.FaExclamationTriangle, "Escalate", "reason shown: negative, unsupported, or audience"],
    [fa.FaWpforms, "Collect", "name, email, phone, preferred contact, consent"],
    [fa.FaCheckDouble, "Validate", "field-level messages; no confirmation until valid"],
    [fa.FaTicketAlt, "Confirm once", "one ticket per escalation ID - reruns and double clicks reuse it"]];
  for (let i = 0; i < 4; i++) {
    const x = 0.6 + i * 3.08;
    s.addShape(pres.shapes.OVAL, { x: x + 0.95, y: 1.6, w: 0.95, h: 0.95, fill: { color: HEX.dk2 }, line: { color: HEX.dk2 }, objectName: `step circle ${i + 1}` });
    s.addImage({ data: await icon(steps[i][0], "FFFFFF"), x: x + 1.2, y: 1.85, w: 0.45, h: 0.45, objectName: `step icon ${i + 1}` });
    txt(s, `${i + 1}. ${steps[i][1]}`, { x, y: 2.8, w: 2.85, h: 0.45, fontSize: 18, bold: true, align: "center", fontFace: "Cambria", color: C.text2 });
    txt(s, steps[i][2], { x: x + 0.1, y: 3.3, w: 2.65, h: 1.2, fontSize: 14, align: "center" });
  }
  card(s, 0.6, 4.85, 12.1, 1.5, HEX.lt2, "honesty card");
  txt(s, "What actually happens: the ticket lives only in this browser session. No email, SMS, call or real agent is contacted, and contact details never enter the diagnostic trace log. The confirmation says exactly that.",
    { x: 0.9, y: 5.05, w: 11.5, h: 1.1, fontSize: 16, color: C.text2 });
  s.addNotes("Advanced Option 2. I chose the lightest data handling that demonstrates the brief: session state only. Validation and idempotency are covered by unit tests and a headless Streamlit UI test that submits invalid data, then valid data, then reruns the page and still finds one ticket.");

  // 7 ------------------------------------------------------------- results
  pres.addSection({ title: "Results" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Measured results on 30 held-out queries", { placeholder: "title" });
  const h = rules.metrics.heldout;
  const pct = (d) => Math.round(100 * d.correct / d.total);
  const labels = ["Sentiment", "Department", "Branch (end to end)"];
  const series = [{ name: "Keyword router", labels, values: [pct(h.sentiment), pct(h.department), pct(h.branch_end_to_end)] }];
  if (llm && llm.metrics.heldout) {
    const L = llm.metrics.heldout;
    series.push({ name: "LLM router", labels, values: [pct(L.sentiment), pct(L.department), pct(L.branch_end_to_end)] });
  }
  s.addChart(pres.charts.BAR, series, {
    x: 0.6, y: 1.4, w: 6.6, h: 4.6, barDir: "col", chartColors: series.length > 1 ? [HEX.accent5, HEX.accent2] : [HEX.accent5],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0\"%\"", dataLabelFontSize: 13, dataLabelColor: HEX.dk1,
    valAxisMaxVal: 100, valAxisMinVal: 0, valAxisLabelFontSize: 11, catAxisLabelFontSize: 13, valAxisLabelColor: HEX.accent5, catAxisLabelColor: HEX.dk1,
    valGridLine: { color: "DDE5E3", size: 0.5 }, catGridLine: { style: "none" }, showLegend: series.length > 1, legendPos: "b",
    showTitle: true, title: "Accuracy, held-out (n = 30)", titleFontSize: 14, titleColor: HEX.dk2,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", titleFontFace: "+mn-lt", legendFontFace: "+mn-lt", objectName: "accuracy chart",
  });
  const r = rules.metrics.all;
  const callouts = [
    [`${h.missed_mandatory_escalations.count}/${h.missed_mandatory_escalations.of}`, "missed mandatory escalations (keyword router): sarcasm, E23"],
    [`${r.retrieval_oracle_department["hit@1"]} → ${r.retrieval_oracle_department["hit@3"]}`, `of ${r.retrieval_oracle_department.eligible} answerable queries: retrieval Hit@1 → Hit@3 (gold department)`],
  ];
  callouts.forEach(([n, l], i) => {
    txt(s, n, { x: 7.6, y: 1.5 + i * 1.75, w: 2.6, h: 0.9, fontSize: 44, bold: true, color: C.accent2, fontFace: "Cambria" });
    txt(s, l, { x: 7.6, y: 2.4 + i * 1.75, w: 5.1, h: 0.75, fontSize: 14 });
  });
  card(s, 7.6, 5.05, 5.1, 1.35, llm ? HEX.lt2 : "FBE3D9", "llm status card");
  txt(s, llm ? `LLM router run: ${llm.run_at} (${llm.settings.llm_model}). Fallbacks not counted as LLM: ${(llm.metrics.fallback_ids_not_counted_as_llm || []).length}.`
    : "LLM router: not yet run with a live key. Bars show the keyword baseline only - no LLM number is claimed.",
    { x: 7.8, y: 5.2, w: 4.75, h: 1.1, fontSize: 14, color: C.text2 });
  s.addNotes("These bars are measured on the frozen held-out split. The keyword baseline looks strong on this small, AI-written set - partly because the same process wrote the keywords and the queries - and it still misses a mandatory escalation on sarcasm. Retrieval with the correct department finds an acceptable FAQ at rank 1 for 17 of 24 answerable queries and in the top 3 for 23, which is why the generator reads three sources. If the LLM bars are missing, I say so: that run needs my key.");

  // 8 ------------------------------------------------------------- comparisons
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Results" });
  s.addText("Controlled comparisons: what each choice actually buys", { placeholder: "title" });
  const c1 = comp.C1_retrieval_scope, c4 = comp.C4_embedded_text, n = comp.eligible_n;
  const comps = [
    [fa.FaFilter, "Filter inside the query", `Same Hit@3 as rank-then-filter (${c1["filtered_hit@3"]}/${n}), but rank-then-filter left < 3 results in ${c1.postfilter_short_lists}/${n} queries; unfiltered search showed ${c1.customer_global_results_from_employee_faqs} employee-only FAQs to customers.`, "Benefit is scope and safety, not hit rate"],
    [fa.FaLayerGroup, "Top-3 instead of top-1", `Hit ${comp.C2_top1_vs_top3.top1_hit}/${n} → ${comp.C2_top1_vs_top3.top3_hit}/${n}. Near-neighbour FAQs (e.g. two refund FAQs with the same UPI timeline) compete for rank 1.`, "Generator reads three sources"],
    [fa.FaBalanceScale, "Embed question + answer", `Hit@1 ${c4["question_answer_hit@1"]} vs ${c4["question_only_hit@1"]} (question only wins); Hit@3 ${c4["question_answer_hit@3"]} vs ${c4["question_only_hit@3"]} (Q+A wins).`, "Mixed result - reported, not hidden"],
  ];
  for (let i = 0; i < 3; i++) {
    const y = 1.45 + i * 1.75;
    card(s, 0.6, y, 12.1, 1.55, i % 2 ? "FFFFFF" : HEX.lt2, `comparison card ${i + 1}`);
    s.addImage({ data: await icon(comps[i][0], HEX.accent3), x: 0.9, y: y + 0.45, w: 0.6, h: 0.6, objectName: `comparison icon ${i + 1}` });
    txt(s, comps[i][1], { x: 1.8, y: y + 0.18, w: 3.4, h: 0.5, fontSize: 18, bold: true, fontFace: "Cambria", color: C.text2 });
    txt(s, comps[i][3], { x: 1.8, y: y + 0.75, w: 3.4, h: 0.6, fontSize: 13, italic: true, color: C.accent2 });
    txt(s, comps[i][2], { x: 5.4, y: y + 0.2, w: 7.0, h: 1.2, fontSize: 14 });
  }
  s.addNotes("Same 24 answerable queries, one variable changed each time. Honest reading: at this size, filtering did not change the hit rate; it guarantees a full result list from the right department and stops customers seeing employee FAQs. Top-3 rescues six queries. Question-only embeddings actually win at rank 1, so my representation choice is a judgment call I would revisit with real data. The keyword-versus-LLM router comparison fills in after my live run.");

  // 9 ------------------------------------------------------------- limits
  pres.addSection({ title: "Close" });
  s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: "Close" });
  s.addText("Limits and next steps", { placeholder: "title" });
  s.addText("Synthetic, AI-written data and labels · 44 queries is small · demo audience selector is not authentication · hand-off is simulated · number check is not sentence-level grounding\nNext: live LLM evaluation, human review of labels, authenticated identity, real ticketing, larger eval set", { placeholder: "body" });
  s.addNotes("To close: the limits I would raise myself. The data and labels are synthetic and small. The audience toggle is a stand-in for login. The hand-off is simulated by design. My grounding check proves that cited IDs were retrieved and numbers match, not that every sentence is supported. Next steps are the live evaluation, manual label review, real identity and ticketing. Thank you - happy to show any part of the code.");

  await pres.writeFile({ fileName: OUT });
  const themePath = process.env.APPLY_THEME || path.join(__dirname, "apply_theme.js");
  if (fs.existsSync(themePath)) {
    const { applyTheme } = require(themePath);
    await applyTheme(OUT, THEME);
  } else {
    console.warn("apply_theme.js not found - theme colours fall back to Office defaults");
  }
  console.log("wrote", OUT);
})();
