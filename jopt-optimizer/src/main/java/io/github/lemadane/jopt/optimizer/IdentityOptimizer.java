package io.github.lemadane.jopt.optimizer;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;
import org.objectweb.asm.tree.analysis.*;
import java.util.*;
/** One finite pass over adjacent instructions; no floating point or operand removal. */
public final class IdentityOptimizer {
    public static io.github.lemadane.jopt.core.RuleDescriptor descriptor() {
        return new io.github.lemadane.jopt.core.RuleDescriptor("JO101", "Integer right-identity elimination",
            "Adjacent supported constant and operation; resolved valid bytecode; no annotation opt-out",
            "Preserve operand evaluation and stack type; never cross a label, frame or line node",
            "Top-level non-synthetic int/long method expressions", "Smaller bytecode; no promised HotSpot speedup",
            "Exact bytecode introspection changes; unfamiliar class attributes need separate validation", true,
            java.util.Set.of(io.github.lemadane.jopt.Strategy.AUTO, io.github.lemadane.jopt.Strategy.CPU,
                io.github.lemadane.jopt.Strategy.MEMORY, io.github.lemadane.jopt.Strategy.BALANCED));
    }
    private static final String NO = "Lio/github/lemadane/jopt/NoOptimize;";
    private static final String OPT = "Lio/github/lemadane/jopt/Optimize;";
    public record Change(String className, String method, int line, int opcode) {}
    public record Result(byte[] bytecode, List<Change> changes) {
        public Result { bytecode = bytecode.clone(); changes = List.copyOf(changes); }
        @Override public byte[] bytecode() { return bytecode.clone(); }
    }
    static boolean excluded(List<AnnotationNode> annotations) {
        if (annotations == null) return false;
        for (AnnotationNode a : annotations) {
            if (a.desc.equals(NO)) return true;
            if (!a.desc.equals(OPT) || a.values == null) continue;
            for (int i = 0; i < a.values.size(); i += 2) {
                Object value = a.values.get(i + 1);
                if (a.values.get(i).equals("disabledRules") && ((List<?>)value).contains("JO101")) return true;
                if (a.values.get(i).equals("value") && value instanceof String[] e && e[1].equals("IO")) return true;
            }
        }
        return false;
    }
    public Result optimize(byte[] original) {
        var node = new ClassNode();
        new ClassReader(original).accept(node, 0);
        // Nested/local/anonymous classes can inherit enclosing annotation policy not present in this file.
        boolean nested = node.outerClass != null || node.innerClasses.stream().anyMatch(i -> i.name.equals(node.name) && i.outerName != null);
        if (nested || excluded(node.visibleAnnotations) || excluded(node.invisibleAnnotations)) return new Result(original, List.of());
        var changes = new ArrayList<Change>();
        for (MethodNode method : node.methods) {
            if ((method.access & (Opcodes.ACC_SYNTHETIC | Opcodes.ACC_BRIDGE)) != 0 || excluded(method.visibleAnnotations) || excluded(method.invisibleAnnotations)) continue;
            int line = 0;
            for (AbstractInsnNode insn = method.instructions.getFirst(); insn != null;) {
                if (insn instanceof LineNumberNode l) line = l.line;
                AbstractInsnNode next = insn.getNext();
                if (next != null && identity(insn.getOpcode(), next.getOpcode())) {
                    AbstractInsnNode after = next.getNext();
                    changes.add(new Change(node.name, method.name + method.desc, line, next.getOpcode()));
                    method.instructions.remove(insn);
                    method.instructions.remove(next);
                    insn = after;
                } else insn = next;
            }
            try { new Analyzer<>(new BasicVerifier()).analyze(node.name, method); }
            catch (AnalyzerException e) { throw new IllegalArgumentException("Bytecode verification failed: " + node.name + "." + method.name, e); }
        }
        if (changes.isEmpty()) return new Result(original, List.of());
        // Labels, frames, handlers, local variable tables and line nodes retain their positions.
        var writer = new ClassWriter(0);
        node.accept(writer);
        return new Result(writer.toByteArray(), changes);
    }
    private static boolean identity(int constant, int operation) {
        return switch (constant) {
            case Opcodes.ICONST_0 -> operation == Opcodes.IADD || operation == Opcodes.ISUB || operation == Opcodes.IOR || operation == Opcodes.IXOR || operation == Opcodes.ISHL || operation == Opcodes.ISHR || operation == Opcodes.IUSHR || operation == Opcodes.LSHL || operation == Opcodes.LSHR || operation == Opcodes.LUSHR;
            case Opcodes.ICONST_1 -> operation == Opcodes.IMUL || operation == Opcodes.IDIV;
            case Opcodes.ICONST_M1 -> operation == Opcodes.IAND;
            case Opcodes.LCONST_0 -> operation == Opcodes.LADD || operation == Opcodes.LSUB || operation == Opcodes.LOR || operation == Opcodes.LXOR;
            case Opcodes.LCONST_1 -> operation == Opcodes.LMUL || operation == Opcodes.LDIV;
            default -> false;
        };
    }
}
