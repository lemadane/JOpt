package io.github.lemadane.jopt.core;
import io.github.lemadane.jopt.Strategy;
public record Finding(String source, long line, String ruleId, Strategy strategy,
                      SafetyStatus status, String message, String correction) {}
