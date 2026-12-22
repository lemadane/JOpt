package io.github.lemadane.jopt.core;
import java.util.List;
public record OptimizationResult(List<Finding> findings) {
    public OptimizationResult { findings = List.copyOf(findings); }
    public static OptimizationResult empty() { return new OptimizationResult(List.of()); }
}
