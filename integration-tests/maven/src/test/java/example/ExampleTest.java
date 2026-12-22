package example;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class ExampleTest {
 @Test void transformedArtifactIsUsed() {
   assertEquals(Long.MIN_VALUE,Example.sum(Long.MIN_VALUE));
   assertTrue(Example.class.getProtectionDomain().getCodeSource().getLocation().toString().contains("jopt-classes"));
 }
}
