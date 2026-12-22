package io.github.lemadane.jopt.examples;
import io.github.lemadane.jopt.*;
import java.util.*;
public final class Example {
    @Optimize(Strategy.CPU)
    public static long identity(long value) { return value + 0L; }
    public static String names(List<String> names) {
        String result = "";
        for (String name : names) result += name + ",";
        return result;
    }
    public static void main(String[] args) {
        System.out.println(names(List.of("Java", "JOpt")));
        System.out.println(identity(JOpt.sum(new long[]{1, 2, 3})));
    }
}
