import crypto from "node:crypto";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ts = require("./node_modules/typescript/lib/typescript.js");

const MAX_INPUT_BYTES = 2 * 1024 * 1024;
const MAX_DIAGNOSTICS = 64;
const PARSER_ID = "typescript-compiler-api";
const PARSER_VERSION = String(ts.version || "5.8.3");
const RUNTIME_ID = "uniexec-typescript-ast";

function emitJson(obj) {
  process.stdout.write(JSON.stringify(obj) + "\n");
}

function readBoundedStdin(maxBytes) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let total = 0;
    process.stdin.on("data", (chunk) => {
      total += chunk.length;
      if (total > maxBytes) {
        reject(new Error(`Input exceeds max bounded size of ${maxBytes} bytes`));
        process.stdin.destroy();
        return;
      }
      chunks.push(chunk);
    });
    process.stdin.on("end", () => resolve(Buffer.concat(chunks)));
    process.stdin.on("error", (err) => reject(err));
  });
}

function resolveScriptKind(sourcePath) {
  const lower = sourcePath.toLowerCase();
  if (lower.endsWith(".tsx")) return ts.ScriptKind.TSX;
  if (lower.endsWith(".jsx")) return ts.ScriptKind.JSX;
  if (lower.endsWith(".js") || lower.endsWith(".mjs") || lower.endsWith(".cjs")) return ts.ScriptKind.JS;
  return ts.ScriptKind.TS;
}

