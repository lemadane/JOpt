package io.github.lemadane.jopt.vector;
import jdk.incubator.vector.DoubleVector;
import java.util.Objects;
/** Experimental JDK 21 Vector API implementation. Explicit module enablement is required. */
public final class JOptSimd {
    private JOptSimd() {}
    public static double[] multiply(double[] a, double[] b) {
        Objects.requireNonNull(a, "a"); Objects.requireNonNull(b, "b");
        if (a.length != b.length) throw new IllegalArgumentException("Array lengths differ");
        double[] result = new double[a.length];
        var species = DoubleVector.SPECIES_PREFERRED;
        int i = 0;
        // Short arrays use the scalar path. The JVM selects supported instructions or emulation.
        int bound = species.loopBound(a.length);
        for (; i < bound; i += species.length())
            DoubleVector.fromArray(species, a, i).mul(DoubleVector.fromArray(species, b, i)).intoArray(result, i);
        for (; i < a.length; i++) result[i] = a[i] * b[i];
        return result;
    }
}
