import { readFile, mkdir, copyFile, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const [sourcePath, outputDir, previewDir] = process.argv.slice(2);
if (!sourcePath || !outputDir) {
  throw new Error("Usage: node build_holdout_workbooks.mjs pairs.jsonl output-dir [preview-dir]");
}

const pairs = (await readFile(sourcePath, "utf8")).trim().split(/\r?\n/).map(JSON.parse);
const dimensions = ["concept", "population", "reference_period", "scale_direction", "response_count"];
const verdicts = ["identical", "different", "indeterminate"];
const workbook = Workbook.create();
const instructions = workbook.worksheets.add("Consignes");
const questions = workbook.worksheets.add("Questions");
const annotations = workbook.worksheets.add("Annotations");
const teal = "#155951";
const ink = "#162D34";

function formatTable(sheet, lastCell, headerRange, widths) {
  sheet.showGridLines = false;
  sheet.tabColor = teal;
  const range = sheet.getRange(lastCell);
  range.format.font = { name: "Arial", size: 10, color: ink };
  range.format.wrapText = true;
  range.format.verticalAlignment = "center";
  sheet.getRange(headerRange).format = {
    fill: teal,
    font: { name: "Arial", size: 10, bold: true, color: "#FFFFFF" },
    rowHeight: 24,
    horizontalAlignment: "center",
    verticalAlignment: "center",
  };
  widths.forEach((width, column) => {
    sheet.getRangeByIndexes(0, column, 1, 1).format.columnWidthPx = width;
  });
  sheet.freezePanes.freezeRows(1);
}

const guide = [
  ["Annotation à l’aveugle", "Comparer les textes anglais et les modalités affichées."],
  ["Étape 1", "Ouvrir l’onglet Questions et repérer la paire par son identifiant."],
  ["Étape 2", "Dans l’onglet Annotations, renseigner les cinq dimensions pour chaque paire."],
  ["Étape 3", "Enregistrer votre copie et la transmettre au coordinateur avant tout échange avec l’autre annotateur."],
  ["identical", "Les éléments visibles permettent de juger la dimension équivalente."],
  ["different", "Les éléments visibles établissent un écart pertinent pour la comparaison."],
  ["indeterminate", "Les éléments visibles sont insuffisants, absents ou sans ordre interprétable."],
  ["concept", "Comparer ce qui est demandé à la personne et l’objet du jugement. Distinguer opinion, intention, comportement ou émotion."],
  ["population", "Comparer les groupes ou territoires explicitement visés. L’échantillon réel est hors de la tâche."],
  ["reference_period", "Comparer les périodes ou horizons explicitement visés. Les dates de collecte sont hors de la tâche."],
  ["scale_direction", "Comparer le sens des codes croissants lorsque les deux échelles sont ordonnées et que leurs extrémités sont interprétables."],
  ["response_count", "Compter les choix de fond ou positions affichées. Écarter les codes explicitement réservés au refus ou à l’absence de réponse."],
  ["Justification", "Écrire une phrase courte pour chaque verdict. Pour un verdict tranché, citer un extrait exact de chaque côté. En cas d’incertitude, expliquer l’élément manquant."],
  ["Source", "European Social Survey (ESS ERIC), CRONOS-3, questionnaires source du volet Make it Green!"],
];
instructions.getRange("A1:B14").values = guide;
formatTable(instructions, "A1:B14", "A1:B1", [158, 590]);
instructions.getRange("A2:B14").format.rowHeight = 34;
instructions.getRange("A2:A14").format.font.bold = true;

const questionRows = [["Paire", "Question A", "Modalités A", "Question B", "Modalités B"]];
const annotationRows = [["Paire", "Dimension", "Verdict", "Justification", "Extrait A", "Extrait B"]];
for (const pair of pairs) {
  const { question_a: a, question_b: b } = pair;
  questionRows.push([pair.id, a.text, a.responses_raw, b.text, b.responses_raw]);
  annotationRows.push(...dimensions.map(dimension => [pair.id, dimension, null, null, null, null]));
}

const questionRange = `A1:E${questionRows.length}`;
questions.getRange(questionRange).values = questionRows;
formatTable(questions, questionRange, "A1:E1", [72, 320, 205, 320, 205]);
for (const [index, pair] of pairs.entries()) {
  const options = Math.max(pair.question_a.responses.length, pair.question_b.responses.length);
  const row = index + 2;
  const range = questions.getRange(`A${row}:E${row}`);
  range.format.rowHeight = Math.max(108, options * 14 + 24);
  range.format.verticalAlignment = "top";
  if (index % 2 === 0) range.format.fill = "#F0F6F5";
}

const annotationRange = `A1:F${annotationRows.length}`;
annotations.getRange(annotationRange).values = annotationRows;
formatTable(annotations, annotationRange, "A1:F1", [72, 145, 128, 305, 195, 195]);
annotations.getRange(`A2:F${annotationRows.length}`).format.rowHeight = 43;
annotations.getRange(`C2:F${annotationRows.length}`).format.fill = "#FFF4D9";
annotations.getRange(`C2:C${annotationRows.length}`).dataValidation = {
  rule: { type: "list", values: verdicts },
};
for (let row = 2; row <= annotationRows.length; row += dimensions.length * 2) {
  const last = Math.min(row + dimensions.length - 1, annotationRows.length);
  annotations.getRange(`A${row}:B${last}`).format.fill = "#F0F6F5";
}

workbook.recalculate();
console.log((await workbook.inspect({
  kind: "table", range: "Annotations!A1:F6", include: "values,formulas",
  tableMaxRows: 6, tableMaxCols: 6,
})).ndjson);
console.log((await workbook.inspect({
  kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#SPILL!|#NUM!|#NULL!",
  options: { useRegex: true, maxResults: 20 }, summary: "Vérification avant export",
})).ndjson);

await mkdir(outputDir, { recursive: true });
const first = join(outputDir, "annotation-1.xlsx");
await (await SpreadsheetFile.exportXlsx(workbook)).save(first);
await copyFile(first, join(outputDir, "annotation-2.xlsx"));
if (previewDir) {
  await mkdir(previewDir, { recursive: true });
  for (const [sheetName, range] of [
    ["Consignes", "A1:B14"], ["Questions", "A1:E3"], ["Annotations", "A1:F8"],
  ]) {
    const preview = await workbook.render({ sheetName, range, scale: 1, format: "png" });
    await writeFile(join(previewDir, `${sheetName}.png`), new Uint8Array(await preview.arrayBuffer()));
  }
}
