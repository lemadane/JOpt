package io.github.lemadane.jopt;
import java.util.Objects;
import java.util.concurrent.*;
/** Explicit opt-in CPU utilities. Input arrays must remain unmodified during execution. */
public final class JOpt {
    private JOpt() {}
    public static long sum(long[] numbers) {
        Objects.requireNonNull(numbers, "numbers");
        long result = 0;
        for (long n : numbers) result += n;
        return result;
    }
    public static long parallelSum(long[] numbers) {
        return parallelSum(numbers, Math.max(1, Math.min(32, Runtime.getRuntime().availableProcessors())), 262_144);
    }
    public static long parallelSum(long[] numbers, int parallelism, int minimumLength) {
        Objects.requireNonNull(numbers, "numbers");
        if (parallelism < 1 || parallelism > 256 || minimumLength < 1) throw new IllegalArgumentException("parallelism must be 1..256; threshold must be positive");
        if (numbers.length < minimumLength || parallelism == 1) return sum(numbers);
        int workers = Math.min(parallelism, numbers.length);
        try (var executor = Executors.newFixedThreadPool(workers)) {
            var results = new java.util.ArrayList<Future<Long>>(workers);
            for (int i = 0; i < workers; i++) {
                int start = (int)((long)numbers.length * i / workers);
                int end = (int)((long)numbers.length * (i + 1) / workers);
                results.add(executor.submit(() -> { long total = 0; for (int j = start; j < end; j++) total += numbers[j]; return total; }));
            }
            long total = 0;
            try { for (Future<Long> result : results) total += result.get(); }
            catch (InterruptedException e) { executor.shutdownNow(); Thread.currentThread().interrupt(); throw new IllegalStateException("Interrupted during parallel sum", e); }
            catch (ExecutionException e) { throw new IllegalStateException("Parallel sum failed", e.getCause()); }
            return total;
        }
    }
}
