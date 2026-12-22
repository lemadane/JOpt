import java.util.*;

import io.github.lemadane.jopt.JOptVector;
import io.github.lemadane.jopt.vector.JOptSimd;

public class VectorConsumer {
    public static void main(String[] args) {
        var random = new Random(99);
        for (int n : new int[] {0, 1, 3, 8, 17, 1031}) {
            double[] a = new double[n], b = new double[n];
            for (int i = 0; i < n; i++) {
                a[i] = Double.longBitsToDouble(
                  random.nextLong());
                b[i] = Double.longBitsToDouble(
                  random.nextLong());
            }
            if (n > 3) {
                a[0] = -0.;
                b[0] = 1.;
                a[1] = Double.NaN;
                a[2] = Double.POSITIVE_INFINITY;
                b[2] = 0.;
            }
            double[] copy =
              a.clone(), expected = JOptVector.multiply(
                a,
                b), actual = JOptSimd.multiply(
                  a,
                  b);
            if (!Arrays.equals(
              copy,
              a) || !Arrays.equals(
                expected,
                actual)) throw new AssertionError();
        }
        try {
            JOptSimd.multiply(
              null,
              new double[0]);
            throw new AssertionError();
        } catch (NullPointerException expected) {}
            try {
                JOptSimd.multiply(
                  new double[1],
                  new double[0]);
                throw new AssertionError();
            } catch (IllegalArgumentException expected) {}
                System.out.println("VECTOR_OK");
            }
        }
