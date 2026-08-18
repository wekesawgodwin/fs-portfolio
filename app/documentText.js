const TEXT_EXTENSIONS = new Set(["txt", "md", "markdown", "csv", "tsv", "json", "yaml", "yml", "log"]);
const MARKUP_EXTENSIONS = new Set(["html", "htm", "xml"]);
const ZIP_DOCUMENT_EXTENSIONS = new Set(["docx", "odt", "odp", "pptx", "xlsx", "epub"]);

export const SUPPORTED_REFERENCE_TYPES = [
  ".pdf", ".docx", ".odt", ".odp", ".pptx", ".xlsx", ".epub",
  ".rtf", ".txt", ".md", ".csv", ".tsv", ".json", ".yaml", ".yml",
  ".html", ".htm", ".xml", ".log",
].join(",");

export function fileExtension(filename) {
  return filename.toLowerCase().split(".").pop() || "";
}

function cleanExtractedText(text) {
  return text
    .replace(/\u0000/g, "")
    .replace(/\r\n?/g, "\n")
    .replace(/[ \t]+/g, " ")
    .replace(/\n[ \t]+/g, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function markupToText(markup, mime = "text/html") {
  const prepared = markup
    .replace(/<\/(?:w:p|a:p|text:p|text:h|p|div|tr|li|h[1-6])>/gi, "$&\n")
    .replace(/<\/(?:w:tc|a:tc|td|th)>/gi, "$&\t");
  const parsed = new DOMParser().parseFromString(prepared, mime);
  return cleanExtractedText(parsed.documentElement?.textContent || "");
}

function rtfToText(rtf) {
  return cleanExtractedText(rtf
    .replace(/\\par[d]?\b/g, "\n")
    .replace(/\\tab\b/g, "\t")
    .replace(/\\'[0-9a-fA-F]{2}/g, " ")
    .replace(/\\u(-?\d+)\??/g, (_, value) => String.fromCharCode(Number(value) < 0 ? Number(value) + 65536 : Number(value)))
    .replace(/\\[a-zA-Z]+-?\d* ?/g, "")
    .replace(/[{}]/g, ""));
}

async function pdfToText(file) {
  const [pdfjs, workerModule] = await Promise.all([
    import("pdfjs-dist/legacy/build/pdf.mjs"),
    import("pdfjs-dist/legacy/build/pdf.worker.min.mjs?url"),
  ]);
  pdfjs.GlobalWorkerOptions.workerSrc = workerModule.default;
  const task = pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()) });
  const document = await task.promise;
  const pages = [];
  for (let pageNumber = 1; pageNumber <= Math.min(document.numPages, 80); pageNumber += 1) {
    const page = await document.getPage(pageNumber);
    const content = await page.getTextContent();
    pages.push(content.items.map((item) => ("str" in item ? item.str : "")).join(" "));
  }
  await document.destroy();
  return cleanExtractedText(pages.join("\n\n"));
}

function numericSort(left, right) {
  return left.localeCompare(right, undefined, { numeric: true });
}

async function spreadsheetToText(zip) {
  const sharedFile = zip.file("xl/sharedStrings.xml");
  const sharedXml = sharedFile ? await sharedFile.async("text") : "";
  const sharedDocument = sharedXml ? new DOMParser().parseFromString(sharedXml, "application/xml") : null;
  const sharedStrings = sharedDocument
    ? [...sharedDocument.getElementsByTagNameNS("*", "si")].map((node) => node.textContent || "")
    : [];
  const sheets = Object.keys(zip.files).filter((name) => /^xl\/worksheets\/sheet\d+\.xml$/i.test(name)).sort(numericSort);
  const output = [];
  for (const name of sheets.slice(0, 25)) {
    const xml = await zip.file(name).async("text");
    const document = new DOMParser().parseFromString(xml, "application/xml");
    const rows = [...document.getElementsByTagNameNS("*", "row")].map((row) => (
      [...row.getElementsByTagNameNS("*", "c")].map((cell) => {
        const type = cell.getAttribute("t");
        const raw = cell.getElementsByTagNameNS("*", "v")[0]?.textContent || cell.textContent || "";
        return type === "s" ? (sharedStrings[Number(raw)] || "") : raw;
      }).join("\t")
    ));
    output.push(`${name}\n${rows.join("\n")}`);
  }
  return cleanExtractedText(output.join("\n\n"));
}

async function zippedDocumentToText(file, extension) {
  const { default: JSZip } = await import("jszip");
  const zip = await JSZip.loadAsync(await file.arrayBuffer());
  if (extension === "xlsx") return spreadsheetToText(zip);

  let names = [];
  if (extension === "docx") names = ["word/document.xml"];
  if (extension === "pptx") names = Object.keys(zip.files).filter((name) => /^ppt\/slides\/slide\d+\.xml$/i.test(name)).sort(numericSort);
  if (extension === "odt" || extension === "odp") names = ["content.xml"];
  if (extension === "epub") names = Object.keys(zip.files).filter((name) => /\.(?:xhtml|html|htm)$/i.test(name)).sort(numericSort);

  const sections = [];
  for (const name of names.slice(0, 100)) {
    const entry = zip.file(name);
    if (!entry) continue;
    sections.push(markupToText(await entry.async("text"), "application/xml"));
  }
  return cleanExtractedText(sections.filter(Boolean).join("\n\n"));
}

export async function extractReferenceText(file) {
  if (file.type.startsWith("image/")) throw new Error("Images are intentionally excluded. Upload a text-bearing document instead.");
  if (file.size > 20 * 1024 * 1024) throw new Error("Each reference must be 20 MB or smaller.");

  const extension = fileExtension(file.name);
  let text = "";
  if (TEXT_EXTENSIONS.has(extension) || file.type.startsWith("text/plain")) text = await file.text();
  else if (MARKUP_EXTENSIONS.has(extension)) text = markupToText(await file.text(), extension === "html" || extension === "htm" ? "text/html" : "application/xml");
  else if (extension === "rtf") text = rtfToText(await file.text());
  else if (extension === "pdf") text = await pdfToText(file);
  else if (ZIP_DOCUMENT_EXTENSIONS.has(extension)) text = await zippedDocumentToText(file, extension);
  else throw new Error(`.${extension || "unknown"} is not supported. Use PDF, DOCX, ODT, PPTX, XLSX, EPUB, RTF, HTML, Markdown, CSV, JSON, XML, or plain text.`);

  text = cleanExtractedText(text);
  if (text.length < 30) throw new Error("No usable text was found. Scanned PDFs without a text layer are not supported because image OCR is disabled.");
  return text;
}

export function chunkReferenceText(text, maxChunks = 40) {
  const paragraphs = cleanExtractedText(text).split(/\n\s*\n|(?<=\.)\s+(?=[A-Z])/).map((part) => part.trim()).filter(Boolean);
  const chunks = [];
  let current = "";
  for (const paragraph of paragraphs) {
    const pieces = paragraph.length > 950 ? (paragraph.match(/.{1,900}(?:\s|$)/g) || [paragraph]) : [paragraph];
    for (const piece of pieces) {
      if (`${current} ${piece}`.trim().length > 950 && current) {
        chunks.push(current.trim());
        current = "";
      }
      current = `${current} ${piece}`.trim();
      if (chunks.length >= maxChunks) break;
    }
    if (chunks.length >= maxChunks) break;
  }
  if (current && chunks.length < maxChunks) chunks.push(current.trim());
  return chunks.filter((chunk) => chunk.length > 30);
}
