package io.github.lemadane.jopt.optimizer;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.io.TempDir;
import org.objectweb.asm.*;
import org.objectweb.asm.tree.*;
import javax.tools.ToolProvider;
import java.nio.file.*;
import java.lang.reflect.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
class IdentityOptimizerTest {
    @TempDir Path temp;
    byte[] compile(String source) throws Exception {
        Path path = temp.resolve("Fixture.java"); Files.writeString(path, source);
        assertEquals(0, ToolProvider.getSystemJavaCompiler().run(null, null, null, "-g", "-classpath", System.getProperty("java.class.path"), "-d", temp.toString(), path.toString()));
        return Files.readAllBytes(temp.resolve("Fixture.class"));
    }
    Class<?> load(byte[] code) { return new ClassLoader(getClass().getClassLoader()) { Class<?> define() { return defineClass("Fixture", code, 0, code.length); } }.define(); }
    @Test void differentialOverflowRandomizedAndBytecodeVerification() throws Exception {
        byte[] original = compile("""
            public class Fixture {
                public static int integer(int x) { return ((((x + 0) - 0) * 1) / 1) | 0; }
                public static long wide(long x) { return (((((x + 0L) - 0L) * 1L) / 1L) | 0L) ^ 0L; }
                public static int bits(int x) { return ((((x & -1) ^ 0) << 0) >> 0) >>> 0; }
                public static long shift(long x) { return ((x << 0) >> 0) >>> 0; }
                public static int branch(int x) { try { if(x<0) return (10/x)+0; return x*1; } catch(ArithmeticException e) { return 7; } }
            }
            """);
        var result = new IdentityOptimizer().optimize(original);
        assertTrue(result.changes().size() >= 15);
        Class<?> before = load(original), after = load(result.bytecode());
        var random = new Random(5678);
        for (int i=0; i<10000; i++) {
            int x = i==0 ? Integer.MIN_VALUE : i==1 ? Integer.MAX_VALUE : random.nextInt();
            long y = i==0 ? Long.MIN_VALUE : i==1 ? Long.MAX_VALUE : random.nextLong();
            for (String name : List.of("integer", "bits", "branch")) assertEquals(before.getMethod(name,int.class).invoke(null,x), after.getMethod(name,int.class).invoke(null,x));
            for (String name : List.of("wide", "shift")) assertEquals(before.getMethod(name,long.class).invoke(null,y), after.getMethod(name,long.class).invoke(null,y));
        }
        assertTrue(new IdentityOptimizer().optimize(result.bytecode()).changes().isEmpty());
        var node = new ClassNode(); new ClassReader(result.bytecode()).accept(node,0);
        assertTrue(node.methods.stream().flatMap(m -> Arrays.stream(m.instructions.toArray())).anyMatch(n -> n instanceof LineNumberNode));
        Files.write(temp.resolve("Fixture.class"),result.bytecode());
        Process verified = new ProcessBuilder(Path.of(System.getProperty("java.home"),"bin","java").toString(), "-Xverify:all", "-cp",temp.toString(),"Fixture").redirectErrorStream(true).start();
        String output = new String(verified.getInputStream().readAllBytes()); verified.waitFor();
        assertTrue(output.contains("Main method not found"), output); // Class verification succeeded before launcher main lookup.
    }
    @Test void preservesExceptionsNullsSideEffectsAndFloatingPoint() throws Exception {
        byte[] original = compile("""
            public class Fixture {
                public static int count;
                public static int value(Integer x) { count++; return x.intValue()+0; }
                public static int divide(int x) { return (100/x)+0; }
                public static double floating(double x) { return x+0.0; }
                public static float single(float x) { return x*1.0f; }
                public static synchronized int monitor(int x) { count++; return x*1; }
            }
            """);
        var result = new IdentityOptimizer().optimize(original);
        assertFalse(result.changes().stream().anyMatch(c -> c.method().startsWith("floating") || c.method().startsWith("single")));
        Class<?> a=load(original), b=load(result.bytecode());
        for(Class<?> type : List.of(a,b)) {
            var ex=assertThrows(InvocationTargetException.class, () -> type.getMethod("value",Integer.class).invoke(null,new Object[]{null}));
            assertInstanceOf(NullPointerException.class,ex.getCause()); assertEquals(1,type.getField("count").get(null));
            ex=assertThrows(InvocationTargetException.class, () -> type.getMethod("divide",int.class).invoke(null,0));
            assertInstanceOf(ArithmeticException.class,ex.getCause());
            assertTrue(Modifier.isSynchronized(type.getMethod("monitor",int.class).getModifiers()));
        }
        for(double x:new double[]{-0.0,0.0,Double.NaN,Double.POSITIVE_INFINITY,Double.MIN_VALUE})
            assertEquals(Double.doubleToRawLongBits((double)a.getMethod("floating",double.class).invoke(null,x)),Double.doubleToRawLongBits((double)b.getMethod("floating",double.class).invoke(null,x)));
    }
    @Test void honorsClassAndMethodOptOut() throws Exception {
        var optimizer=new IdentityOptimizer();
        byte[] bytes=compile("@io.github.lemadane.jopt.NoOptimize public class Fixture { public int x(int n){return n+0;} }");
        assertArrayEquals(bytes,optimizer.optimize(bytes).bytecode());
        bytes=compile("public class Fixture { @io.github.lemadane.jopt.Optimize(disabledRules={\"JO101\"}) public int x(int n){return n+0;} }");
        assertTrue(optimizer.optimize(bytes).changes().isEmpty());
    }
    @Test void cliModesDoNotMutateOriginalAndRejectOverlap() throws Exception {
        byte[] original=compile("public class Fixture { public int x(int n){return n+0;} }");
        Path input=temp.resolve("input"); Files.createDirectory(input); Files.write(input.resolve("Fixture.class"),original);
        Path output=temp.resolve("output");
        OptimizerCli.main(new String[]{input.toString(),output.toString(),"ANALYZE"});
        assertArrayEquals(original,Files.readAllBytes(output.resolve("Fixture.class")));
        assertThrows(IllegalArgumentException.class,()->OptimizerCli.main(new String[]{input.toString(),input.resolve("child").toString()}));
        assertThrows(IllegalArgumentException.class,()->OptimizerCli.main(new String[]{input.toString(),output.toString()}));
    }

