package example;
import org.springframework.boot.*;
import org.springframework.boot.autoconfigure.*;
import org.springframework.context.annotation.*;
@SpringBootApplication
public class App {
    @Bean
    public java.util.function.IntUnaryOperator identity() {
        return App::identityValue;
    }
    public static int identityValue(int n) {
        return n+0;
    }
    public static void main(String[] args) {
        SpringApplication.run(
          App.class,
          args);
    }
}
