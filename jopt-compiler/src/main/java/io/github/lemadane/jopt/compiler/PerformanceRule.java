package io.github.lemadane.jopt.compiler;
import com.sun.source.tree.*;
import com.sun.source.util.TreePath;
import io.github.lemadane.jopt.Strategy;
import io.github.lemadane.jopt.core.*;
import javax.lang.model.element.*;
import java.util.*;
/** Symbol-aware, recommendation-only detectors. No source text heuristics. */
public final class PerformanceRule implements OptimizationRule {
    private final RuleDescriptor descriptor;
    private static final Set<String> BOXES = Set.of("java.lang.Integer", "java.lang.Long", "java.lang.Double", "java.lang.Float", "java.lang.Short", "java.lang.Byte", "java.lang.Boolean", "java.lang.Character");
    private static final Set<String> COLLECTIONS = Set.of("java.util.ArrayList", "java.util.HashMap", "java.util.HashSet", "java.util.LinkedHashMap", "java.util.LinkedHashSet", "java.lang.StringBuilder");
    public PerformanceRule(String id, String description, String requirements, String constructs, String benefits) {
        descriptor = new RuleDescriptor(id, description, "Resolved javac symbols; relevant local or loop context", requirements,
            constructs, benefits, "A syntactic opportunity is not an equivalence proof", false, Set.of(Strategy.AUTO, Strategy.CPU, Strategy.MEMORY, Strategy.BALANCED));
    }
    public RuleDescriptor descriptor() { return descriptor; }
    public static List<OptimizationRule> catalog() {
        return List.of(
            new PerformanceRule("JO001", "Boxed local variable", "Prove nullability, identity, overload and escape equivalence", "All eight wrapper locals", "May reduce boxing"),
            new PerformanceRule("JO002", "String accumulation inside a loop", "Prove evaluation order, conversion, intermediate observation and identity equivalence", "String +=", "May reduce copying and allocations"),
            new PerformanceRule("JO003", "Constant-argument Math call inside a loop", "Prove initialization, exception timing and dependencies; check JIT benefit", "Selected Math calls", "May reduce repeated computation"),
            new PerformanceRule("JO004", "Collection constructed without explicit capacity", "Prove size bound and account for earlier allocation failure", "JDK collections and StringBuilder", "May reduce resizing"),
            new PerformanceRule("JO005", "Repeated regular expression compilation opportunity", "Preserve receiver null checks, syntax errors and empty-loop behavior", "String.matches and Pattern.compile with literal regex", "May reduce pattern compilation"),
            new PerformanceRule("JO006", "Local StringBuffer allocation", "Prove thread confinement, monitor and escape behavior", "StringBuffer construction", "May reduce synchronization"),
            new PerformanceRule("JO007", "Allocation inside a loop", "Prove constructor effects, initialization, identity and escape safety", "new expressions", "Profile allocation rate before changing representation"),
            new PerformanceRule("JO010", "Repeated map lookup candidate", "Concrete implementation, key effects, mutation and concurrency must be verified", "Map.containsKey inside a loop", "Inspect repeated get/containsKey calls")
        );
    }
    private static Tree unwrap(Tree tree) {
        while (tree instanceof ParenthesizedTree p) tree = p.getExpression();
        return tree;
    }
    private static String owner(Element element) {
        return element != null && element.getEnclosingElement() instanceof TypeElement t ? t.getQualifiedName().toString() : "";
    }
    public OptimizationResult analyze(OptimizationContext c) {
        Tree node = c.path().getLeaf();
        Element element = c.trees().getElement(c.path());
        boolean hit = switch (id()) {
            case "JO001" -> node instanceof VariableTree && element != null && element.getKind() == ElementKind.LOCAL_VARIABLE && BOXES.contains(element.asType().toString());
            case "JO002" -> node instanceof CompoundAssignmentTree a && a.getKind() == Tree.Kind.PLUS_ASSIGNMENT && c.insideLoop()
                && "java.lang.String".equals(c.trees().getTypeMirror(new TreePath(c.path(), a.getVariable())).toString());
            case "JO003" -> node instanceof MethodInvocationTree m && c.insideLoop() && owner(element).equals("java.lang.Math")
                && Set.of("sqrt", "abs", "sin", "cos").contains(element.getSimpleName().toString()) && !m.getArguments().isEmpty()
                && m.getArguments().stream().allMatch(a -> unwrap(a) instanceof LiteralTree);
            case "JO004" -> node instanceof NewClassTree n && n.getClassBody() == null && n.getArguments().isEmpty() && COLLECTIONS.contains(owner(element));
            case "JO005" -> node instanceof MethodInvocationTree m && c.insideLoop() && !m.getArguments().isEmpty()
                && unwrap(m.getArguments().getFirst()) instanceof LiteralTree l && l.getValue() instanceof String
                && ((owner(element).equals("java.lang.String") && element.getSimpleName().contentEquals("matches"))
                    || (owner(element).equals("java.util.regex.Pattern") && element.getSimpleName().contentEquals("compile")));
            case "JO006" -> node instanceof NewClassTree && owner(element).equals("java.lang.StringBuffer");
            case "JO007" -> node instanceof NewClassTree && c.insideLoop();
            case "JO010" -> node instanceof MethodInvocationTree && c.insideLoop() && element != null
                && element.getSimpleName().contentEquals("containsKey") && Set.of("java.util.Map", "java.util.HashMap", "java.util.LinkedHashMap", "java.util.TreeMap").contains(owner(element));
            default -> false;
        };
        if (!hit) return OptimizationResult.empty();
        var unit = c.path().getCompilationUnit();
        long position = c.trees().getSourcePositions().getStartPosition(unit, node);
        long line = position < 0 ? 1 : unit.getLineMap().getLineNumber(position);
        return new OptimizationResult(List.of(new Finding(unit.getSourceFile().toUri().toString(), line, id(), c.strategy(), SafetyStatus.OPPORTUNITY,
            description(), descriptor.safetyRequirements() + ". Recommendation only; no transformation applied.")));
    }
}
