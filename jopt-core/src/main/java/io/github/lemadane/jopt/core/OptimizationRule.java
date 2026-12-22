package io.github.lemadane.jopt.core;
public interface OptimizationRule {
    RuleDescriptor descriptor();
    default String id() { return descriptor().id(); }
    default String description() { return descriptor().description(); }
    OptimizationResult analyze(OptimizationContext context);
}
