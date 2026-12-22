package io.github.lemadane.jopt.core;
import java.util.Set;
import io.github.lemadane.jopt.Strategy;
public record RuleDescriptor(String id, String description, String preconditions,
    String safetyRequirements, String constructs, String benefits, String risks,
    boolean transformationAvailable, Set<Strategy> strategies) {
    public RuleDescriptor { strategies = Set.copyOf(strategies); }
}
