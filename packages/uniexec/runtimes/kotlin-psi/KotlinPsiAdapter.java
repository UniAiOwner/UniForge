package org.uniforge.univerify.psi;

import com.intellij.openapi.Disposable;
import com.intellij.openapi.util.Disposer;
import com.intellij.openapi.util.TextRange;
import com.intellij.psi.PsiElement;
import com.intellij.psi.PsiErrorElement;
import com.intellij.psi.PsiRecursiveElementWalkingVisitor;
import org.jetbrains.kotlin.cli.common.CLIConfigurationKeys;
import org.jetbrains.kotlin.cli.common.messages.MessageCollector;
import org.jetbrains.kotlin.cli.jvm.compiler.EnvironmentConfigFiles;
import org.jetbrains.kotlin.cli.jvm.compiler.KotlinCoreEnvironment;
import org.jetbrains.kotlin.config.CompilerConfiguration;
import org.jetbrains.kotlin.psi.KtAnnotationEntry;
import org.jetbrains.kotlin.psi.KtClass;
import org.jetbrains.kotlin.psi.KtFile;
import org.jetbrains.kotlin.psi.KtForExpression;
import org.jetbrains.kotlin.psi.KtIfExpression;
import org.jetbrains.kotlin.psi.KtImportDirective;
import org.jetbrains.kotlin.psi.KtLambdaExpression;
import org.jetbrains.kotlin.psi.KtNamedFunction;
import org.jetbrains.kotlin.psi.KtObjectDeclaration;
import org.jetbrains.kotlin.psi.KtPackageDirective;
import org.jetbrains.kotlin.psi.KtPrimaryConstructor;
import org.jetbrains.kotlin.psi.KtProperty;
import org.jetbrains.kotlin.psi.KtPsiFactory;
import org.jetbrains.kotlin.psi.KtSecondaryConstructor;
import org.jetbrains.kotlin.psi.KtTypeParameter;
import org.jetbrains.kotlin.psi.KtWhenExpression;
import org.jetbrains.kotlin.psi.KtWhileExpression;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class KotlinPsiAdapter {
    private static final int MAX_INPUT_BYTES = 2 * 1024 * 1024;
    private static final int MAX_DIAGNOSTICS = 64;
    private static final String PARSER_ID = "kotlin-psi";
    private static final String PARSER_VERSION = "2.3.10";
    private static final String RUNTIME_ID = "uniexec-kotlin-psi";

    private static final class Diagnostic {
        final String id;
        final int startLine;
        final int startCol;
        final int endLine;
        final int endCol;
        final String message;

        Diagnostic(String id, int startLine, int startCol, int endLine, int endCol, String message) {
            this.id = id;
            this.startLine = startLine;
            this.startCol = startCol;
            this.endLine = endLine;
            this.endCol = endCol;
            this.message = message;
        }
    }

    public static void main(String[] args) {
        if (args.length < 3) {
            emitError("unknown", "", "", "INVALID_RESULT", "Usage: KotlinPsiAdapter <request_id> <source_path> <source_digest>");
            System.exit(2);
            return;
        }
        String requestId = args[0];
        String sourcePath = args[1];
        String expectedDigest = args[2];

        byte[] rawBytes;
        try {
            rawBytes = readBoundedStdin(System.in, MAX_INPUT_BYTES);
        } catch (IllegalArgumentException e) {
            emitError(requestId, sourcePath, expectedDigest, "INVALID_RESULT", e.getMessage());
            System.exit(1);
            return;
        } catch (IOException e) {
            emitError(requestId, sourcePath, expectedDigest, "CRASHED", "Failed reading stdin: " + e.getMessage());
            System.exit(1);
            return;
        }

        String actualDigest = sha256Hex(rawBytes);
        if (!actualDigest.equals(expectedDigest)) {
            emitError(requestId, sourcePath, actualDigest, "INVALID_RESULT",
                    "Source digest mismatch: expected=" + expectedDigest + " actual=" + actualDigest);
            System.exit(1);
            return;
        }

        String sourceText;
        try {
            sourceText = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(rawBytes))
                    .toString();
        } catch (CharacterCodingException e) {
            emitError(requestId, sourcePath, actualDigest, "INVALID_RESULT", "Malformed UTF-8 source: " + e.getMessage());
            System.exit(1);
            return;
        }

        Disposable disposable = Disposer.newDisposable("univerify-kotlin-psi");
        try {
            CompilerConfiguration config = new CompilerConfiguration();
            config.put(CLIConfigurationKeys.MESSAGE_COLLECTOR_KEY, MessageCollector.Companion.getNONE());
            KotlinCoreEnvironment env = KotlinCoreEnvironment.createForProduction(
                    disposable, config, EnvironmentConfigFiles.JVM_CONFIG_FILES);
            KtPsiFactory psiFactory = new KtPsiFactory(env.getProject(), false);
            String fileName = sourcePath.endsWith(".kts") ? "Input.kts" : "Input.kt";
            KtFile ktFile = psiFactory.createFile(fileName, sourceText);

            int[] lineStarts = computeLineStarts(sourceText);
            Map<String, Integer> counts = new LinkedHashMap<>();
            String[] keys = {
                "packages", "imports", "classes", "interfaces", "objects",
                "functions", "extension_functions", "properties", "primary_constructors",
                "secondary_constructors", "type_parameters", "annotations", "lambdas",
                "control_flow"
            };
            for (String k : keys) {
                counts.put(k, 0);
            }

            List<Diagnostic> diagnostics = new ArrayList<>();
            List<String> declaredSymbols = new ArrayList<>();

            ktFile.accept(new PsiRecursiveElementWalkingVisitor() {
                @Override
                public void visitElement(PsiElement element) {
                    if (element instanceof PsiErrorElement) {
                        if (diagnostics.size() < MAX_DIAGNOSTICS) {
                            PsiErrorElement err = (PsiErrorElement) element;
                            TextRange range = err.getTextRange();
                            int[] startLC = offsetToLineCol(lineStarts, range.getStartOffset());
                            int[] endLC = offsetToLineCol(lineStarts, range.getEndOffset());
                            diagnostics.add(new Diagnostic(
                                    "SYNTAX-ERROR-KOTLIN-PSI",
                                    startLC[0], startLC[1],
                                    endLC[0], endLC[1],
                                    err.getErrorDescription()
                            ));
                        }
                    } else if (element instanceof KtPackageDirective) {
                        KtPackageDirective pkg = (KtPackageDirective) element;
                        if (!pkg.getQualifiedName().isEmpty()) {
                            inc(counts, "packages");
                        }
                    } else if (element instanceof KtImportDirective) {
                        inc(counts, "imports");
                    } else if (element instanceof KtClass) {
                        KtClass cls = (KtClass) element;
                        if (cls.isInterface()) {
                            inc(counts, "interfaces");
                        } else {
                            inc(counts, "classes");
                        }
                        if (cls.getName() != null && declaredSymbols.size() < 64) {
                            declaredSymbols.add((cls.isInterface() ? "interface:" : "class:") + cls.getName());
                        }
                    } else if (element instanceof KtObjectDeclaration) {
                        KtObjectDeclaration obj = (KtObjectDeclaration) element;
                        inc(counts, "objects");
                        if (obj.getName() != null && declaredSymbols.size() < 64) {
                            declaredSymbols.add("object:" + obj.getName());
                        }
                    } else if (element instanceof KtNamedFunction) {
                        KtNamedFunction fn = (KtNamedFunction) element;
                        inc(counts, "functions");
                        if (fn.getReceiverTypeReference() != null) {
                            inc(counts, "extension_functions");
                        }
                        if (fn.getName() != null && declaredSymbols.size() < 64) {
                            declaredSymbols.add("fun:" + fn.getName());
                        }
                    } else if (element instanceof KtProperty) {
                        inc(counts, "properties");
                    } else if (element instanceof KtPrimaryConstructor) {
                        inc(counts, "primary_constructors");
                    } else if (element instanceof KtSecondaryConstructor) {
                        inc(counts, "secondary_constructors");
                    } else if (element instanceof KtTypeParameter) {
                        inc(counts, "type_parameters");
                    } else if (element instanceof KtAnnotationEntry) {
                        inc(counts, "annotations");
                    } else if (element instanceof KtLambdaExpression) {
                        inc(counts, "lambdas");
                    } else if (element instanceof KtIfExpression
                            || element instanceof KtWhenExpression
                            || element instanceof KtForExpression
                            || element instanceof KtWhileExpression) {
                        inc(counts, "control_flow");
                    }
                    super.visitElement(element);
                }
            });

            String status = diagnostics.isEmpty() ? "SUCCESS" : "SYNTAX_ERROR";
            emitSuccess(requestId, sourcePath, actualDigest, status, ktFile.getClass().getSimpleName(),
                    diagnostics, counts, declaredSymbols);
        } catch (Throwable t) {
            emitError(requestId, sourcePath, actualDigest, "CRASHED",
                    t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage()));
            System.exit(1);
        } finally {
            Disposer.dispose(disposable);
        }
    }

    private static void inc(Map<String, Integer> map, String key) {
        map.put(key, map.getOrDefault(key, 0) + 1);
    }

    private static byte[] readBoundedStdin(InputStream in, int maxBytes) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int total = 0;
        int n;
        while ((n = in.read(buf)) != -1) {
            total += n;
            if (total > maxBytes) {
                throw new IllegalArgumentException("Input exceeds max bounded size of " + maxBytes + " bytes");
            }
            out.write(buf, 0, n);
        }
        return out.toByteArray();
    }

    private static String sha256Hex(byte[] data) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] digest = md.digest(data);
            StringBuilder sb = new StringBuilder(digest.length * 2);
            for (byte b : digest) {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private static int[] computeLineStarts(String text) {
        List<Integer> starts = new ArrayList<>();
        starts.add(0);
        for (int i = 0; i < text.length(); i++) {
            if (text.charAt(i) == '\n') {
                starts.add(i + 1);
            }
        }
        int[] arr = new int[starts.size()];
        for (int i = 0; i < starts.size(); i++) {
            arr[i] = starts.get(i);
        }
        return arr;
    }

    private static int[] offsetToLineCol(int[] lineStarts, int offset) {
        int lo = 0;
        int hi = lineStarts.length - 1;
        while (lo <= hi) {
            int mid = (lo + hi) >>> 1;
            if (lineStarts[mid] <= offset) {
                lo = mid + 1;
            } else {
                hi = mid - 1;
            }
        }
        int lineIdx = Math.max(0, hi);
        int line = lineIdx + 1;
        int col = (offset - lineStarts[lineIdx]) + 1;
        return new int[]{line, col};
    }

    private static String jsonStr(String s) {
        if (s == null) {
            return "null";
        }
        StringBuilder sb = new StringBuilder(s.length() + 8);
        sb.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"': sb.append("\\\""); break;
                case '\\': sb.append("\\\\"); break;
                case '\b': sb.append("\\b"); break;
                case '\f': sb.append("\\f"); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                default:
                    if (c < 0x20) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
            }
        }
        sb.append('"');
        return sb.toString();
    }

    private static void emitSuccess(
            String requestId,
            String sourcePath,
            String sourceDigest,
            String status,
            String psiRootClass,
            List<Diagnostic> diagnostics,
            Map<String, Integer> counts,
            List<String> declaredSymbols
    ) {
        StringBuilder sb = new StringBuilder(1024);
        sb.append('{');
        sb.append("\"request_id\":").append(jsonStr(requestId)).append(',');
        sb.append("\"language\":\"kotlin\",");
        sb.append("\"source_path\":").append(jsonStr(sourcePath)).append(',');
        sb.append("\"parser_id\":").append(jsonStr(PARSER_ID)).append(',');
        sb.append("\"parser_version\":").append(jsonStr(PARSER_VERSION)).append(',');
        sb.append("\"runtime_id\":").append(jsonStr(RUNTIME_ID)).append(',');
        sb.append("\"capability\":\"PSI\",");
        sb.append("\"status\":").append(jsonStr(status)).append(',');
        sb.append("\"source_digest\":").append(jsonStr(sourceDigest)).append(',');
        sb.append("\"psi_root_class\":").append(jsonStr(psiRootClass)).append(',');
        sb.append("\"diagnostics\":[");
        for (int i = 0; i < diagnostics.size(); i++) {
            if (i > 0) sb.append(',');
            Diagnostic d = diagnostics.get(i);
            sb.append('{')
              .append("\"id\":").append(jsonStr(d.id)).append(',')
              .append("\"severity\":\"CRITICAL\",")
              .append("\"category\":\"SYNTAX_ERROR\",")
              .append("\"start_line\":").append(d.startLine).append(',')
              .append("\"start_col\":").append(d.startCol).append(',')
              .append("\"end_line\":").append(d.endLine).append(',')
              .append("\"end_col\":").append(d.endCol).append(',')
              .append("\"message\":").append(jsonStr(d.message))
              .append('}');
        }
        sb.append("],");
        sb.append("\"structural_summary\":{");
        sb.append("\"psi_node_counts\":{");
        int ci = 0;
        for (Map.Entry<String, Integer> e : counts.entrySet()) {
            if (ci++ > 0) sb.append(',');
            sb.append(jsonStr(e.getKey())).append(':').append(e.getValue());
        }
        sb.append("},\"declared_symbols\":[");
        for (int i = 0; i < declaredSymbols.size(); i++) {
            if (i > 0) sb.append(',');
            sb.append(jsonStr(declaredSymbols.get(i)));
        }
        sb.append("]},");
        sb.append("\"errors\":[]");
        sb.append('}');
        System.out.println(sb.toString());
    }

    private static void emitError(
            String requestId,
            String sourcePath,
            String sourceDigest,
            String status,
            String errorMsg
    ) {
        StringBuilder sb = new StringBuilder(512);
        sb.append('{');
        sb.append("\"request_id\":").append(jsonStr(requestId)).append(',');
        sb.append("\"language\":\"kotlin\",");
        sb.append("\"source_path\":").append(jsonStr(sourcePath)).append(',');
        sb.append("\"parser_id\":").append(jsonStr(PARSER_ID)).append(',');
        sb.append("\"parser_version\":").append(jsonStr(PARSER_VERSION)).append(',');
        sb.append("\"runtime_id\":").append(jsonStr(RUNTIME_ID)).append(',');
        sb.append("\"capability\":\"PSI\",");
        sb.append("\"status\":").append(jsonStr(status)).append(',');
        sb.append("\"source_digest\":").append(jsonStr(sourceDigest)).append(',');
        sb.append("\"diagnostics\":[],");
        sb.append("\"structural_summary\":{},");
        sb.append("\"errors\":[").append(jsonStr(errorMsg)).append(']');
        sb.append('}');
        System.out.println(sb.toString());
    }
}
