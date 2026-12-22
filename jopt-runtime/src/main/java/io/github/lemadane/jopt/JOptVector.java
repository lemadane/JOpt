package io.github.lemadane.jopt;
import java.util.Objects;
/** Scalar baseline for the proposed vector API; does not claim explicit SIMD acceleration. */
public final class JOptVector {
    private JOptVector() {}
    public static double[] multiply(double[] a, double[] b) {
        Objects.requireNonNull(a, "a"); Objects.requireNonNull(b, "b");
        if (a.length != b.length) throw new IllegalArgumentException("Array lengths differ");
        double[] result = new double[a.length];
        for (int i = 0; i < a.length; i++) result[i] = a[i] * b[i];
        return result;
    }
}
