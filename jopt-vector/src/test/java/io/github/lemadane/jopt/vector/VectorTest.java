package io.github.lemadane.jopt.vector;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class VectorTest {
    @Test void agreesWithScalarIncludingTailsAndSpecialValues() {
        var random = new java.util.Random(7);
        for(int n:new int[]{0,1,3,8,17,1031}) {
            double[] a=new double[n], b=new double[n];
            for(int i=0;i<n;i++) { a[i]=Double.longBitsToDouble(random.nextLong()); b[i]=Double.longBitsToDouble(random.nextLong()); }
            if(n>3) { a[0]=-0.; b[0]=1.; a[1]=Double.NaN; a[2]=Double.POSITIVE_INFINITY; b[2]=0.; }
            double[] actual=JOptSimd.multiply(a,b);
            for(int i=0;i<n;i++) assertEquals(Double.doubleToLongBits(a[i]*b[i]),Double.doubleToLongBits(actual[i]));
        }
        assertThrows(NullPointerException.class,()->JOptSimd.multiply(null,new double[0]));
        assertThrows(IllegalArgumentException.class,()->JOptSimd.multiply(new double[1],new double[0]));
    }
}
