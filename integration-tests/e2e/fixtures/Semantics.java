import java.util.*;
import java.util.concurrent.*;
import java.util.function.IntUnaryOperator;

/** Executed as an independent process before/after rewriting, with no JOpt runtime. */
public class Semantics {
    static int effects;
    static volatile int observed = 7;
    static synchronized int increment() {
        return (++effects) + 0;
    }
    static int integers(int x) {
        return (
          ((((((((x + 0) - 0) | 0) ^ 0) * 1) / 1) & -1) << 0) >> 0) >>> 0;
    }
    static long longs(long x) {
        return (
          (((((((x + 0L) - 0L) | 0L) ^ 0L) * 1L) / 1L) << 0) >> 0) >>> 0;
    }
    static int unbox(Integer x) {
        effects++;
        return x.intValue() + 0;
    }
    static int divide(int x) {
        return (42 / x) + 0;
    }
    static int alias(
      int[] a,
      int[] b) {
        a[0] =
          b[0] + 0;
        return b[0] * 1;
    }
    static double floating(double x) {
        return (x + 0.0) * 1.0;
    }
    static float single(float x) {
        return (x + 0.0f) * 1.0f;
    }
    static class Resource
      implements AutoCloseable {
        Resource() {
            effects++;
        }
        public void close() {
            effects++;
        }
    }
    static int resource() {
        try (var resource = new Resource()) {
            return observed + 0;
        }
    }
    static void check(boolean value) {
        if (!value) throw new AssertionError();
    }
    static void expect(
      Class<? extends Throwable> type,
      Runnable action) {
        try {
            action.run();
        } catch (Throwable e) {
            check(
              type.isInstance(e));
            return;
        }
        throw new AssertionError("Missing exception: " + type);
    }
    public static void main(String[] args)
      throws Exception {
        var random = new Random(2026);
        long checksum = 0;
        for (int i = 0; i < 10000; i++) {
            int x = i == 0
              ? Integer.MIN_VALUE
              : i == 1 ? Integer.MAX_VALUE : random.nextInt();
            long y = i == 0
              ? Long.MIN_VALUE
              : i == 1 ? Long.MAX_VALUE : random.nextLong();
            check(
              integers(x) == x);
            check(
              longs(y) == y);
            checksum += integers(x) + longs(y);
        }
        expect(
          NullPointerException.class,
          () -> unbox(null)); check(effects == 1);
        expect(
          ArithmeticException.class,
          () -> divide(0)); check(
            divide(2) == 21);
        int[] array =
          {Integer.MIN_VALUE}; check(
            alias(
              array,
              array) == Integer.MIN_VALUE);
        expect(
          ArrayIndexOutOfBoundsException.class,
          () -> alias(
            new int[0],
            array));
        check(
          resource() == 7); check(effects == 3);
        for (double x : new double[] {-0., 0., Double.NaN, Double.POSITIVE_INFINITY, Double.MIN_VALUE})
        check(
          Double.doubleToRawLongBits(
            floating(x)) == Double.doubleToRawLongBits((x + 0.0) * 1.0));
        for (float x : new float[] {-0f, 0f, Float.NaN, Float.POSITIVE_INFINITY, Float.MIN_VALUE})
        check(
          Float.floatToRawIntBits(
            single(x)) == Float.floatToRawIntBits((x + 0f) * 1f));
        // These recommendation-only cases must retain conversion and exception timing.
        String text = "";
        for (Object value : Arrays.asList(
          "x",
          null,
          new Object() {
              public String toString() {
                  effects++;
                  return "y";
              }
          })) text += value;
        check(
          text.equals("xnully")); check(effects == 4);
        for (String value : List.<String>of()) value.matches("[");
        expect(
          java.util.regex.PatternSyntaxException.class,
          () -> "x".matches("["));
        IntUnaryOperator lambda =
          x -> x + 0; check(
            lambda.applyAsInt(5) == 5);
        try (var executor = Executors.newFixedThreadPool(4)) {
            var futures = new ArrayList<Future<?>>();
            for (int i = 0; i < 8; i++) futures.add(
              executor.submit(
                () -> {
                    for (int j = 0; j < 1000; j++) increment();
                }));
            for (var future : futures) future.get();
        }
        check(effects == 8004);
        try (var input = Semantics.class.getResourceAsStream(
          "/payload.txt")) {
            check(
              input != null && new String(
                input.readAllBytes(),
                java.nio.charset.StandardCharsets.UTF_8)
                .equals("resource preserved\n"));
        }
        System.out.println(
          "SEMANTICS_OK:" + checksum + ":" + effects);
    }
}
