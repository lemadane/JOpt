package io.github.lemadane.jopt.compiler;
import com.sun.source.tree.*;
import com.sun.source.util.*;
import io.github.lemadane.jopt.*;
import io.github.lemadane.jopt.core.*;
import javax.lang.model.element.*;
import javax.tools.Diagnostic;
import java.io.IOException;
import java.nio.file.Path;
import java.util.*;
/** Public javac API integration; never mutates attributed trees. */
public final class JOptPlugin implements Plugin {
    public String getName() { return "JOpt"; }
    public void init(JavacTask task, String... args) {
        Map<String, String> options = new HashMap<>();
        for (String arg : args) {
            String[] pair = arg.split("=", 2);
            if (pair.length != 2 || !Set.of("mode", "strategy", "disable", "json", "sarif", "summary").contains(pair[0]))
                throw new IllegalArgumentException("Unknown JOpt option: " + arg);
            if (options.put(pair[0], pair[1]) != null) throw new IllegalArgumentException("Duplicate JOpt option: " + pair[0]);
        }
        OptimizationMode mode = OptimizationMode.valueOf(options.getOrDefault("mode", "SAFE"));
        Strategy strategy = Strategy.valueOf(options.getOrDefault("strategy", "BALANCED"));
        if (mode == OptimizationMode.EXPERIMENTAL) throw new IllegalArgumentException("No experimental transformations are currently registered");
        if (mode == OptimizationMode.DISABLED) return;
        Trees trees = Trees.instance(task);
        var rules = PerformanceRule.catalog();
        Set<String> disabled = new HashSet<>(Arrays.asList(options.getOrDefault("disable", "").split(",")));
        for (String id : disabled) if (!id.isEmpty() && !id.equals("JO101") && rules.stream().noneMatch(r -> r.id().equals(id)))
            throw new IllegalArgumentException("Unknown JOpt rule: " + id);
        List<Finding> findings = new ArrayList<>();
        Set<Tree> scanned = Collections.newSetFromMap(new IdentityHashMap<>());
        int[] counts = new int[2];
        task.addTaskListener(new TaskListener() {
            public void finished(TaskEvent event) {
                if (event.getKind() == TaskEvent.Kind.ANALYZE) {
                    TreePath root = trees.getPath(event.getTypeElement());
                    if (root == null || !scanned.add(root.getLeaf())) return;
                    counts[0]++;
                    new TreePathScanner<Void, Void>() {
                        @Override public Void scan(Tree tree, Void unused) {
                            if (tree == null || !scanned.add(tree)) return null;
                            TreePath path = getCurrentPath() == null ? root : new TreePath(getCurrentPath(), tree);
                            inspect(path);
                            return super.scan(tree, unused);
                        }
                        private void inspect(TreePath path) {
                            Tree tree = path.getLeaf();
                            if (tree instanceof ClassTree) counts[0]++;
                            if (tree instanceof MethodTree) counts[1]++;
                            Set<String> excluded = new HashSet<>(disabled);
                            Strategy selected = strategy;
                            boolean chosen = false, inLoop = false;
                            for (TreePath p = path; p != null; p = p.getParentPath()) {
                                Tree t = p.getLeaf();
                                inLoop |= t instanceof ForLoopTree || t instanceof EnhancedForLoopTree || t instanceof WhileLoopTree || t instanceof DoWhileLoopTree;
                                if (!(t instanceof MethodTree || t instanceof ClassTree)) continue;
                                Element e = trees.getElement(p);
                                if (e == null) continue;
                                for (AnnotationMirror a : e.getAnnotationMirrors()) {
                                    String name = a.getAnnotationType().toString();
                                    if (name.equals("io.github.lemadane.jopt.NoOptimize")) return;
                                    if (!name.equals("io.github.lemadane.jopt.Optimize")) continue;
                                    for (var entry : a.getElementValues().entrySet()) {
                                        if (entry.getKey().getSimpleName().contentEquals("disabledRules")) {
                                            for (Object value : (List<?>) entry.getValue().getValue()) excluded.add(((AnnotationValue)value).getValue().toString());
                                        }
                                        if (entry.getKey().getSimpleName().contentEquals("value") && !chosen) {
                                            selected = Strategy.valueOf(entry.getValue().getValue().toString()); chosen = true;
                                        }
                                    }
                                }
                            }
                            for (OptimizationRule rule : rules) {
                                if (excluded.contains(rule.id()) || !rule.descriptor().strategies().contains(selected)) continue;
                                for (Finding f : rule.analyze(new OptimizationContext(path, trees, selected, inLoop)).findings()) {
                                    findings.add(f);
                                    trees.printMessage(Diagnostic.Kind.NOTE, f.ruleId() + " [" + f.status() + "] " + f.message() + ". " + f.correction(), tree, path.getCompilationUnit());
                                }
                            }
                        }
                    }.scan(root, null);
                }
                if (event.getKind() == TaskEvent.Kind.COMPILATION) {
                    findings.sort(Comparator.comparing(Finding::source).thenComparingLong(Finding::line).thenComparing(Finding::ruleId));
                    String summary = "JOpt Compilation Report\nJava version: " + Runtime.version() + "\nOptimization mode: " + mode
                        + "\nStrategy: " + strategy + "\nClasses analyzed: " + counts[0] + "\nMethods analyzed: " + counts[1]
                        + "\nOpportunities found: " + findings.size() + "\nTransformations: 0 (analysis plugin; use bytecode stage)\n";
                    System.err.print(summary);
                    try {
                        if (options.containsKey("json")) Reports.write(Path.of(options.get("json")), Reports.json(findings));
                        if (options.containsKey("sarif")) Reports.write(Path.of(options.get("sarif")), Reports.sarif(findings));
                        if (options.containsKey("summary")) Reports.write(Path.of(options.get("summary")), summary);
                    } catch (IOException e) { throw new IllegalStateException("Cannot write JOpt report", e); }
                }
            }
        });
    }
}
