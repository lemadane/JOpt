package example;
import org.junit.jupiter.api.Test;
import org.springframework.boot.*;
import static org.junit.jupiter.api.Assertions.*;
class AppTest {
    @Test void springContextUsesOptimizedClasses() {
        SpringApplication app=new SpringApplication(App.class); app.setWebApplicationType(WebApplicationType.NONE);
        try(var context=app.run("--spring.main.banner-mode=off")) {
            assertEquals(Integer.MIN_VALUE,context.getBean(java.util.function.IntUnaryOperator.class).applyAsInt(Integer.MIN_VALUE));
        }
        assertTrue(App.class.getProtectionDomain().getCodeSource().getLocation().toString().contains(System.getProperty("jopt.test.mode").equals("SAFE") ? "jopt-classes/main" : "classes/java/main"));
    }
}
