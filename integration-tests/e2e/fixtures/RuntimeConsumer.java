import io.github.lemadane.jopt.*;
import java.util.*;

public class RuntimeConsumer {
    static void check(boolean condition) { if (!condition) throw new AssertionError(); }
    static void expect(Class<? extends Throwable> type, Runnable action) {
        try { action.run(); } catch (Throwable e) { check(type.isInstance(e)); return; }
        throw new AssertionError("Missing " + type);
    }
    public static void main(String[] args) {
        var random = new Random(42);
        for (int length : new int[]{0, 1, 7, 10003, 262145}) {
            long[] values = random.longs(length).toArray();
            long expected = Arrays.stream(values).sum();
            check(JOpt.sum(values) == expected); check(JOpt.parallelSum(values) == expected);
            for (int workers : new int[]{1, 2, 7}) check(JOpt.parallelSum(values, workers, 1) == expected);
        }
        check(JOpt.parallelSum(new long[]{Long.MAX_VALUE, Long.MAX_VALUE}, 2, 1) == -2);
        expect(NullPointerException.class, () -> JOpt.sum(null));
        expect(NullPointerException.class, () -> JOpt.parallelSum(null));
        for (int workers : new int[]{-1, 0, 257}) expect(IllegalArgumentException.class, () -> JOpt.parallelSum(new long[1], workers, 1));
        expect(IllegalArgumentException.class, () -> JOpt.parallelSum(new long[1], 1, 0));
        Thread.currentThread().interrupt();
        try { JOpt.parallelSum(new long[262145], 2, 1); }
        catch (IllegalStateException e) { check(e.getCause() instanceof InterruptedException); }
        check(Thread.interrupted());
        var list = new IntArrayList(1);
        for (int i = 0; i < 10000; i++) list.add(i);
        check(list.size() == 10000 && list.get(9999) == 9999 && list.set(0, -1) == 0);
        int[] copy = list.toArray(); copy[0] = 9; check(list.get(0) == -1);
        expect(IndexOutOfBoundsException.class, () -> list.get(-1));
        expect(IndexOutOfBoundsException.class, () -> list.set(10000, 0));
        list.clear(); check(list.size() == 0); expect(IndexOutOfBoundsException.class, () -> list.get(0));
        list.add(3); check(list.get(0) == 3);
        expect(IllegalArgumentException.class, () -> new IntArrayList(-1));
        double[] a = {-0., Double.NaN, Double.POSITIVE_INFINITY, Double.MIN_VALUE}, b = {1., 2., 0., 2.};
        double[] original = a.clone(), actual = JOptVector.multiply(a, b);
        check(Arrays.equals(original, a));
        for (int i = 0; i < a.length; i++) check(Double.doubleToLongBits(actual[i]) == Double.doubleToLongBits(a[i] * b[i]));
        check(JOptVector.multiply(new double[0], new double[0]).length == 0);
        expect(IllegalArgumentException.class, () -> JOptVector.multiply(a, new double[0]));
        expect(NullPointerException.class, () -> JOptVector.multiply(null, b));
        expect(NullPointerException.class, () -> JOptVector.multiply(a, null));
        System.out.println("RUNTIME_OK");
    }
}
