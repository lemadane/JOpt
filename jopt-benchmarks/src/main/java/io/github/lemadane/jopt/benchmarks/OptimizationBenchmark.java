package io.github.lemadane.jopt.benchmarks;
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;
@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Fork(2)
@Warmup(iterations=3,time=1)
@Measurement(iterations=5,time=1)
public class OptimizationBenchmark {
    @Param({"1024"}) public int size;
    private long[] values;
    @Setup public void setup() { values=new java.util.Random(42).longs(size).toArray(); }
    @Benchmark public long baseline() { return bench.baseline.Work.sum(values); }
    @Benchmark public long analysisOnly() { return bench.analyzed.Work.sum(values); }
    @Benchmark public long safe() { return bench.safe.Work.sum(values); }
    @Benchmark public long manual() { long sum=0; for(long v:values) sum+=v; return sum; }
}