async function main() {
  const args = process.argv.slice(2);
  if (args.length < 3) {
    emitJson({
      request_id: "unknown",
      language: "typescript",
      source_path: "",
      parser_id: PARSER_ID,
      parser_version: PARSER_VERSION,
      runtime_id: RUNTIME_ID,
      capability: "AST",
      status: "INVALID_RESULT",
      source_digest: "",
      diagnostics: [],
      structural_summary: {},
      errors: ["Usage: ts_ast_adapter.mjs <request_id> <source_path> <source_digest>"],
    });
    process.exit(2);
  }

  const [requestId, sourcePath, expectedDigest] = args;
  let rawBytes;
  try {
    rawBytes = await readBoundedStdin(MAX_INPUT_BYTES);
  } catch (err) {
    emitJson({
      request_id: requestId,
      language: "typescript",
      source_path: sourcePath,
      parser_id: PARSER_ID,
      parser_version: PARSER_VERSION,
      runtime_id: RUNTIME_ID,
      capability: "AST",
      status: "INVALID_RESULT",
      source_digest: expectedDigest,
      diagnostics: [],
      structural_summary: {},
      errors: [String(err.message || err)],
    });
    process.exit(1);
  }

  const actualDigest = crypto.createHash("sha256").update(rawBytes).digest("hex");
  if (actualDigest !== expectedDigest) {
    emitJson({
      request_id: requestId,
      language: "typescript",
      source_path: sourcePath,
      parser_id: PARSER_ID,
      parser_version: PARSER_VERSION,
      runtime_id: RUNTIME_ID,
      capability: "AST",
      status: "INVALID_RESULT",
      source_digest: actualDigest,
      diagnostics: [],
      structural_summary: {},
      errors: [`Source digest mismatch: expected=${expectedDigest} actual=${actualDigest}`],
    });
    process.exit(1);
  }

  let sourceText;
  try {
    sourceText = new TextDecoder("utf-8", { fatal: true }).decode(rawBytes);
  } catch (err) {
    emitJson({
      request_id: requestId,
      language: "typescript",
      source_path: sourcePath,
      parser_id: PARSER_ID,
      parser_version: PARSER_VERSION,
      runtime_id: RUNTIME_ID,
      capability: "AST",
      status: "INVALID_RESULT",
      source_digest: actualDigest,
      diagnostics: [],
      structural_summary: {},
      errors: [`Malformed UTF-8 source: ${String(err.message || err)}`],
    });
    process.exit(1);
  }

  const fileName = path.basename(sourcePath) || "input.ts";
  const scriptKind = resolveScriptKind(sourcePath);
  const sourceFile = ts.createSourceFile(
    fileName,
    sourceText,
    ts.ScriptTarget.Latest,
    true,
    scriptKind
  );

  const rawDiags = Array.isArray(sourceFile.parseDiagnostics) ? sourceFile.parseDiagnostics : [];
  const diagnostics = [];
  for (let i = 0; i < Math.min(rawDiags.length, MAX_DIAGNOSTICS); i++) {
    const d = rawDiags[i];
    const startPos = typeof d.start === "number" ? d.start : 0;
    const endPos = typeof d.length === "number" ? startPos + d.length : startPos;
    const startLC = sourceFile.getLineAndCharacterOfPosition(startPos);
    const endLC = sourceFile.getLineAndCharacterOfPosition(endPos);
    diagnostics.push({
      id: `TS${d.code || "SYNTAX"}`,
      severity: "CRITICAL",
      category: "SYNTAX_ERROR",
      start_line: startLC.line + 1,
      start_col: startLC.character + 1,
      end_line: endLC.line + 1,
      end_col: endLC.character + 1,
      message: ts.flattenDiagnosticMessageText(d.messageText, " "),
    });
  }

  const counts = {
    interfaces: 0,
    type_aliases: 0,
    enums: 0,
    classes: 0,
    functions: 0,
    async_functions: 0,
    imports: 0,
    exports: 0,
    namespaces: 0,
    decorators: 0,
    type_parameters: 0,
    jsx_elements: 0,
  };
  const declaredSymbols = [];

  function recordSymbol(prefix, nameNode) {
    if (nameNode && typeof nameNode.text === "string" && declaredSymbols.length < 64) {
      declaredSymbols.push(`${prefix}:${nameNode.text}`);
    }
  }

  function hasAsyncModifier(node) {
    const mods = ts.canHaveModifiers && ts.canHaveModifiers(node) ? ts.getModifiers(node) : node.modifiers;
    return Array.isArray(mods) && mods.some((m) => m.kind === ts.SyntaxKind.AsyncKeyword);
  }

  function visit(node) {
    switch (node.kind) {
      case ts.SyntaxKind.InterfaceDeclaration:
        counts.interfaces++;
        recordSymbol("interface", node.name);
        break;
      case ts.SyntaxKind.TypeAliasDeclaration:
        counts.type_aliases++;
        recordSymbol("type", node.name);
        break;
      case ts.SyntaxKind.EnumDeclaration:
        counts.enums++;
        recordSymbol("enum", node.name);
        break;
      case ts.SyntaxKind.ClassDeclaration:
        counts.classes++;
        recordSymbol("class", node.name);
        break;
      case ts.SyntaxKind.FunctionDeclaration:
      case ts.SyntaxKind.MethodDeclaration:
      case ts.SyntaxKind.ArrowFunction:
        counts.functions++;
        if (hasAsyncModifier(node)) counts.async_functions++;
        recordSymbol("function", node.name);
        break;
      case ts.SyntaxKind.ImportDeclaration:
        counts.imports++;
        break;
      case ts.SyntaxKind.ExportDeclaration:
      case ts.SyntaxKind.ExportAssignment:
        counts.exports++;
        break;
      case ts.SyntaxKind.ModuleDeclaration:
        counts.namespaces++;
        recordSymbol("namespace", node.name);
        break;
      case ts.SyntaxKind.Decorator:
        counts.decorators++;
        break;
      case ts.SyntaxKind.TypeParameter:
        counts.type_parameters++;
        break;
      case ts.SyntaxKind.JsxElement:
      case ts.SyntaxKind.JsxSelfClosingElement:
        counts.jsx_elements++;
        break;
      default:
        break;
    }
    ts.forEachChild(node, visit);
  }
  visit(sourceFile);

  emitJson({
    request_id: requestId,
    language: "typescript",
    source_path: sourcePath,
    parser_id: PARSER_ID,
    parser_version: PARSER_VERSION,
    runtime_id: RUNTIME_ID,
    capability: "AST",
    mode: "PARSE_ONLY",
    status: diagnostics.length === 0 ? "SUCCESS" : "SYNTAX_ERROR",
    source_digest: actualDigest,
    is_declaration_file: Boolean(sourceFile.isDeclarationFile),
    ast_node_kind: ts.SyntaxKind[sourceFile.kind] || "SourceFile",
    diagnostics,
    structural_summary: {
      ast_node_counts: counts,
      declared_symbols: declaredSymbols,
    },
    errors: [],
  });
}

main().catch((err) => {
  emitJson({
    request_id: "unknown",
    language: "typescript",
    source_path: "",
    parser_id: PARSER_ID,
    parser_version: PARSER_VERSION,
    runtime_id: RUNTIME_ID,
    capability: "AST",
    status: "CRASHED",
    source_digest: "",
    diagnostics: [],
    structural_summary: {},
    errors: [String(err && err.stack ? err.stack : err)],
  });
  process.exit(1);
});
