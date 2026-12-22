package io.github.lemadane.jopt;
import org.junit.jupiter.api.Test;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
class RuntimeTest {
    @Test void parallelSumMatchesModuloOverflow() {
        var random=new Random(42);
        for(int n:new int[]{0,1,7,10003}) {
            long[] values=random.longs(n).toArray();
            for(int workers:new int[]{1,2,7}) assertEquals(JOpt.sum(values),JOpt.parallelSum(values,workers,1));
        }
        assertEquals(-2,JOpt.parallelSum(new long[]{Long.MAX_VALUE,Long.MAX_VALUE},2,1));
        assertThrows(NullPointerException.class,()->JOpt.parallelSum(null));
        assertThrows(IllegalArgumentException.class,()->JOpt.parallelSum(new long[1],0,1));
    }
    @Test void multiplyPreservesScalarSemanticsAndInputs() {
        double[] a={-0.,Double.NaN,Double.POSITIVE_INFINITY,Double.MIN_VALUE};
        double[] b={1.,2.,0.,2.};
        double[] copy=a.clone(), result=JOptVector.multiply(a,b);
        for(int i=0;i<a.length;i++) assertEquals(Double.doubleToRawLongBits(a[i]*b[i]),Double.doubleToRawLongBits(result[i]));
        assertArrayEquals(copy,a);
        assertThrows(IllegalArgumentException.class,()->JOptVector.multiply(a,new double[0]));
    }
}