    @Test void neverCrossesBranchTargetsOrLineNodes() {
        for(boolean line : new boolean[]{true,false}) {
            var cw=new ClassWriter(0); cw.visit(Opcodes.V21,Opcodes.ACC_PUBLIC,"Fixture",null,"java/lang/Object",null);
            var mv=cw.visitMethod(Opcodes.ACC_PUBLIC|Opcodes.ACC_STATIC,"f","(I)I",null,null);
            mv.visitCode(); mv.visitVarInsn(Opcodes.ILOAD,0); mv.visitInsn(Opcodes.ICONST_0);
            var label=new Label();mv.visitLabel(label);if(line)mv.visitLineNumber(12,label);
            // A label without a referenced target is not retained by ClassReader, so create a local variable boundary too.
            mv.visitInsn(Opcodes.IADD);var end=new Label();mv.visitLabel(end);mv.visitInsn(Opcodes.IRETURN);
            mv.visitLocalVariable("x","I",null,label,end,0);mv.visitMaxs(2,1);mv.visitEnd();cw.visitEnd();
            assertTrue(new IdentityOptimizer().optimize(cw.toByteArray()).changes().isEmpty());
        }
    }
    @Test void rejectsSymlinkOverlapAndReportOverwrite() throws Exception {
        Path input=temp.resolve("classes");Files.createDirectory(input);
        Path alias=temp.resolve("alias");
        try { Files.createSymbolicLink(alias,input); }
        catch(UnsupportedOperationException | java.nio.file.FileSystemException e) { org.junit.jupiter.api.Assumptions.assumeTrue(false, "Symlinks unavailable"); }
        assertThrows(IllegalArgumentException.class,()->OptimizerCli.main(new String[]{input.toString(),alias.resolve("out").toString()}));
        assertThrows(IllegalArgumentException.class,()->OptimizerCli.main(new String[]{input.toString(),temp.resolve("out").toString(),"SAFE",input.resolve("report.json").toString()}));
    }
    @Test void preservesMonitorBehaviorUnderContention() throws Exception {
        byte[] bytes=compile("public class Fixture { public static int count; public static synchronized int increment() { return (++count)+0; } }");
        Class<?> type=load(new IdentityOptimizer().optimize(bytes).bytecode());
        Method increment=type.getMethod("increment");
        try(var executor=java.util.concurrent.Executors.newFixedThreadPool(4)) {
            var tasks=new java.util.ArrayList<java.util.concurrent.Future<?>>();
            for(int t=0;t<8;t++) tasks.add(executor.submit(()-> { for(int i=0;i<1000;i++) try { increment.invoke(null); } catch(Exception e) { throw new RuntimeException(e); } }));
            for(var task:tasks) task.get();
        }
        assertEquals(8000,type.getField("count").get(null));
    }
    @Test void preservesAliasedArrayWritesAndAllocationEffects() throws Exception {
        byte[] bytes=compile("""
            public class Fixture {
                public static int calls;
                public Fixture() { calls++; }
                public static int f(int[] a,int[] b) { new Fixture(); a[0]=(b[0]+0); return (b[0]*1); }
            }
            """);
        for(Class<?> type:List.of(load(bytes),load(new IdentityOptimizer().optimize(bytes).bytecode()))) {
            int[] a={Integer.MAX_VALUE};
            assertEquals(Integer.MAX_VALUE,type.getMethod("f",int[].class,int[].class).invoke(null,a,a));
            assertEquals(1,type.getField("calls").get(null));
            var error=assertThrows(InvocationTargetException.class,()->type.getMethod("f",int[].class,int[].class).invoke(null,new int[0],a));
            assertInstanceOf(ArrayIndexOutOfBoundsException.class,error.getCause());
            assertEquals(2,type.getField("calls").get(null));
        }
    }
}
