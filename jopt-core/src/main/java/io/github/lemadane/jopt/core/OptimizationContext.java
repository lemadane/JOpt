package io.github.lemadane.jopt.core;
import com.sun.source.util.TreePath;
import com.sun.source.util.Trees;
import io.github.lemadane.jopt.Strategy;
public record OptimizationContext(TreePath path, Trees trees, Strategy strategy, boolean insideLoop) {}
